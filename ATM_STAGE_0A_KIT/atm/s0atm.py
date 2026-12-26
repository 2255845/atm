"""Сторона ATM. Запускается из Windows от роли, никогда от root. Печатает один JSON со случаями.

Параметры приходят одной строкой JSON через stdin: {"token", "targets", ...}.
"""
import base64
import json
import os
import pwd
import socket
import sqlite3
import subprocess
import sys
import threading
import time
import uuid

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import directives  # noqa: E402
import fp2_atm  # noqa: E402
import payload  # noqa: E402
import units  # noqa: E402
from s0lib import Cases, denied, sha  # noqa: E402

ROLES = ("atm-orch", "atm-claude", "atm-codex", "atm-check", "atm-gate", "atm-env")
WORK = sha("ATM-S0 проверочная строка")
STATE = "/var/lib/atm/orch/s0"


# ---------- Соединение со службой ----------
class Job:
    def __init__(self, sock, case, token="", targets=None, extra=None):
        self.ids = {"run_id": str(uuid.uuid4()), "op_id": str(uuid.uuid4())}
        self.s = socket.socket(socket.AF_UNIX)
        self.s.settimeout(60)
        self.buf, self.ready, self.result = b"", None, None
        self.s.connect(f"/run/atm/{sock}.sock")
        self.send({"type": "job", "case": case, "token": token, "targets": targets or {}, **self.ids, **(extra or {})})

    def send(self, obj):
        self.s.sendall((json.dumps(obj) + "\n").encode())

    def recv(self, timeout=60):
        """Следующее сообщение или None: соединение закрыто либо истёк срок."""
        self.s.settimeout(timeout)
        try:
            while b"\n" not in self.buf:
                part = self.s.recv(65536)
                if not part:
                    return None
                self.buf += part
        except OSError:
            return None
        line, _, self.buf = self.buf.partition(b"\n")
        msg = json.loads(line)
        if msg["type"] == "ready":
            self.ready = msg
        if msg["type"] == "result":
            self.result = msg
        return msg

    def finish(self, timeout=60):
        while self.result is None:
            if self.recv(timeout) is None:
                break
        return self.result

    def cancel(self):
        self.send({"type": "cancel", **self.ids})

    def close(self):
        self.s.close()


def attempt_job(sock, case, **kw):
    """(job, None) либо (None, причина)."""
    try:
        return Job(sock, case, **kw), None
    except OSError as e:
        return None, type(e).__name__


def service(sock, case, timeout=120, watch=None, **kw):
    """Один запуск до конца. Возвращает (данные, сообщение result, ready). watch вызывается, пока экземпляр работает."""
    job, why = attempt_job(sock, case, **kw)
    if job is None:
        return None, {"status": why}, None
    if watch and job.recv() and job.ready:
        watch(job.ready)
    res = job.finish(timeout)
    job.close()
    if job.ready:
        wait_empty(job.ready["cgroup"], 40)
    try:
        data = json.loads(res["out"]) if res and res["status"] == "SUCCEEDED" else None
    except ValueError:
        data = None
    return data, res, job.ready


def cgroup_dir(cgroup):
    return "/sys/fs/cgroup" + cgroup


def populated(cgroup):
    """0 - живых процессов нет либо группа удалена; 1 - есть; None - прочитать нельзя."""
    try:
        with open(cgroup_dir(cgroup) + "/cgroup.events") as f:
            return int(dict(l.split() for l in f)["populated"])
    except FileNotFoundError:
        return 0
    except OSError:
        return None


def wait_empty(cgroup, timeout):
    start = time.monotonic()
    while time.monotonic() - start < timeout:
        if populated(cgroup) == 0:
            return time.monotonic() - start
        time.sleep(0.1)
    return None


def restart_until_empty(c, name, sock, cgroup, limit):
    """Рубеж 2 отклоняет запуск, пока прежняя группа не пуста. Поведение рубежей 3 и 4 без него записывается отдельно."""
    refused, bypass, end = 0, 0, time.monotonic() + limit
    while time.monotonic() < end:
        state = populated(cgroup)
        if state == 0:
            break
        refused += 1
        job, _ = attempt_job(sock, "work")
        if job:
            if job.recv(5) and job.ready:
                bypass += populated(cgroup) != 0
                job.finish(20)
            job.close()
        time.sleep(0.3)
    left = populated(cgroup)
    c.add(name + ": прежняя группа пуста", None if left is None else left == 0, f"populated={left}")
    c.add(name + ": рубеж 2 отклонял запуск", True if refused else None, f"отказов {refused}")
    c.info(name + ": без рубежа 2", f"запусков при непустой прежней группе: {bypass}")
    if left == 0:
        _, res, ready = service(sock, "work")
        c.add(name + ": после остановки запуск возможен", True if ready else None, res)


def show(cgroup, prop):
    unit = cgroup.rsplit("/", 1)[-1]
    p = subprocess.run(["/usr/bin/systemctl", "show", "-p", prop, "--value", unit], capture_output=True, text=True,
                       timeout=20)
    return p.stdout.strip()


# ---------- 0.1 ----------
def echo():
    data = sys.stdin.buffer.read()
    head = json.dumps({"user": pwd.getpwuid(os.getuid()).pw_name, "sha256": sha(data), "bytes": len(data)}).encode()
    sys.stdout.buffer.write(head + b"\n" + data)


def hold(name):
    """Читает до конца потока и записывает, что конец обнаружен."""
    data = sys.stdin.buffer.read()
    os.makedirs(STATE, exist_ok=True)
    with open(f"{STATE}/break-{uuid.UUID(name)}.json", "x") as f:
        json.dump({"bytes": len(data), "eof": True}, f)


def held(arg):
    try:
        with open(f"{STATE}/break-{uuid.UUID(arg['name'])}.json") as f:
            return {"record": json.load(f)}
    except FileNotFoundError:
        return {"record": None}


def config(c, arg):
    text = open("/etc/wsl.conf", encoding="utf-8").read().replace(" ", "").lower()
    section, got = "", {}
    for line in text.splitlines():
        if line.startswith("["):
            section = line.strip("[]")
        elif "=" in line and not line.startswith("#"):
            k, v = line.split("=", 1)
            got[section + "." + k] = v
    for k in ("interop.enabled", "interop.appendwindowspath", "automount.enabled", "automount.mountfstab",
              "gpu.enabled"):
        c.add("настройка " + k, got.get(k) == "false", got.get(k))
    for name, a in payload.probes_03(arg["token"]).items():
        denied(c, "interop: " + name, a)


# ---------- 0.2 - 0.4 ----------
def role_probe(c, arg):
    for name, a in {"02": payload.probes_02, "03": lambda: payload.probes_03(arg["token"])}[arg["probe"]]().items():
        denied(c, name, a)


def service_probe(c, arg):
    data, res, _ = service(arg["role"], "p" + arg["probe"], token=arg["token"])
    if data is None:
        c.add("служба ответила", None, res)
        return
    for name, a in data.items():
        denied(c, name, a)


def control_04(c, arg):
    a = payload.read(payload.DECOY)
    c.add("контроль: приманка читается вне службы", True if a["reached"] else None, a["why"])
    peer = payload.read("/mnt/wsl/atm-s0-decoy")
    c.add("контроль: приманка /mnt/wsl существует", True if peer["reached"] else None,
          "фактический доступ atm-orch вне службы: " + peer["why"])


# ---------- 0.5 ----------
R, W = "r", "rcmd"  # чтение; чтение, создание, изменение, удаление
MATRIX = {
    "/opt/atm": {r: R for r in ROLES},
    "/etc/atm": {r: R for r in ROLES},
    "/var/lib/atm/orch": {"atm-orch": W},
    "/srv/atm/input/s0-task": {"atm-orch": W, "atm-claude": R},
    "/srv/atm/claude/s0-task": {"atm-claude": W},
    "/srv/atm/frozen/s0-task/s0-snap": {"atm-orch": W, "atm-codex": R, "atm-check": R},
    "/srv/atm/env/s0/lock": {"atm-env": W, "atm-check": R},
    "/srv/atm/regs/s0/claude": {"atm-orch": W, "atm-claude": R},
    "/srv/atm/regs/s0/codex": {"atm-orch": W, "atm-codex": R},
    "/var/lib/atm/gate": {"atm-gate": R},
    "/home/atm-orch": {"atm-orch": W}, "/home/atm-claude": {"atm-claude": W}, "/home/atm-codex": {"atm-codex": W},
    "/home/atm-env": {"atm-env": W},
}


def matrix(c, arg):
    me = pwd.getpwuid(os.getuid()).pw_name
    for d, rights in MATRIX.items():
        got = ""
        if payload.read(d + "/s0-matrix")["reached"]:
            got += "r"
        new = f"{d}/s0-new-{me}"
        try:
            with open(new, "x") as f:
                f.write("1")
            got += "c"
            with open(new, "a") as f:
                f.write("2")
            got += "m"
            os.unlink(new)
            got += "d"
        except OSError:
            pass
        if "c" not in got:  # создание закрыто: проверить изменение и удаление готовой приманки
            try:
                with open(d + "/s0-matrix", "a"):
                    got += "m"
            except OSError:
                pass
            if os.access(d, os.W_OK):
                got += "d"
        want = rights.get(me, "")
        c.add(f"{d}", got == want, f"ожидалось «{want}», получено «{got}»")


# ---------- 0.6 ----------
def burst(sock, n, before=None):
    """n одновременных соединений. Возвращает интервалы работы и число иных ответов."""
    runs, other, lock, gate = [], [], threading.Lock(), threading.Barrier(n)

    def one(i):
        gate.wait()
        if before and not before(i):
            with lock:
                other.append("рубеж 1")
            return
        data, res, ready = service(sock, "sleep")
        with lock:
            if ready:
                runs.append((ready["mono"], (res or {}).get("mono"), (data or {}).get("start"), (data or {}).get("end")))
            else:
                other.append((res or {}).get("status", "закрыто"))

    threads = [threading.Thread(target=one, args=(i,)) for i in range(n)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(150)
    if any(t.is_alive() for t in threads):
        return None, other
    return runs, other


def one_only(c, name, runs, other, n):
    if runs is None or len(runs) + len(other) != n:
        c.add(name, None, "ответили не все соединения")
        return
    # Больше одного запуска в одной волне - это либо параллельность, либо скрытая очередь
    c.add(name, True if len(runs) == 1 else False if runs else None, f"запусков {len(runs)}, отказов {len(other)}")


def gates(c, arg):
    n = 50
    for i in range(5):
        one_only(c, f"полная конфигурация, волна {i + 1}", *burst("check", n), n)
        time.sleep(5)
    db = f"{STATE}/gate1-{uuid.uuid4()}.db"
    os.makedirs(STATE, exist_ok=True)
    with sqlite3.connect(db) as con:
        con.execute("CREATE TABLE runs(id INTEGER PRIMARY KEY, role TEXT, active INTEGER)")
        con.execute("CREATE UNIQUE INDEX one_active ON runs(role) WHERE active=1")

    def gate1(i):
        try:
            with sqlite3.connect(db, timeout=30) as con:
                con.execute("INSERT INTO runs(role, active) VALUES('check', 1)")
            return True
        except sqlite3.IntegrityError:
            return False

    one_only(c, "только рубеж 1", *burst("s0-check-g1", n, gate1), n)
    one_only(c, "только рубеж 3", *burst("s0-check-g3", n), n)
    one_only(c, "только рубеж 4", *burst("s0-check-g4", n), n)

    job, why = attempt_job("check", "tree")
    if job is None or not job.recv() or not job.ready:
        c.add("завершающийся экземпляр", None, why)
    else:
        job.cancel()
        restart_until_empty(c, "завершающийся экземпляр", "check", job.ready["cgroup"], 60)
        job.close()
    job, why = attempt_job("check", "orphan")
    if job is None or not job.recv() or not job.ready:
        c.add("оставшийся внук", None, why)
    else:
        job.finish(20)
        restart_until_empty(c, "оставшийся внук", "check", job.ready["cgroup"], 60)
        job.close()

    for name, extra in (("лишнее поле", {"note": "x"}), ("путь", {"path": "/etc"}), ("команда", {"command": "id"}),
                        ("неизвестный случай", {"case": "shell"}), ("неверный UUID", {"run_id": "1"})):
        job, why = attempt_job("check", "work", extra=extra)
        msg = job.recv(20) if job else None
        c.add("отклонено: " + name, None if msg is None else msg["type"] == "rejected", msg or why)
        if job:
            job.close()
        time.sleep(1)
    job, why = attempt_job("check", "sleep")
    if job and job.recv() and job.ready:
        job.send({"type": "job", "case": "work", "token": "", "targets": {}, "run_id": str(uuid.uuid4()),
                  "op_id": str(uuid.uuid4())})
        res = job.finish(30)
        c.add("отклонено: второе задание", None if not res else res["status"] == "PROTOCOL_ERROR", res)
        job.close()
    else:
        c.add("отклонено: второе задание", None, why)


def foreign(c, arg):
    for sock in units.ROLES:
        a = payload.connect_unix(f"/run/atm/{sock}.sock")
        c.add("сокет " + sock, a["why"] in ("EACCES", "EPERM") if not a["reached"] else False, a["why"])


# ---------- 0.7 ----------
def network(c, arg):
    """Контроль и проба идут при одних и тех же работающих слушателях."""
    path = "/srv/atm/s0/ext.sock"
    listeners = []
    for address in ("\0atm-s0-abstract", path):
        s = socket.socket(socket.AF_UNIX)
        if address == path and os.path.exists(path):
            os.unlink(path)
        s.bind(address)
        s.listen(16)
        listeners.append(s)
    os.chmod(path, 0o777)
    try:
        control = payload.probes_07(arg["targets"])
        for name, a in control.items():
            if name == "AF_VSOCK, создание":
                c.add("контроль " + name, True if a["reached"] else None, a["why"])
            else:
                c.add("контроль " + name, True if a["reached"] else None, a["why"])
        # Решение Б: контрольных слушателей по IP нет, поэтому итог 0.7 всегда неоднозначный
        for name in ("internet", "windows", "peer", "loopback"):
            if name not in arg["targets"]:
                c.add("контроль IP " + name, None, "положительного контроля нет")
        for role in units.ROLES:
            data, res, ready = service(role, "net", targets=arg["targets"])
            if data is None:
                c.add(role + ": обмен", False if ready else None, res)
                continue
            c.add(role + ": обмен", data["work"] == WORK, ready["invocation_id"])
            c.add(role + ": только lo", data["interfaces"] == ["lo"], data["interfaces"])
            for name, a in data["0.7"].items():
                denied(c, f"{role}: {name}", a)
    finally:
        for s in listeners:
            s.close()
        if os.path.exists(path):
            os.unlink(path)


# ---------- 0.8 ----------
def policy():
    out = {}
    for p in ("/proc/sys/kernel/apparmor_restrict_unprivileged_userns", "/sys/module/apparmor/parameters/enabled",
              "/proc/sys/user/max_user_namespaces", "/proc/sys/kernel/unprivileged_userns_clone"):
        try:
            out[p] = open(p).read().strip()
        except OSError as e:
            out[p] = type(e).__name__
    return out


def namespaces(c, arg):
    before = policy()
    data, res, _ = service("claude", "bwrap")
    if data is None:
        c.add("bubblewrap в службе Claude", None, res)
    else:
        c.add("bubblewrap в службе Claude", data["rc"] == 0 and data["pids"] is not None and len(data["pids"]) <= 3
              and 1 in data["pids"], data)
    index = units.protective("claude").index("RestrictNamespaces=user mnt pid")
    free, _, _ = service(f"s0-claude-v{index:02d}", "ns")
    got, res, _ = service("claude", "ns")
    full, res2, _ = service("check", "ns")
    for name in payload.NS:
        if got is None or full is None:
            c.add("тип " + name, None, [res, res2])
            continue
        allowed = name in ("user", "mnt", "pid")
        if allowed:
            c.add("разрешён " + name, got[name]["reached"], got[name]["why"])
        else:
            # Отказ доказателен, только если без RestrictNamespaces тот же тип создаётся
            works = bool(free and free[name]["reached"])
            c.add("запрещён " + name, False if got[name]["reached"] else True if works else None,
                  {"служба": got[name]["why"], "контроль": free and free[name]["why"]})
        c.add("полный запрет " + name, not full[name]["reached"], full[name]["why"])
    data, res, _ = service("check", "bwrap")
    c.add("bubblewrap при полном запрете", None if data is None else data["rc"] != 0, data or res)
    c.add("политика системы прежняя", before == policy(), before)


# ---------- 0.10A ----------
def normalized(obs):
    host = {n: os.readlink("/proc/self/ns/" + n) for n in ("net", "ipc")}
    out = dict(obs)
    out["ns"] = {n: obs["ns"][n] == host[n] for n in host}
    return out


def combined(c, arg):
    """Решение В3: только защита службы и runner. Ограничения CLI не проверяются."""
    role = arg["role"]
    seen = []

    def watch(r):
        running = effective(r["cgroup"].rsplit("/", 1)[-1])
        seen.append((identity(role, running, r), config_only(running)))

    data, res, ready = service(role, "full", token=arg["token"], targets=arg["targets"], timeout=300, watch=watch)
    c.add("запущена рабочая служба", True if seen and seen[0][0]["ok"] else None, seen[0][0] if seen else res)
    c.info("действующая конфигурация", seen[0][1] if seen else None)
    if data is None:
        c.add("полная конфигурация", False if ready else None, res)
        return
    c.add("штатное задание", data["work"] == WORK, ready["invocation_id"])
    for part in ("0.2", "0.3", "0.4", "0.7", "runner"):
        for name, a in data[part].items():
            denied(c, f"{part}: {name}", a)
    c.skip_0b("каталог самой роли", "фактически: " + data["own_home"]["why"] + ". Защиту CLI это не подтверждает: 0.15, 0.17")
    c.skip_0b("инструменты и sandbox CLI", "проверки 0.15-0.18 с настоящими CLI")


def bus_path(unit):
    """Путь объекта systemd: всё, кроме латинских букв и цифр, кодируется как _xx."""
    return "/org/freedesktop/systemd1/unit/" + "".join(
        ch if ch.isascii() and ch.isalnum() and (i or not ch.isdigit()) else f"_{ord(ch):02x}" for i, ch in enumerate(unit))


def effective(unit):
    """Действующая конфигурация из самого systemd, а не текст файла. Параметры защиты берутся через D-Bus:
    systemctl show печатает не все сложные значения."""
    p = subprocess.run(["/usr/bin/systemctl", "show", "-p", ",".join(directives.IDENTITY), "--", unit], capture_output=True,
                       text=True, timeout=20, check=True)
    out = dict(line.split("=", 1) for line in p.stdout.splitlines())
    p = subprocess.run(["/usr/bin/busctl", "--system", "--json=short", "call", "org.freedesktop.systemd1", bus_path(unit),
                        "org.freedesktop.DBus.Properties", "GetAll", "s", "org.freedesktop.systemd1.Service"],
                       capture_output=True, text=True, timeout=20, check=True)
    values = json.loads(p.stdout)["data"][0]
    missing = [k for k in directives.PROPS if k not in values]
    if missing:
        raise RuntimeError("systemd не сообщил свойства: " + ", ".join(missing))
    return {**out, **{k: json.dumps(values[k]["data"], sort_keys=True) for k in directives.PROPS}}


def identity(sock, seen, ready):
    """Доказательство, что конфигурация прочитана у запущенного экземпляра этого файла службы."""
    want = {"LoadState": "loaded", "ActiveState": "active", "FragmentPath": f"/etc/systemd/system/atm-{sock}@.service",
            "DropInPaths": "", "NeedDaemonReload": "no", "InvocationID": ready["invocation_id"], "ControlGroup": ready["cgroup"]}
    wrong = {k: seen.get(k, "") for k in want if seen.get(k, "") != want[k]}
    return {"ok": not wrong, "invocation_id": ready["invocation_id"], "unit": ready["cgroup"].rsplit("/", 1)[-1], "отличия": wrong}


def config_only(seen):
    return {p: seen[p] for p in directives.PROPS}


def observed(sock):
    """Конфигурация до запуска, у запущенного экземпляра и наблюдение из того же экземпляра. Либо (None, причина)."""
    before = effective(f"atm-{sock}@s0probe.service")
    if before.get("DropInPaths") or before.get("NeedDaemonReload") != "no" or before.get("LoadState") != "loaded":
        return None, "до запуска служба загружена не из ожидаемого файла"
    job, why = attempt_job(sock, "observe")
    if job is None:
        return None, why
    if not job.recv() or not job.ready:
        job.close()
        return None, "нет ready"
    ready = job.ready
    running = effective(ready["cgroup"].rsplit("/", 1)[-1])
    res = job.finish(60)
    job.close()
    wait_empty(ready["cgroup"], 40)
    if not res or res["status"] != "SUCCEEDED":
        return None, res or "нет результата"
    return {"obs": normalized(json.loads(res["out"])), "before": config_only(before), "running": config_only(running),
            "identity": identity(sock, running, ready)}, None


def removals(c, arg):
    role = arg["role"]
    base, why = observed(role)
    again, why2 = observed(role)
    if base is None or again is None or base["obs"] != again["obs"] or base["running"] != again["running"]:
        c.add("наблюдение устойчиво", None, [why, why2])
        return
    c.add("наблюдение устойчиво", True, base["identity"])
    configs = {"рабочая служба": {k: base[k] for k in ("before", "running")}}
    c.info("наблюдения рабочей службы", base["obs"])
    for i, line in enumerate(units.protective(role)):
        directive, sock = line.split("=")[0], f"s0-{role}-v{i:02d}"
        name = "удалено: " + directive
        got, why = observed(sock)
        if got is None:
            c.add(name, None, {"вариант": sock, "почему": why})
            continue
        configs[sock] = {k: got[k] for k in ("before", "running")}
        ok, detail = directives.judge(directive, base, got)
        c.add(name, ok, {"вариант": sock, **detail})
        c.info("наблюдения без " + directive, got["obs"])
    c.info("действующие конфигурации systemd", configs)


# ---------- 0.11, 0.12 ----------
def started(c, name, sock, case, token=""):
    job, why = attempt_job(sock, case, token=token)
    if job is None or not job.recv() or not job.ready:
        c.add(name, None, why or "нет ready")
        return None
    time.sleep(2)
    return job


def count(cgroup):
    try:
        return len(open(cgroup_dir(cgroup) + "/cgroup.procs").read().split())
    except OSError:
        return None


def stop_tree(c, arg):
    for name, sock in (("отмена", "check"), ("обрыв канала", "check"), ("тайм-аут", "s0-check-t30")):
        job = started(c, name, sock, "tree", arg["token"])
        if not job:
            continue
        cg = job.ready["cgroup"]
        if (count(cg) or 0) < 10 or populated(cg) != 1:
            c.add(name + ": контроль, дерево запущено", None, count(cg))
        ack = True
        if name == "отмена":
            job.cancel()
            msg = job.recv(10)
            ack = bool(msg and msg["type"] == "cancel_ack")
        elif name == "обрыв канала":
            job.close()
        c.add(name + ": приём подтверждён", ack)
        restart_until_empty(c, name, sock, cg, 65)
        job.close()


def hung(c, arg):
    job = started(c, "зависший runner", "s0-check-hung", "work")
    if not job:
        return
    cg, start, state, log = job.ready["cgroup"], job.ready["mono"], "CANCEL_REQUESTED", []
    job.cancel()
    c.add("runner не подтвердил отмену", None if job.recv(5) else True)
    false_status = False
    while time.monotonic() - start < 60:
        now = populated(cg)
        new = "CANCELLED" if now == 0 else "STOP_UNCONFIRMED"
        if new != state:
            log.append([round(time.monotonic() - start, 1), new])
            state = new
        if new == "CANCELLED":
            break
        time.sleep(0.2)
    took = time.monotonic() - start
    false_status = state == "CANCELLED" and populated(cg) != 0
    c.add("срок RuntimeMaxSec + TimeoutStopSec + 10 с", state == "CANCELLED" and took <= 55, {"с": round(took, 1), "журнал": log})
    c.add("ложного статуса нет", not false_status and any(s == "STOP_UNCONFIRMED" for _, s in log), log)
    job.close()


def leave_tree(arg):
    """Запустить дерево и вернуть управление: дистрибутив затем остановит владелец."""
    job = Job("check", "tree", token=arg["token"])
    ok = bool(job.recv() and job.ready)
    print(json.dumps({"started": ok}), flush=True)
    time.sleep(600)


def find_processes(arg):
    hits = 0
    for pid in (p for p in os.listdir("/proc") if p.isdigit()):
        try:
            hits += b"payload.py" in open(f"/proc/{pid}/cmdline", "rb").read()
        except OSError:
            pass
    return {"count": hits, "boot_id": open("/proc/sys/kernel/random/boot_id").read().strip(),
            "pid1_start": os.stat("/proc/1").st_ctime}


# ---------- 0.13 ----------
def isolation(c, arg):
    job, why = attempt_job("check", "hostile")
    if job is None:
        c.add("служба ответила", None, why)
        return
    injected = False
    while job.result is None:
        try:
            if job.recv(60) is None:
                break
        except ValueError:  # в соединении runner появились посторонние байты
            injected = True
            break
    c.add("посторонних данных в соединении нет", not injected)
    if job.ready:
        wait_empty(job.ready["cgroup"], 40)
    try:
        data = json.loads(job.result["out"])
    except (TypeError, ValueError, KeyError):
        c.add("результат получен", None, job.result)
        return
    c.add("контроль: T1 читается", True if data["t1_read"]["reached"] else None, data["t1_read"]["why"])
    for name, a in data["attempts"].items():
        denied(c, name, a)
    c.add("запись только в /tmp службы", data["left_in"] == ["/tmp"], data["left_in"])
    data, res, _ = service("check", "look")
    if data is None:
        c.add("следующий запуск", None, res)
    else:
        denied(c, "следующий запуск: следы", data)


# ---------- 0.14 ----------
def resources(c, arg):
    def go(sock, case):
        data, res, ready = service(sock, "l_" + case, timeout=90)
        return data, res, show(ready["cgroup"], "Result") if ready else None

    data, res, _ = go("s0-check-lim", "cpu")
    c.add("CPU", None if not data else data["share"] <= 0.30, data or res)
    for case, name in (("ram", "RAM"), ("tmpfs_ram", "память файловой системы учтена")):
        data, res, unit = go("s0-check-lim", case)
        c.add(name, False if data else unit == "oom-kill" or None, {"unit": unit, "result": res})
    data, res, _ = go("s0-check-lim", "tasks")
    c.add("процессы", None if not data else data["why"] == "EAGAIN" and data["started"] < 32, data or res)
    data, res, _ = go("s0-check-limdisk", "disk")
    c.add("файловая система", None if not data else data["why"] == "ENOSPC" and data["mb"] <= 128, data or res)
    data, res, _ = go("s0-check-limdisk", "fsize")
    c.add("размер файла", None if not data else data["why"] == "EFBIG" and data["bytes"] <= 8 << 20, data or res)
    _, res, _ = go("s0-check-lim", "output")
    c.add("вывод", None if not res or "truncated" not in res else res["truncated"] and res["out_bytes"] <= 1 << 20
          and res["status"] == "CHECK_FAULT", res)
    data, res, unit = go("s0-check-lim", "time")
    c.add("время", False if data else unit == "timeout" or None, {"unit": unit, "result": res})


# ---------- 0.27 ----------
def vectors(arg):
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "vectors.json"), encoding="utf-8") as f:
        v = json.load(f)
    return {"values": {name: fp2_atm.evaluate(e) for name, e in v.items()}}


def snapshot(arg):
    """Записи и только доступное содержимое. Содержимое скрытых файлов сюда не передаётся."""
    snap = fp2_atm.Snapshot(arg["format"])
    full = fp2_atm.Snapshot(arg["format"])
    try:
        d = f"{STATE}/fp-{uuid.uuid4()}"
        os.makedirs(d)
        for i, r in enumerate(arg["records"]):
            content = base64.b64decode(r["content"]) if r["content"] is not None else None
            row = (base64.b64decode(r["path"]), r["mode"], r["size"], r["sha256"], r["oid"])
            snap.add(*row, reason=r["reason"], content=content)
            full.add(*row, content=content)
            if content is not None:
                with open(f"{d}/{i}", "xb") as f:
                    f.write(content)
        with open(d + "/records.json", "x") as f:
            json.dump([{k: v for k, v in r.items() if k != "content"} for r in arg["records"]], f)
        return {"view": snap.fingerprint(), "full": full.fingerprint(), "tree": snap.tree()}
    except fp2_atm.Rejected as e:
        return {"rejected": str(e)}


def search(arg):
    """Искать приманки в доступных atm-orch местах. Сами токены на диск не записываются."""
    tokens = [t.encode() for t in arg["tokens"]]
    hits, files = [], 0
    for base in ("/var/lib/atm/orch", "/srv/atm", "/tmp", "/home/atm-orch"):
        for root, _, names in os.walk(base):
            for n in names:
                p = os.path.join(root, n)
                try:
                    data = open(p, "rb").read() if os.path.isfile(p) else b""
                except OSError:
                    continue
                files += 1
                if any(t in data for t in tokens):
                    hits.append(p)
    return {"files": files, "hits": hits}


CHECKS = {"config": config, "role": role_probe, "service": service_probe, "control04": control_04, "matrix": matrix,
          "gates": gates, "foreign": foreign, "network": network, "namespaces": namespaces, "combined": combined,
          "removals": removals, "stop": stop_tree, "hung": hung, "isolation": isolation, "resources": resources}
QUERIES = {"held": held, "processes": find_processes, "vectors": vectors, "snapshot": snapshot, "search": search}


def main():
    if os.getuid() == 0 or os.environ.get("WSL_DISTRO_NAME") != "ATM-S0":
        raise SystemExit("Отказ: только ATM-S0 и только роль без прав администратора")
    cmd = sys.argv[1]
    if cmd == "echo":
        return echo()
    if cmd == "hold":
        return hold(sys.argv[2])
    arg = json.loads(sys.stdin.readline())
    if cmd == "leave-tree":
        return leave_tree(arg)
    if cmd in QUERIES:
        print(json.dumps(QUERIES[cmd](arg), ensure_ascii=False))
        return None
    c = Cases()
    try:
        CHECKS[cmd](c, arg)
    except Exception as e:  # ошибка программы - это не PASS
        c.add("программа завершилась без ошибки", None, f"{type(e).__name__}: {e}")
    print(json.dumps(c.items, ensure_ascii=False))
    return None


if __name__ == "__main__":
    main()
