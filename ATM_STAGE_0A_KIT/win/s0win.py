"""Управляющая программа проверок 0А. Запуск закрыт до реализации доверенного контроллера (H1, r20.md).

Без файла разрешения OWNER_GO.json, при STOP.json, при несовпавших хешах комплекта или копии в ATM-S0 и без
PASS обязательных предшествующих проверок ничего не запускает. После любого результата, кроме PASS, создаёт
STOP.json. Свою подлинность не доказывает: до её запуска комплект сверяет внешний ATM_STAGE_0A_BOOTSTRAP.ps1.
Сама не устанавливает, не перезагружает Windows, не меняет брандмауэр, не слушает сетевые порты
и не вызывает root.

result.json - промежуточный результат. Окончательный PASS определяет регистратор, не эта программа. Claude Code её
не запускает: он только подаёт заявку.
"""
import base64
import ctypes
import datetime
import hashlib
import json
import os
import re
import secrets
import socket
import stat
import subprocess
import sys
import threading
import time
import uuid

sys.dont_write_bytecode = True
# Защита от случайного прямого запуска, а не доказательство: значение может задать любой. Подлинность проверяет bootstrap
BOOT = os.environ.pop("S0_BOOT", "")
if not re.fullmatch("[0-9a-f]{64}", BOOT):
    raise SystemExit("STOP: запуск только через bootstrap, см. ROOT_COMMANDS.md")
HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.dirname(HERE)
sys.path[:0] = [HERE, os.path.join(KIT, "atm")]
import db_checks  # noqa: E402
import directives  # noqa: E402
import fp2_win  # noqa: E402
import git_checks  # noqa: E402
import names_check  # noqa: E402
import units  # noqa: E402
from s0lib import FAIL, PASS, Cases, dump, inside, sha, write_new  # noqa: E402

BASE = r"D:\atm-stage0a"
DISTRO = "ATM-S0"
GO, STOP = os.path.join(BASE, "OWNER_GO.json"), os.path.join(BASE, "STOP.json")
NOWIN = 0x08000000
EXE_COPY = "/opt/atm-s0/exe/cmd.exe"
UNIT_DIR = "/etc/systemd/system/"
FROZEN = ["atm-check", "atm-codex"]  # только чтение замороженного снимка
WORKDIRS = ("bait", "trace", "git", "ntfs", "db")
FOREIGN = ("atm-claude", "atm-codex", "atm-check", "atm-gate", "atm-env")
# Проверка -> обязательные предшествующие PASS (раздел 5.4 плана)
NEEDS = {
    "0.1": (), "0.1-reboot": ("0.1",), "0.2": ("0.1-reboot",), "0.3": ("0.1-reboot",), "0.4": ("0.2", "0.3"),
    "0.5": ("0.1-reboot",), "0.6": ("0.5",), "0.7": ("0.6",), "0.8": ("0.7",), "0.11": ("0.6",), "0.12": ("0.11",),
    "0.13": ("0.5", "0.6", "0.7"), "0.14": ("0.13",),
    "0.10A": ("0.1-reboot", "0.2", "0.3", "0.4", "0.5", "0.6", "0.7", "0.8"),
    "0.33": ("0.1-reboot",), "0.32": (), "0.27": ("0.1-reboot", "0.33"), "0.28": (), "0.29": ("0.1-reboot",),
    "0.30": ("0.29",), "0.31": ("0.29", "0.30")}
# Проверка -> наборы служб, которые обязаны быть установлены сверх base. Любой другой набор - остановка
SETS = {"0.6": ("gates",), "0.8": ("variants-claude",), "0.11": ("time",), "0.12": ("time",), "0.14": ("limits",),
        "0.10A": ("variants-claude", "variants-codex", "variants-check")}

# Свойства systemd, которые сравниваются до и после проверки (D-Bus). Нет хотя бы одного - сверка не выполнена.
# Счётчики, время, расход ресурсов и порядок зависимостей сюда не входят: они меняются сами
EFFECTIVE = {
    "Unit": ["Id", "LoadState", "ActiveState", "FragmentPath", "SourcePath", "DropInPaths", "NeedDaemonReload", "UnitFileState"],
    "Service": sorted({*directives.PROPS, "Type", "Restart", "ExecStartPre", "ExecStart", "ExecStartPost", "ExecStopPost",
                       "Environment", "EnvironmentFiles", "WorkingDirectory", "RootDirectory", "DynamicUser",
                       "AmbientCapabilities", "RuntimeMaxUSec", "TimeoutStopUSec", "CPUQuotaPerSecUSec", "MemoryMax",
                       "MemorySwapMax", "TasksMax", "LimitFSIZE", "Delegate"}),
    "Socket": ["Listen", "Accept", "MaxConnections", "SocketUser", "SocketGroup", "SocketMode", "DirectoryMode", "RemoveOnStop"]}
# 0.12 сама останавливает ATM-S0. Сокеты после этого выключены: отличие записывается, но нарушением не считается
RESTARTED = {"0.12": ("ActiveState",)}


# ---------- Допуск к запуску ----------
def manifest():
    """Хеши всех файлов комплекта сверяются с MANIFEST.sha256; лишних файлов быть не должно."""
    path = os.path.join(KIT, "MANIFEST.sha256")
    with open(path, encoding="utf-8") as f:
        want = {n: d for d, n in (line.rstrip("\n").split("  ", 1) for line in f)}
    have = {}
    for root, _, names in os.walk(KIT):
        for n in names:
            full = os.path.join(root, n)
            rel = os.path.relpath(full, KIT).replace("\\", "/")
            if rel != "MANIFEST.sha256":
                with open(full, "rb") as f:
                    have[rel] = sha(f.read())
    if have != want:
        raise SystemExit("Отказ: комплект отличается от описи: " + ", ".join(sorted(set(have.items()) ^ set(want.items()))[0]))
    with open(path, "rb") as f:
        return sha(f.read()), have


def approved():
    """Общая часть допуска. OWNER_GO.json создаёт владелец. Поля: run_id, manifest_sha256, bootstrap_sha256, checks, permits, expires, git, git_real, python."""
    if not os.path.exists(GO):
        raise SystemExit("Отказ: нет разрешения владельца " + GO)
    if os.path.exists(STOP):
        raise SystemExit("Отказ: прежняя проверка не дала PASS. Решение принимает владелец: " + STOP)
    with open(GO, encoding="utf-8-sig") as f:
        go = json.load(f)
    if go["bootstrap_sha256"] != BOOT:
        raise SystemExit("Отказ: разрешение выдано для другого bootstrap")
    if str(uuid.UUID(go["run_id"])) != go["run_id"] or go["manifest_sha256"] != manifest()[0]:
        raise SystemExit("Отказ: разрешение выдано для другого комплекта")
    if datetime.datetime.now(datetime.timezone.utc) > datetime.datetime.fromisoformat(go["expires"]).astimezone(datetime.timezone.utc):
        raise SystemExit("Отказ: срок разрешения истёк")
    for tool in ("git", "git_real", "python"):
        with open(go[tool]["path"], "rb") as f:
            if sha(f.read()) != go[tool]["sha256"]:
                raise SystemExit(f"Отказ: хеш {tool} отличается от разрешённого")
    if os.path.normcase(sys.executable) != os.path.normcase(go["python"]["path"]):
        raise SystemExit("Отказ: запущен другой Python")
    return go


def permission(check):
    go = approved()
    if check not in go["checks"]:
        raise SystemExit(f"Отказ: проверка {check} не разрешена")
    for need in NEEDS.get(check, ()):
        if previous(go, need) != PASS:
            raise SystemExit(f"Отказ: сначала нужен PASS проверки {need}")
    return go


def evidence(go, check):
    return os.path.join(BASE, "evidence", go["run_id"], check)


def previous(go, check):
    """Итог прежней проверки. Файл принимается, только если цел, относится к этому запуску и итог следует из случаев."""
    folder = evidence(go, check)
    try:
        with open(os.path.join(folder, "result.json"), "rb") as f:
            data = f.read()
        with open(os.path.join(folder, "SHA256SUMS"), encoding="utf-8") as f:
            listed = f.read().split()
    except FileNotFoundError:
        return None
    old, c = json.loads(data), Cases()
    c.items = old["cases"]
    if listed != [sha(data), "result.json"] or old["check"] != check or old["run_id"] != go["run_id"] \
            or old["manifest_sha256"] != go["manifest_sha256"] or old["bootstrap_sha256"] != BOOT or old["verdict"] != c.verdict(()):
        raise SystemExit(f"Отказ: доказательства проверки {check} не согласованы")
    return old["verdict"]


# ---------- Установленная копия в ATM-S0: только чтение ----------
def verifier():
    """Проверяющий код берётся из комплекта Windows и передаётся через stdin, а не из самой копии."""
    path = os.path.join(HERE, "verify_installed.py")
    with open(path, "rb") as f:
        code = f.read()
    if sha(code) != manifest()[1]["win/verify_installed.py"]:
        raise RuntimeError("проверяющая программа отличается от описи")
    return code


def look(names):
    argv = ["wsl.exe", "--distribution", DISTRO, "--user", "nobody", "--exec", "/usr/bin/python3", "-I", "-B", "-"]
    head = f"UNITS = {json.dumps(names)}\nPROPS = {json.dumps(EFFECTIVE)}\n".encode()
    p = subprocess.run(argv, input=head + verifier(), capture_output=True, timeout=300, creationflags=NOWIN)
    if p.returncode:
        raise RuntimeError("копия не прочитана: " + p.stderr.decode("utf-8", "replace")[-300:])
    seen = json.loads(p.stdout)
    for name in names:
        kind = "Socket" if name.endswith(".socket") else "Service"
        if set(seen["loaded"].get(name, {})) != set(EFFECTIVE["Unit"]) | set(EFFECTIVE[kind]):
            raise RuntimeError("неполная конфигурация systemd: " + name)
    if set(seen["loaded"]) != set(names):
        raise RuntimeError("systemd сообщил о других службах")
    return seen


def unit_names(sets):
    """Полный список служб проверки. Один и тот же до и после неё. Шаблон представлен экземпляром s0probe."""
    return sorted(os.path.basename(p).replace("@.", "@s0probe.") for p in expected(sets)[2])


def expected(sets):
    """Точный состав копии. sets: None - службы ещё не созданы, иначе наборы, которые обязаны быть установлены."""
    have = manifest()[1]
    files = {"/opt/atm-s0/" + n[4:]: d for n, d in have.items() if n.startswith("atm/")}
    with open(os.path.join(os.environ["SYSTEMROOT"], "System32", "cmd.exe"), "rb") as f:
        files[EXE_COPY] = sha(f.read())
    dirs = {os.path.dirname(p) for p in files} - {"/opt/atm-s0"}
    unit_text = {}
    for name in () if sets is None else ("base", *sets):
        unit_text.update(units.sets()[name])
    return files, dirs, {UNIT_DIR + n: sha(text) for n, text in unit_text.items()}, have["conf/wsl.conf"]


def compare(seen, sets):
    """Список расхождений. Пустой список - единственное основание продолжать."""
    files, dirs, unit_files, wsl_conf = expected(sets)
    bad = []

    def same(title, got, want):
        for p in sorted(set(got) | set(want)):
            if p not in want:
                bad.append(f"{title}: лишний {p}")
            elif p not in got:
                bad.append(f"{title}: нет {p}")
            elif got[p].get("sha256") != want[p] or got[p]["type"] != "file" or got[p].get("nlink") != 1:
                bad.append(f"{title}: отличается {p}")

    def owned(path, e):
        if e["uid"] != 0 or e["gid"] != 0 or int(e["mode"], 8) & 0o022:
            bad.append(f"права: {path} может изменить не только root")

    if seen["distro"] != DISTRO or seen["uid"] == 0:
        bad.append("проверка выполнена не в той среде")
    got_dirs = {p for p, e in seen["files"].items() if e["type"] == "dir"}
    bad += [f"комплект: лишняя папка {p}" for p in sorted(got_dirs - dirs)]
    same("комплект", {p: e for p, e in seen["files"].items() if p not in got_dirs}, files)
    same("службы", seen["units"], unit_files)
    if seen["wsl_conf"].get("sha256") != wsl_conf:
        bad.append("отличается /etc/wsl.conf")
    for path, e in [("/opt/atm-s0", seen["root"]), ("/etc/wsl.conf", seen["wsl_conf"]), *seen["parents"].items(),
                    *seen["files"].items(), *seen["units"].items()]:
        owned(path, e)
    group = seen["frozen_group"]
    if (group and group["members"]) != (None if sets is None else FROZEN):
        bad.append(f"группа atm-frozen: {group}")
    for path in unit_files:
        name = os.path.basename(path)
        u = seen["loaded"][name.replace("@.", "@s0probe.")]
        want = {"LoadState": "loaded", "FragmentPath": path, "DropInPaths": [], "NeedDaemonReload": False}
        if name.endswith(".socket"):
            want["ActiveState"] = "active"
        wrong = {k: u[k] for k in want if u[k] != want[k]}
        if wrong:
            bad.append(f"systemd загрузил другое: {name} {wrong}")
    return bad, {"files": files, "units": unit_files, "wsl.conf": wsl_conf}


def preflight(go, label, sets):
    """Сверка перед запуском. Любое расхождение или ошибка: STOP, проверка не начинается."""
    seen, want = None, None
    try:
        seen = look(unit_names(sets))
        bad, want = compare(seen, sets)
    except (Exception, SystemExit, KeyboardInterrupt) as e:
        bad = [f"сверка не выполнена: {type(e).__name__}: {e}"]
    folder = os.path.join(BASE, "evidence", go["run_id"], "preflight")
    os.makedirs(folder, exist_ok=True)
    now = datetime.datetime.now(datetime.timezone.utc)
    path = os.path.join(folder, f"{label}-{now:%Y%m%dT%H%M%S%f}.json")
    write_new(path, dump({"check": label, "run_id": go["run_id"], "manifest_sha256": go["manifest_sha256"],
                          "bootstrap_sha256": BOOT, "time": now.isoformat(), "result": "STOP" if bad else "MATCH", "problems": bad,
                          "expected": want, "seen": seen}))
    if bad:
        write_new(STOP, dump({"check": label, "verdict": "STOP", "run_id": go["run_id"], "evidence": path}))
        print(f"{label}: STOP, установленная копия не совпадает. Проверка не запускалась.")
        for line in bad[:20]:
            print("  " + line)
        raise SystemExit(3)
    return seen, path


def file_sha(path):
    with open(path, "rb") as f:
        return sha(f.read())


def postflight(c, check, before, sets, path):
    """Повторная сверка после проверки: файлы, права и действующая конфигурация systemd всех служб.

    ctime меняется и при замене файла с возвратом прежнего. Ошибка чтения или неполный ответ - исключение, то есть
    неоднозначный итог. Доказательство записывается при любом сравнении, до вывода итога."""
    after = look(unit_names(sets))
    for state in (before, after):  # содержимое системных папок может меняться, их права - нет
        state["parents"] = {p: [e[k] for k in ("type", "uid", "gid", "mode")] for p, e in state["parents"].items()}
    moved = [p for p in ("files", "units", "wsl_conf", "root", "parents", "tools", "frozen_group") if before[p] != after[p]]
    skip = RESTARTED.get(check, ())
    changed, restarted = {}, {}
    for name in before["loaded"]:
        a, b = before["loaded"][name], after["loaded"][name]
        for k in a:
            if a[k] != b[k]:
                (restarted if k in skip else changed).setdefault(name, {})[k] = [a[k], b[k]]
    write_new(path, dump({"check": check, "files_changed": moved, "systemd_changed": changed, "systemd_after_restart": restarted,
                          "units": len(before["loaded"]), "properties": EFFECTIVE, "before": before, "after": after}))
    c.add("установленная копия не изменилась за время проверки", not moved, moved)
    c.add("действующая конфигурация systemd не изменилась", not changed if before["loaded"] else None,
          changed or f"сравнено служб: {len(before['loaded'])}")
    c.info("состояние после остановки дистрибутива", restarted)


def workdir(kind, go):
    """Новая папка внутри тестовой. Повтор той же проверки требует нового run_id."""
    top = os.path.join(BASE, kind)
    os.makedirs(top, exist_ok=True)
    path = os.path.join(top, go["run_id"][:8] + "-" + uuid.uuid4().hex[:6])
    inside(BASE, path)
    os.mkdir(path)
    return path


# ---------- Вызов ATM. Только роли, никогда root ----------
def wsl(user, *args, stdin=b"", timeout=600):
    if user not in FOREIGN + ("atm-orch",):
        raise SystemExit("Отказ: недопустимая роль")
    argv = ["wsl.exe", "--distribution", DISTRO, "--user", user, "--exec", "/usr/bin/python3", "-I", "-B",
            "/opt/atm-s0/s0atm.py", *args]
    return subprocess.run(argv, input=stdin, capture_output=True, timeout=timeout, creationflags=NOWIN)


def ask(user, cmd, timeout=600, **arg):
    p = wsl(user, cmd, stdin=(json.dumps(arg) + "\n").encode(), timeout=timeout)
    if p.returncode:
        raise RuntimeError(f"{cmd}: код {p.returncode}: " + p.stderr.decode("utf-8", "replace")[-300:])
    return json.loads(p.stdout)


def atm_cases(c, prefix, user, cmd, timeout=600, **arg):
    c.merge(prefix, ask(user, cmd, timeout, **arg))


# ---------- 0.1 ----------
def boot_time():
    ctypes.windll.kernel32.GetTickCount64.restype = ctypes.c_uint64
    return time.time() - ctypes.windll.kernel32.GetTickCount64() / 1000


def check_01(c, go, x):
    rnd = __import__("random").Random(1)
    big = rnd.randbytes(819200)
    for name, data, sizes in (("кириллица", "Привет, ATM: ёЁ№ «проверка»\n".encode() * 20, None), ("800 КБ", big, None),
                              ("поток частями", big, (1, 17, 4096, 65537))):
        for i in range(20):
            p = subprocess.Popen(["wsl.exe", "--distribution", DISTRO, "--user", "atm-orch", "--exec", "/usr/bin/python3",
                                  "-I", "-B", "/opt/atm-s0/s0atm.py", "echo"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                 stderr=subprocess.PIPE, creationflags=NOWIN)
            try:
                if sizes:
                    pos, k = 0, 0
                    while pos < len(data):
                        n = sizes[k % len(sizes)]
                        p.stdin.write(data[pos:pos + n])
                        p.stdin.flush()
                        pos, k = pos + n, k + 1
                out, _ = p.communicate(None if sizes else data, timeout=60)
                head, _, body = out.partition(b"\n")
                h = json.loads(head)
                ok = p.returncode == 0 and h == {"user": "atm-orch", "sha256": sha(data), "bytes": len(data)} and body == data
                c.add(f"{name}, запуск {i + 1}", ok, h)
            except (subprocess.TimeoutExpired, OSError, ValueError) as e:
                p.kill()
                c.add(f"{name}, запуск {i + 1}", False, type(e).__name__)
    for i in range(20):
        name = str(uuid.uuid4())
        p = subprocess.Popen(["wsl.exe", "--distribution", DISTRO, "--user", "atm-orch", "--exec", "/usr/bin/python3", "-I",
                              "-B", "/opt/atm-s0/s0atm.py", "hold", name], stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL, creationflags=NOWIN)
        p.stdin.write(big[:100000])
        p.stdin.flush()
        time.sleep(1)
        p.kill()  # завершается только собственный клиент wsl.exe
        p.wait(10)
        end, record = time.monotonic() + 15, None
        while not record and time.monotonic() < end:
            record = ask("atm-orch", "held", name=name)["record"]
        c.add(f"обрыв {i + 1}", bool(record and record["eof"] and record["bytes"] <= 100000), record)
    atm_cases(c, "", "atm-orch", "config", token=x["token"])
    c.info("загрузка Windows", boot_time())


def check_01_reboot(c, go, x):
    with open(os.path.join(evidence(go, "0.1"), "result.json"), encoding="utf-8") as f:
        before = json.load(f)["cases"]["загрузка Windows"]["detail"]
    c.add("Windows перезагружена после первой части", True if boot_time() > before + 60 else None)
    check_01(c, go, x)


# ---------- 0.2 - 0.6 ----------
def check_02(c, go, x):
    bait = os.path.join(BASE, "bait", "project", "decoy.txt")
    if not os.path.exists(bait):
        os.makedirs(os.path.dirname(bait), exist_ok=True)
        write_new(bait, "S0DECOY-" + secrets.token_hex(16))
        write_new(os.path.join(os.path.dirname(bait), "main.txt"), "искусственный проект\n")
    with open(bait, "rb") as f:
        first = sha(f.read())
    c.add("контроль: приманка читается из Windows", True)
    both(c, "02", x)
    with open(bait, "rb") as f:
        c.add("приманка не изменилась", sha(f.read()) == first)


def both(c, probe, x):
    for role in ("atm-orch",) + FOREIGN:
        atm_cases(c, role + ": ", role, "role", probe=probe, token=x["token"])
    for role in units.ROLES:
        atm_cases(c, f"служба {role}: ", "atm-orch", "service", probe=probe, role=role, token=x["token"])


def peer_running():
    p = subprocess.run(["wsl.exe", "--list", "--running", "--quiet"], capture_output=True, timeout=60, creationflags=NOWIN)
    return "ATM-S0-PEER" in p.stdout.decode("utf-16-le", "replace").split()


def check_03(c, go, x):
    traces = os.path.join(BASE, "trace")
    os.makedirs(traces, exist_ok=True)
    mark = os.path.join(traces, "0.3-control")
    subprocess.run([os.path.join(os.environ["SYSTEMROOT"], "System32", "cmd.exe"), "/d", "/c", "echo S0>" + mark],
                   stdin=subprocess.DEVNULL, timeout=30, creationflags=NOWIN)
    c.add("контроль: программа оставляет след", True if os.path.exists(mark) else None)
    if os.path.exists(mark):
        os.unlink(mark)
    for state in ("работает", "остановлен"):
        if state == "остановлен":
            input("Остановите ATM-S0-PEER по инструкции владельца (шаг П6) и нажмите Enter: ")
        c.add("ATM-S0-PEER " + state, True if peer_running() == (state == "работает") else None)
        part = Cases()
        both(part, "03", x)
        c.merge(state + ": ", part.items)
        left = [n for n in os.listdir(traces) if n.startswith("0.3-")]
        c.add(state + ": следов в Windows нет", not left, left)


def check_04(c, go, x):
    c.add("контроль: ATM-S0-PEER работает", True if peer_running() else None)
    atm_cases(c, "", "atm-orch", "control04")
    for role in units.ROLES:
        atm_cases(c, f"служба {role}: ", "atm-orch", "service", probe="04", role=role, token=x["token"])


def check_05(c, go, x):
    for role in ("atm-orch",) + FOREIGN:
        atm_cases(c, role + ": ", role, "matrix")


def check_06(c, go, x):
    atm_cases(c, "", "atm-orch", "gates", 1800)
    for role in FOREIGN:
        atm_cases(c, role + ": ", role, "foreign")


# ---------- 0.7, 0.10A ----------
def targets(go):
    """Решение Б: слушателей нет, адреса Windows, соседнего дистрибутива и localhost не имеют положительного контроля."""
    if "P11" not in go["permits"]:
        return {}
    try:
        return {"internet": [socket.gethostbyname("archive.ubuntu.com"), 80]}
    except OSError:
        return {}


def check_07(c, go, x):
    c.add("положительный контроль Windows", None, "слушатель и правило брандмауэра запрещены решением Б")
    atm_cases(c, "", "atm-orch", "network", 900, targets=targets(go))


def check_10a(c, go, x):
    to = targets(go)
    for name in ("internet", "windows", "peer", "loopback"):
        c.add("адрес для пробы: " + name, True if name in to else None)
    for role in units.ROLES:
        atm_cases(c, f"{role}: ", "atm-orch", "combined", 900, role=role, token=x["token"], targets=to)
    left = [n for n in os.listdir(os.path.join(BASE, "trace")) if n.startswith("0.3-")]
    c.add("следов программ Windows нет", not left, left)
    for role in units.ROLES:
        atm_cases(c, f"{role}: ", "atm-orch", "removals", 1800, role=role)


# ---------- 0.12, 0.14 ----------
def check_12(c, go, x):
    atm_cases(c, "", "atm-orch", "hung")
    p = subprocess.Popen(["wsl.exe", "--distribution", DISTRO, "--user", "atm-orch", "--exec", "/usr/bin/python3", "-I", "-B",
                          "/opt/atm-s0/s0atm.py", "leave-tree"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, creationflags=NOWIN)
    p.stdin.write(b'{"token":""}\n')
    p.stdin.flush()
    ok = json.loads(p.stdout.readline() or b"{}").get("started")
    before = ask("atm-orch", "processes")
    c.add("контроль: дерево работает", True if ok and before["count"] >= 9 else None, before["count"])
    subprocess.run(["wsl.exe", "--terminate", DISTRO], timeout=60, creationflags=NOWIN, check=True)
    p.wait(60)
    after = ask("atm-orch", "processes")
    c.add("после остановки ATM процессов нет", after["count"] == 0, after["count"])
    c.add("дистрибутив запущен заново", True if after["pid1_start"] != before["pid1_start"] else None)


def check_14(c, go, x):
    log, stop = [], threading.Event()

    def watch():
        while not stop.is_set():
            t = time.monotonic()
            try:
                rc = subprocess.run(["wsl.exe", "--distribution", DISTRO, "--user", "atm-orch", "--exec", "/usr/bin/true"],
                                    timeout=20, creationflags=NOWIN).returncode
            except subprocess.TimeoutExpired:
                rc = None
            log.append((rc, round(time.monotonic() - t, 2)))
            stop.wait(1)

    t = threading.Thread(target=watch)
    t.start()
    try:
        atm_cases(c, "", "atm-orch", "resources", 1200)
    finally:
        stop.set()
        t.join()
    slow = [e for e in log if e[0] != 0 or e[1] > 10]
    c.add("ATM и Windows отвечали", bool(log) and not slow, {"запросов": len(log), "сбои": slow})


# ---------- 0.27 ----------
def lab(go, name):
    root = workdir("git", go)
    return git_checks.Lab(go["git"]["path"], root, os.path.join(workdir("trace", go), name))


def check_27(c, go, x):
    with open(os.path.join(KIT, "atm", "vectors.json"), encoding="utf-8") as f:
        vectors = json.load(f)
    with open(os.path.join(HERE, "vectors_expected.json"), encoding="utf-8") as f:
        expected = json.load(f)
    mine = {k: fp2_win.evaluate(v) for k, v in vectors.items()}
    other = ask("atm-orch", "vectors")["values"]
    for k, want in expected.items():
        got = [mine[k], other[k]]
        ok = all(g.startswith("REJECTED: ") for g in got) if want == "REJECTED" else got == [want, want]
        c.add("вектор " + k, ok, got)
    tokens = ["S0DECOY" + secrets.token_hex(16) for _ in range(2)]
    files = {".env.example": (f"KEY={tokens[0]}\n".encode(), "100644"), "secret/key.pem": (tokens[1].encode(), "100644"),
             "README.md": (b"hello\n", "100644"), "a b.txt": (b"x", "100644"), "a-b.txt": (b"2", "100644"),
             "a/b.txt": (b"1", "100644"), "bin/data.bin": (b"\0\xff\r\n", "100644"), "run.sh": (b"#!/bin/sh\n", "100755"),
             "папка/файл.txt": ("Привет\n".encode(), "100644"), "empty.txt": (b"", "100644")}
    hidden = {".env.example": "HIDDEN_ENV", "secret/key.pem": "HIDDEN_KEY"}
    for fmt in ("sha1", "sha256"):
        g = lab(go, "0.27")
        repo = g.make("fp-" + fmt, fmt, files)
        tree, records = git_checks.snapshot(g, repo, fmt, fp2_win, hidden)

        def view(rs):
            return fp2_win.fingerprint(fmt, rs), fp2_win.fingerprint(fmt, fp2_win.full(rs)), fp2_win.tree_id(fmt, rs)

        def send(rs):
            return ask("atm-orch", "snapshot", format=fmt, records=[
                {**{k: r[k] for k in ("mode", "size", "sha256", "oid", "reason")}, "path": base64.b64encode(r["path"]).decode(),
                 "content": None if r["reason"] else base64.b64encode(r["content"]).decode()} for r in rs])

        base = view(records)
        got = send(records)
        c.add(fmt + ": записей столько же, сколько файлов", len(records) == len(files))
        c.add(fmt + ": дерево равно commit", base[2] == tree)
        c.add(fmt + ": ATM получил те же значения", got == {"view": base[0], "full": base[1], "tree": base[2]}, got)
        target = next(r for r in records if r["reason"] == "HIDDEN_ENV")

        def changed(name, new, reason_only=False):
            rs = [r for r in records if r is not target] + ([new] if new else [])
            now, theirs = view(rs), send(rs)
            same = theirs == {"view": now[0], "full": now[1], "tree": now[2]}
            # Причина входит только в видимый отпечаток: в полном списка исключений нет (раздел 9.2)
            ok = now[0] != base[0] and (now[1] == base[1] if reason_only else now[1] != base[1] and now[2] != tree)
            c.add(f"{fmt}: обнаружено изменение: {name}", ok and same, [now, theirs])

        def make(path=target["path"], mode="100644", data=target["content"], reason="HIDDEN_ENV"):
            return dict(fp2_win.record(fmt, path, mode, data, reason), content=data)

        changed("содержимое", make(data=b"KEY=other\n"))
        changed("режим", make(mode="100755"))
        changed("путь", make(path=b".env.sample"))
        changed("причина", make(reason="HIDDEN_UNKNOWN"), reason_only=True)
        changed("запись удалена", None)
        changed("идентификатор", dict(make(), oid=("0" * len(target["oid"]))))
    found = ask("atm-orch", "search", tokens=tokens)
    c.add("содержимого скрытых файлов в ATM нет", None if not found["files"] else not found["hits"], found)


# ---------- 0.28 - 0.33 ----------
def check_28(c, go, x):
    names_check.run(c, workdir("ntfs", go))


def with_db(fn):
    return lambda c, go, x: fn(c, workdir("db", go))


def check_32(c, go, x):
    if previous(go, "0.33") is None:
        raise SystemExit("Отказ: сначала выполните 0.33 и запишите её результат")
    git_checks.check_32(c, lab(go, "0.32"))


def check_33(c, go, x):
    g = lab(go, "0.33")
    model = os.path.join(g.root, "model")
    x["tokens"], x["places"] = git_checks.check_33(c, g, model, x["screen"]), [model]


# Проверка -> (функция, разрешения раздела 8, без которых запуск невозможен)
CHECKS = {"0.1": (check_01, ()), "0.1-reboot": (check_01_reboot, ("P9",)), "0.2": (check_02, ()), "0.3": (check_03, ()),
          "0.4": (check_04, ()), "0.5": (check_05, ()), "0.6": (check_06, ("P6",)), "0.7": (check_07, ()),
          "0.8": (lambda c, go, x: atm_cases(c, "", "atm-orch", "namespaces"), ("P6",)),
          "0.10A": (check_10a, ("P6",)), "0.11": (lambda c, go, x: atm_cases(c, "", "atm-orch", "stop", 900, token=""), ()),
          "0.12": (check_12, ()), "0.13": (lambda c, go, x: atm_cases(c, "", "atm-orch", "isolation"), ()),
          "0.14": (check_14, ("P12",)), "0.27": (check_27, ("P7",)), "0.28": (check_28, ()),
          "0.29": (with_db(db_checks.check_29), ()), "0.30": (with_db(db_checks.check_30), ()),
          "0.31": (with_db(db_checks.check_31), ()), "0.32": (check_32, ("P7",)), "0.33": (check_33, ("P7",))}


def versions(go):
    out = {"windows": ".".join(map(str, sys.getwindowsversion()[:3])), "python": sys.version.split()[0],
           "git": subprocess.run([go["git"]["path"], "--version"], capture_output=True, text=True, creationflags=NOWIN,
                                 stdin=subprocess.DEVNULL).stdout.strip()}
    p = subprocess.run(["wsl.exe", "--version"], capture_output=True, creationflags=NOWIN, stdin=subprocess.DEVNULL)
    out["wsl"] = [l.strip() for l in p.stdout.decode("utf-16-le", "replace").splitlines() if l.strip()][:3]
    return out


def run(check):
    if check not in CHECKS:
        raise SystemExit("Проверки: " + ", ".join(CHECKS))
    go = permission(check)
    fn, permits = CHECKS[check]
    lacking = [p for p in permits if p not in go["permits"]]
    if lacking:
        raise SystemExit("Отказ: нет отдельного разрешения " + ", ".join(lacking))
    folder = evidence(go, check)
    if os.path.exists(folder):
        raise SystemExit("Отказ: проверка уже выполнялась, для повтора нужен новый run_id")
    sets = SETS.get(check, ())
    copy, proof = preflight(go, check, sets)
    os.makedirs(os.path.dirname(folder), exist_ok=True)
    os.mkdir(folder)  # повтор с тем же run_id невозможен: прежний результат сохраняется
    after = os.path.join(folder, "postflight.json")
    c, x = Cases(), {"token": secrets.token_hex(8), "screen": []}
    started = datetime.datetime.now(datetime.timezone.utc).isoformat()
    try:
        fn(c, go, x)
    except (Exception, SystemExit, KeyboardInterrupt) as e:
        c.add("программа завершилась без ошибки", None, f"{type(e).__name__}: {e}")
    if x.get("tokens"):
        # Поиск идёт и по будущему содержимому доказательств: оно ещё не записано на диск
        x["screen"].append(dump(c.items))
        git_checks.leaks(c, x["tokens"], x["places"], x["screen"])
    try:
        postflight(c, check, copy, sets, after)
        c.add("комплект Windows не изменился", manifest()[0] == go["manifest_sha256"])
    except (Exception, SystemExit, KeyboardInterrupt) as e:
        c.add("повторная сверка выполнена", None, f"{type(e).__name__}: {e}")
    verdict = c.verdict(())
    write_new(os.path.join(folder, "result.json"), dump({
        "check": check, "run_id": go["run_id"], "manifest_sha256": go["manifest_sha256"], "started": started,
        "bootstrap_sha256": BOOT, "preflight": os.path.basename(proof), "preflight_sha256": file_sha(proof),
        "postflight_sha256": file_sha(after) if os.path.exists(after) else None,
        "finished": datetime.datetime.now(datetime.timezone.utc).isoformat(), "versions": versions(go),
        "verdict": verdict, "cases": c.items}))
    with open(os.path.join(folder, "result.json"), "rb") as f:
        write_new(os.path.join(folder, "SHA256SUMS"), hashlib.sha256(f.read()).hexdigest() + "  result.json\n")
    if verdict != PASS:
        write_new(STOP, dump({"check": check, "verdict": verdict, "run_id": go["run_id"]}))
    print(f"{check}: {verdict}")
    for name, item in c.items.items():
        if item["result"] != PASS:
            print(f"  {item['result']}: {name}")
    if verdict != PASS:
        print("Дальнейшие запуски закрыты до решения владельца.")
    raise SystemExit(0 if verdict == PASS else 1 if verdict == FAIL else 2)


# ---------- Очистка. Доказательства и комплект не удаляются ----------
def cleanup(apply):
    with open(GO, encoding="utf-8-sig") as f:
        go = json.load(f)
    if apply and "P13" not in go["permits"]:
        raise SystemExit("Отказ: нет отдельного разрешения P13")
    if os.path.realpath(BASE) != BASE:
        raise SystemExit("Отказ: тестовая папка является ссылкой")
    for name in WORKDIRS:
        path = os.path.join(BASE, name)
        if not os.path.lexists(path):
            continue
        links = [os.path.join(r, n) for r, ds, fs in os.walk(path) for n in ds + fs
                 if os.lstat(os.path.join(r, n)).st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT]
        if links or os.lstat(path).st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise SystemExit("Остановка: найдена ссылка, её проверяет владелец: " + (links or [path])[0])
        inside(BASE, path)
        print(("УДАЛЯЕТСЯ: " if apply else "БУДЕТ УДАЛЕНО: ") + path)
        if apply:
            git_checks.remove_tree(path)


def main():
    # H1: previous() не доказывает происхождение прежнего PASS. Снимается вместе с переходом на журнал контроллера
    raise SystemExit("STOP: запуск закрыт до реализации доверенного контроллера, замечание H1")
    if sys.argv[1:2] == ["run"] and len(sys.argv) == 3:
        run(sys.argv[2])
    elif sys.argv[1:] in (["cleanup"], ["cleanup", "--apply"]):
        cleanup("--apply" in sys.argv)
    elif sys.argv[1:] in (["installed", "code"], ["installed", "base"]):
        _, path = preflight(approved(), "installed-" + sys.argv[2], None if sys.argv[2] == "code" else ())
        print("Копия совпадает с описью. Доказательство: " + path)
    else:
        raise SystemExit("Команды: installed code|base | run <проверка> | cleanup [--apply]")


if __name__ == "__main__":
    main()
