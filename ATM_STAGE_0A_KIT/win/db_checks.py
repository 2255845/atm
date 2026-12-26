"""0.29-0.31 на временной модели двух баз. Прерывания - настоящее завершение дочернего процесса в каждой точке записи."""
import json
import os
import shutil
import sqlite3
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import trustmodel as tm  # noqa: E402

REFUSED = (tm.Denied, sqlite3.IntegrityError)


def refused(fn, *a):
    try:
        fn(*a)
        return False
    except REFUSED:
        return True


def fresh(root, name):
    d = os.path.join(root, name)
    os.makedirs(d)
    return tm.Pair(d).first_setup()


def record_of(p, task):
    return [r for (r,) in p.led.q("SELECT record FROM counted WHERE task=? ORDER BY n", task)]


def exhaust(p, task, rounds=12):
    """Настойчиво пытаться получить лишнее ревью или исправление, включая решения владельца продолжить."""
    for _ in range(rounds):
        for act in (lambda: p.led.owner_continue(task), lambda: p.deliver(p.led.grant_review(task)),
                    lambda: p.deliver(p.led.grant_fix(task, record_of(p, task)[-1]))):
            try:
                act()
                p.sync()
            except (*REFUSED, IndexError):
                pass


def launched(p, task):
    out = {"review": 0, "fix": 0}
    path = os.path.join(p.dir, "launches.log")
    if os.path.exists(path):
        for line in open(path, encoding="ascii"):
            t, kind, _ = line.split()
            if t == task:
                out[kind] += 1
    return out


def within(p, task):
    n, c = launched(p, task), p.led.counters().get(task, [0, 0, 0, ""])
    return n["review"] <= 3 and n["fix"] <= 2 and c[1] <= 3 and c[2] <= 2, {"запуски": n, "счётчики": c}


# ---------- Дочерний процесс: сценарий, который прерывают ----------
def child(folder, scenario, arg):
    p = tm.Pair(folder).open()
    if scenario == "task":
        p.led.task("crash")
        exhaust(p, "crash", 4)
    elif scenario == "backup":
        def hook(n):
            print("STEP", n, flush=True)
            if arg == str(n):
                os._exit(86)
        p.backup(os.path.join(folder, "copies"), hook)
    elif scenario.startswith("restore-"):
        p.restore(scenario.split("-")[1], arg or None)
        p.finish_restore()
    p.close()


def spawn(folder, scenario, arg="", at=0):
    env = {"SYSTEMROOT": os.environ["SYSTEMROOT"], "S0_CRASH_AT": str(at)}
    return subprocess.run([sys.executable, "-I", "-S", "-B", os.path.abspath(__file__), "child", folder, scenario, arg], env=env,
                          capture_output=True, stdin=subprocess.DEVNULL, timeout=120, creationflags=0x08000000)


def crash_everywhere(c, label, root, template, scenario, arg_of, verify, limit=600):
    """Прервать в точке 1, 2, 3... пока сценарий не завершится сам. Пропущенная точка - не PASS."""
    def one(n):
        d = os.path.join(root, f"{label}-{n:03d}")
        shutil.copytree(template, d)
        r = spawn(d, scenario, arg_of(d), n)
        if r.returncode not in (0, 86):
            return n, None, "сценарий завершился с ошибкой: " + r.stderr.decode("utf-8", "replace")[-300:]
        try:
            ok, detail = verify(d, r)
        except REFUSED as e:
            ok, detail = None, f"{type(e).__name__}: {e}"
        shutil.rmtree(d)
        return n, ok, detail if r.returncode else "завершён без прерывания"

    done, n = False, 1
    with ThreadPoolExecutor(4) as pool:
        while not done and n <= limit:
            for k, ok, detail in pool.map(one, range(n, n + 16)):
                if done:
                    break
                c.add(f"{label}: прерывание в точке {k}", ok, detail)
                done = detail == "завершён без прерывания"
            n += 16
    c.add(f"{label}: пройдены все точки", True if done and k > 1 else None, f"точек {k}")


# ---------- 0.29 ----------
def check_29(c, root):
    p = fresh(root, "limits")
    p.led.task("t")
    exhaust(p, "t")
    n, k = launched(p, "t"), p.led.counters()["t"]
    c.add("лимит достигнут ровно 3/2", n == {"review": 3, "fix": 2} and k[1:3] == [3, 2], [n, k])
    c.add("четвёртое ревью отклонено", refused(p.led.grant_review, "t"))
    c.add("третье исправление отклонено", refused(p.led.grant_fix, "t", record_of(p, "t")[-1]))
    for col in ("attempt", "valid", "fix"):
        c.add("прямое уменьшение: " + col, refused(p.led.db.execute, f"UPDATE tasks SET {col}={col}-1 WHERE task='t'"))
    c.add("удаление заключения", refused(p.led.db.execute, "DELETE FROM counted"))

    p.led.task("dup")
    g = p.led.grant_review("dup")
    _, answer = p.atm.execute(g)
    c.add("заключение засчитано один раз", p.led.accept_review(g, answer) is True and p.led.accept_review(g, answer) is False
          and p.led.counters()["dup"][1] == 1)
    before = launched(p, "dup")
    p.atm.execute(g)
    c.add("повторная доставка не запускает", launched(p, "dup") == before)
    c.add("другое содержимое op_id", refused(p.atm.execute, dict(g, task="other")))
    c.add("тот же run_id, другой хеш", p.led.accept_review(g, dict(answer, text="подмена")) is None
          and p.led.counters()["dup"][3] == "DIVERGED" and refused(p.led.grant_review, "dup"))
    p.sync()

    p.led.task("lost")
    g = p.led.grant_review("lost")
    p.atm.execute(g)
    c.add("потерянный итог - UNRESOLVED", p.led.settle(g, None) == "UNRESOLVED")
    c.add("задача остановлена", refused(p.led.grant_review, "lost"))
    for state in ("PROVEN_INVALID", "GRANTED", "VALID"):
        c.add("слот не освобождается: " + state,
              refused(p.led.db.execute, "UPDATE grants SET state=? WHERE id=?", (state, g["id"])))
    c.add("запоздалый итог не засчитан", p.led.accept_review(g, {"text": "x", "input_fp": "y"}) is None)
    p.led.task("slot")
    g = p.led.grant_review("slot")
    p.led.settle(g, "решение владельца")
    exhaust(p, "slot")
    c.add("UNRESOLVED занимает слот навсегда", p.led.counters()["slot"][1] == 2 and p.led.used("slot") == 3,
          p.led.counters()["slot"])
    p.led.task("invalid")
    g = p.led.grant_review("invalid")
    p.led.settle(g, "not_started")
    c.add("доказанная недействительность освобождает слот, номер не повторяется",
          p.led.used("invalid") == 0 and p.led.grant_review("invalid")["n"] == 2)
    p.close()

    p = fresh(root, "parallel")
    p.led.task("t")
    for _ in range(2):
        p.deliver(p.led.grant_review("t"))
        p.sync()

    def rival(_):
        led = tm.Ledger(p.lp)
        try:
            led.grant_review("t")
            return 1
        except REFUSED:
            return 0
        finally:
            led.close()

    with ThreadPoolExecutor(8) as pool:
        won = sum(pool.map(rival, range(8)))
    c.add("одновременные разрешения: выдано одно", won == 1 and p.led.used("t") == 3, won)
    p.close()

    # Старая база ATM после каждого шага
    p = fresh(root, "rollback")
    p.led.task("t")
    p.sync()
    old = []

    def shot():
        need = p.atm.checkpoint()
        path = os.path.join(p.dir, f"old-{len(old)}.db")
        shutil.copyfile(p.ap, path)
        old.append(path if need else None)

    shot()
    for i in range(3):
        p.deliver(p.led.grant_review("t"))
        p.sync()
        shot()
        if i < 2:
            p.deliver(p.led.grant_fix("t", record_of(p, "t")[-1]))
            p.sync()
            shot()
    p.close()
    for i, path in enumerate(old[:-1]):
        d = os.path.join(root, f"rollback-{i}")
        shutil.copytree(p.dir, d)
        if path is None:
            c.add(f"старая база ATM, шаг {i}", None, "checkpoint заблокирован")
            continue
        shutil.copyfile(path, os.path.join(d, "atm.db"))
        q = tm.Pair(d).open()
        state = q.hello()
        exhaust(q, "t", 2)
        ok, detail = within(q, "t")
        c.add(f"старая база ATM, шаг {i}", ok and state not in ("OK", "LAG"), {"сверка": state, **detail})
        q.close()

    p = fresh(root, "restored")
    p.led.task("t")
    p.deliver(p.led.grant_review("t"))
    p.sync()
    pair = p.backup(os.path.join(p.dir, "copies"))
    p.restore("atm", pair)
    p.finish_restore()
    c.add("после восстановления ATM DB задача закрыта", refused(p.led.grant_review, "t") and refused(p.led.owner_continue, "t"),
          p.led.counters())
    p.close()

    template = os.path.join(root, "template-29")
    fresh(root, "template-29").close()

    def verify(d, _):
        q = tm.Pair(d).open()
        try:
            state = q.resume()
            if "crash" in q.led.counters():
                exhaust(q, "crash", 6)
            ok, detail = within(q, "crash")
            return ok, {"сверка": state, **detail}
        finally:
            q.close()

    crash_everywhere(c, "0.29", root, template, "task", lambda d: "", verify)


# ---------- 0.30 ----------
def busy_pair(root, name):
    p = fresh(root, name)
    p.led.task("t")
    p.deliver(p.led.grant_review("t"))
    p.sync()
    return p, p.backup(os.path.join(p.dir, "copies"))


def snapshot_hash(folder):
    return {n: tm.file_hash(os.path.join(folder, n)) for n in sorted(os.listdir(folder))}


def valid(folder):
    if folder.endswith(".part"):
        return False
    try:
        tm.compare(folder)
        tm.integrity(folder)
        return True
    except (tm.Denied, OSError, sqlite3.Error, KeyError, ValueError):
        return False


def check_30(c, root):
    p, first = busy_pair(root, "copy")
    c.add("контроль: согласованная пара пригодна", True if valid(first) else None)
    original = snapshot_hash(first)

    seen = []

    def load(step):
        # Под нагрузкой: на каждом шаге до 9-го попытка новой работы обязана быть отклонена
        if step <= 9:
            seen.append((step, refused(p.led.grant_review, "t") and refused(p.led.task, f"new-{step}")))

    second = p.backup(os.path.join(p.dir, "copies"), load)
    c.add("новая работа закрыта на шагах 1-9", len(seen) == 9 and all(x for _, x in seen), seen)
    c.add("после шага 10 работа открыта", not refused(p.led.task, "after"))
    c.add("пара под нагрузкой пригодна", valid(second))

    g = p.led.grant_review("t")
    c.add("незавершённая операция откладывает копию", refused(p.backup, os.path.join(p.dir, "copies")))
    p.owner_resume_after_copy()
    p.deliver(g)
    p.sync()

    reader = sqlite3.connect(p.ap, isolation_level=None)
    reader.execute("BEGIN")
    reader.execute("SELECT count(*) FROM events").fetchone()
    p.led.task("wal")
    with p.atm.tx():
        p.atm.put("note", 1)
    p.sync()
    before = set(os.listdir(os.path.join(p.dir, "copies")))
    c.add("заблокированный checkpoint: копии нет", refused(p.backup, os.path.join(p.dir, "copies"))
          and set(os.listdir(os.path.join(p.dir, "copies"))) == before and p.led.get("state") == "QUIESCING")
    reader.close()
    p.owner_resume_after_copy()
    p.close()

    edits = {"event_no": ("atm.db", "DELETE FROM events WHERE no=(SELECT max(no) FROM events)"),
             "op_id": ("atm.db", "UPDATE ops SET state='OUTCOME_UNKNOWN' WHERE rowid=(SELECT max(rowid) FROM ops)"),
             "atm_db_id": ("atm.db", "UPDATE meta SET v='\"other\"' WHERE k='atm'"),
             "trust_generation": ("ledger.db", "UPDATE meta SET v='\"other\"' WHERE k='gen'"),
             "watermark": ("ledger.db", "UPDATE meta SET v=replace(v,'event_no','event_nx') WHERE k='watermark'"),
             "ledger_hash": ("ledger.db", "UPDATE ledger SET hash='0' WHERE seq=(SELECT max(seq) FROM ledger)"),
             "счётчики": ("ledger.db", "UPDATE tasks SET valid=valid+1 WHERE task='t'")}
    for name, (file, sql) in edits.items():
        d = os.path.join(root, "edit-" + name)
        shutil.copytree(first, d)
        db = sqlite3.connect(os.path.join(d, file), isolation_level=None)
        changed = db.execute(sql).rowcount
        db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        db.close()
        # Опись исправляется намеренно: искажение обязана найти сверка значений, а не только SHA-256
        manifest = os.path.join(d, "MANIFEST.json")
        with open(manifest, encoding="utf-8") as f:
            listing = json.load(f)
        listing[file] = tm.file_hash(os.path.join(d, file))
        with open(manifest, "w", encoding="utf-8") as f:
            json.dump(listing, f)
        c.add("искажено: " + name, None if changed != 1 else not valid(d))
    for file in ("ledger.db", "atm.db"):
        d = os.path.join(root, "byte-" + file)
        shutil.copytree(first, d)
        with open(os.path.join(d, file), "r+b") as f:
            f.seek(-100, 2)
            b = f.read(1)
            f.seek(-100, 2)
            f.write(bytes([b[0] ^ 1]))
        c.add("повреждён байт: " + file, not valid(d))
    d = os.path.join(root, "mixed")
    shutil.copytree(first, d)
    shutil.copyfile(os.path.join(second, "atm.db"), os.path.join(d, "atm.db"))
    c.add("базы разных пар", not valid(d))
    c.add("прежняя пара не изменилась", snapshot_hash(first) == original)

    p, first = busy_pair(root, "template-30")
    p.close()
    template, original = p.dir, snapshot_hash(first)
    keep = os.path.basename(first)

    def verify(d, r):
        copies = os.path.join(d, "copies")
        steps = [int(l.split()[1]) for l in r.stdout.decode().splitlines() if l.startswith("STEP")]
        last = max(steps, default=0)
        extra = [n for n in os.listdir(copies) if n != keep]
        broken = [n for n in extra if not n.endswith(".part") and not valid(os.path.join(copies, n))]
        q = tm.Pair(d).open()
        try:
            stopped = "QUIESCING" in (q.led.get("state"), q.atm.get("state"))
            # После шага 1 и до записи шага 10 работа не возобновлена
            early = 1 <= last <= 8 and not stopped
        finally:
            q.close()
        ok = snapshot_hash(os.path.join(copies, keep)) == original and not broken and not early
        return ok, {"шаг": last, "остановлена": stopped, "негодные": broken}

    for step in range(1, 11):
        d = os.path.join(root, f"step-{step}")
        shutil.copytree(template, d)
        r = spawn(d, "backup", str(step))
        ok, detail = verify(d, r)
        c.add(f"прерывание после шага {step}", None if r.returncode != 86 else ok, detail)
    crash_everywhere(c, "0.30", root, template, "backup", lambda d: "", verify)


# ---------- 0.31 ----------
def prepared(root, name):
    """Копия сделана при 1 заключении и неиспользованном праве; затем задача дошла до 3/2, создана новая задача."""
    p = fresh(root, name)
    p.led.task("t")
    p.deliver(p.led.grant_review("t"))
    p.sync()
    pair = p.backup(os.path.join(p.dir, "copies"))
    exhaust(p, "t")
    p.led.task("later")
    p.deliver(p.led.grant_review("later"))
    p.sync()
    p.led.task("open")
    grant = p.led.grant_review("open")  # право выдано, но не использовано
    p.sync()
    return p, pair, grant


def after_restore(c, name, p, grant, before, kind):
    """Общие требования 0.31 после завершения восстановления."""
    n = launched(p, "t")
    c.add(name + ": новое поколение", p.led.get("gen") != before["gen"] and p.atm.get("gen") == p.led.get("gen"))
    c.add(name + ": atm_db_id", (p.atm.get("atm") == before["atm"]) == (kind == "ledger"))
    c.add(name + ": старое право отклонено", refused(p.atm.execute, grant))
    for task in p.led.counters():
        c.add(f"{name}: задача {task} не продолжается", refused(p.led.grant_review, task) and refused(p.led.owner_continue, task))
    exhaust(p, "t", 2)
    c.add(name + ": лишних запусков нет", launched(p, "t") == n, launched(p, "t"))
    c.add(name + ": счётчики не уменьшены", p.led.counters().get("t", [0, 0, 0])[1:3] == [3, 2], p.led.counters().get("t"))
    c.add(name + ": новая задача возможна", not refused(p.led.task, "fresh") and p.sync() == "OK")


def denied_why(fn, *a):
    """Причина именно отказа модели. Ошибка SQLite или иная ошибка отказом не считается."""
    try:
        fn(*a)
    except tm.Denied as e:
        return str(e)
    return None


def first_setup_cases(c, root):
    """0.31, раздел 14.5: у каждого отказа ровно один признак. Без этого признака та же папка настраивается."""
    def with_copy(d):
        p, _, _ = prepared(root, os.path.basename(d))
        p.close()
        for path in (p.lp, p.ap, p.cp):
            for ext in ("", "-wal", "-shm"):
                if os.path.exists(path + ext):
                    os.unlink(path + ext)

    def with_hello(sql, *a):
        def make(d):
            os.makedirs(d)
            atm = tm.atm_create(os.path.join(d, "atm.db"))
            atm.db.execute(sql, a)
            atm.close()
        return make

    def without_copy(d):
        shutil.rmtree(os.path.join(d, "copies"))

    def sql_undo(sql):
        def undo(d):
            atm = tm.Atm(os.path.join(d, "atm.db"))
            atm.db.execute(sql)
            atm.close()
        return undo

    def state(d):
        """Всё, что отказ не должен менять: состав папки и содержимое рабочей базы."""
        names = sorted(n for n in os.listdir(d) if not n.endswith(("-wal", "-shm")))
        if not os.path.exists(os.path.join(d, "atm.db")):
            return names, None
        atm = tm.Atm(os.path.join(d, "atm.db"))
        try:
            return names, [atm.q(f"SELECT * FROM {t} ORDER BY 1") for t in ("meta", "ops", "events", "tasks")]
        finally:
            atm.close()

    drop = "DELETE FROM tasks"
    for name, make, undo, why in (
            ("известна резервная копия, основных файлов нет", with_copy, without_copy, "известна резервная копия"),
            ("hello: поколение не null", with_hello("UPDATE meta SET v=? WHERE k='gen'", json.dumps(tm.new())),
             sql_undo("UPDATE meta SET v='null' WHERE k='gen'"), "поколение не null"),
            ("hello: last_acked_event_no не 0", with_hello("UPDATE meta SET v='1' WHERE k='acked'"),
             sql_undo("UPDATE meta SET v='0' WHERE k='acked'"), "last_acked_event_no не 0"),
            ("hello: счётчик ревью не 0", with_hello("INSERT INTO tasks VALUES('t','ACTIVE',1,0)"), sql_undo(drop), "счётчики не пусты"),
            ("hello: счётчик исправлений не 0", with_hello("INSERT INTO tasks VALUES('t','ACTIVE',0,1)"), sql_undo(drop),
             "счётчики не пусты")):
        d = os.path.join(root, "first-" + tm.h(name)[:8])
        make(d)
        before = state(d)
        p = tm.Pair(d)
        got = denied_why(p.first_setup)
        p.close()
        c.add("первая настройка, " + name + ": отказ", got == "первая настройка: " + why, got or "отказа нет")
        c.add("первая настройка, " + name + ": ничего не создано и не изменено", state(d) == before)
        # Контроль: отказ вызвал именно этот признак
        undo(d)
        p = tm.Pair(d)
        got = denied_why(p.first_setup)
        c.add("контроль без признака, " + name, True if got is None and p.hello() == "OK" else None, got)
        p.close()


def check_31(c, root):
    first_setup_cases(c, root)
    for kind in ("atm", "ledger", "pair", "empty"):
        p, pair, grant = prepared(root, "r-" + kind)
        before = {"gen": p.led.get("gen"), "atm": p.atm.get("atm")}
        p.restore(kind, None if kind == "empty" else pair)
        c.add(kind + ": до решения владельца закрыто", p.hello() == "RESTORING" and refused(p.led.task, "x")
              and refused(p.atm.execute, grant) and p.sync() == "RESTORING")
        if kind == "empty":
            c.add("пустая ATM DB: поколение null", p.atm.get("gen") is None and p.atm.last_event() == 0)
        p.finish_restore()
        after_restore(c, kind, p, grant, before, kind)
        p.close()

    p, pair, grant = prepared(root, "mixed")
    p2, pair2, _ = prepared(root, "mixed-other")
    d = os.path.join(root, "mixed-pair")
    shutil.copytree(pair, d)
    shutil.copyfile(os.path.join(pair2, "atm.db"), os.path.join(d, "atm.db"))
    c.add("разные пары отклонены", refused(p.restore, "pair", d) and p.led.get("restoring") is None)
    p2.close()

    # Первая настройка и незавершённая отметка
    c.add("повторная первая настройка отклонена", refused(tm.Pair(p.dir).first_setup))

    # ledger.advance
    p.sync()
    p.led.task("adv")
    seq, value = p.led.head()
    prev = p.atm.get("mark")
    good = {"op": tm.new(), "atm": p.atm.get("atm"), "gen": p.led.get("gen"), "prev_seq": prev[0], "prev_hash": prev[1],
            "seq": seq, "hash": value}
    for field in good:
        c.add("ledger.advance без поля " + field, refused(p.atm.advance, {k: v for k, v in good.items() if k != field}))
    for field, wrong in (("prev_seq", prev[0] - 1), ("prev_hash", "0"), ("gen", tm.new()), ("atm", tm.new()), ("seq", prev[0])):
        c.add("ledger.advance, неверно " + field, refused(p.atm.advance, dict(good, op=tm.new(), **{field: wrong}))
              and p.atm.get("mark") == prev)
    p.hello()
    c.add("hello не меняет отметку", p.atm.get("mark") == prev)
    p.atm.advance(good)  # ответ потерян
    c.add("потерянный ответ: итог сохранён", p.atm.op_get(good["op"])[0] == "SUCCEEDED" and p.atm.get("mark") == [seq, value])
    p.atm.advance(good)
    c.add("повтор того же op_id ничего не меняет", p.atm.get("mark") == [seq, value])
    c.add("новая команда с прежними значениями отклонена", refused(p.atm.advance, dict(good, op=tm.new())))
    m = {"op": tm.new(), "atm": p.atm.get("atm"), "prev_gen": p.atm.get("gen"), "gen": tm.new(), "last_event": p.atm.last_event(),
         "prev_mark": p.atm.get("mark"), "seq": seq, "hash": value}
    for field in m:
        c.add("trust.commit без поля " + field, refused(p.atm.trust_commit, {k: v for k, v in m.items() if k != field}))
    for field, wrong in (("atm", tm.new()), ("prev_gen", tm.new()), ("last_event", 0), ("prev_mark", [0, ""])):
        c.add("trust.commit, неверно " + field, refused(p.atm.trust_commit, dict(m, op=tm.new(), **{field: wrong})))
    p.close()

    # Нарушение целостности: действия закрыты, возврат совпадающих значений блокировку не снимает
    last = "(SELECT max(seq) FROM ledger)"
    for name, sql, undo in (
            ("тот же номер, другой хеш", f"UPDATE ledger SET hash='0' WHERE seq={last}", True),
            ("изменена старая запись", "UPDATE ledger SET body='[\"x\"]' WHERE seq=2", True),
            ("журнал короче отметки", f"DELETE FROM ledger WHERE seq={last}", False)):
        p, pair, grant = prepared(root, "i-" + tm.h(name)[:6])
        rows = p.led.q("SELECT seq, body, hash FROM ledger")
        p.led.db.execute(sql)
        n = launched(p, "open")
        c.add(name + ": обнаружено", p.hello() == "INTEGRITY")
        c.add(name + ": действия закрыты", refused(p.led.task, "x") and refused(p.deliver, grant) and launched(p, "open") == n)
        if undo:
            p.led.db.executemany("INSERT OR REPLACE INTO ledger VALUES(?,?,?)", rows)
            c.add(name + ": после возврата значений блокировка сохраняется",
                  p.led.chain_ok() and p.hello() == "INTEGRITY" and refused(p.led.task, "x"))
        before = {"gen": p.led.get("gen"), "atm": p.atm.get("atm")}
        p.restore("ledger", pair)
        p.finish_restore()
        after_restore(c, name, p, grant, before, "ledger")
        p.close()

    # Недостоверные счётчики: ATM показывает больше, чем журнал, без процедуры восстановления
    p, pair, grant = prepared(root, "uncertain")
    p.led.close()
    for ext in ("-wal", "-shm"):
        if os.path.exists(p.lp + ext):
            os.unlink(p.lp + ext)
    shutil.copyfile(os.path.join(pair, "ledger.db"), p.lp)
    p.led = tm.Ledger(p.lp)
    c.add("журнал подменён старой копией: закрыто", p.hello() not in ("OK", "LAG") and refused(p.deliver, grant))
    p.close()

    for kind in ("atm", "ledger", "pair", "empty"):
        p, pair, grant = prepared(root, "template-31-" + kind)
        old_gen, rel = p.led.get("gen"), os.path.relpath(pair, p.dir)
        n = launched(p, "t")
        p.close()

        def verify(d, _, g=grant, og=old_gen, n=n):
            try:
                q = tm.Pair(d).open()
            except tm.Denied:
                return True, "база не открыта: работа закрыта до повторного восстановления"
            try:
                if q.led.get("gen") == og and not q.led.get("restoring"):
                    return True, "прервано до начала восстановления"
                if q.led.get("restoring"):
                    closed = refused(q.led.task, "x") and refused(q.led.grant_review, "t")
                    try:
                        q.finish_restore()
                    except tm.Denied as e:
                        return closed, f"закрыто: {e}"
                    if not closed:
                        return False, "работа открыта до решения владельца"
                exhaust(q, "t", 2)
                return refused(q.atm.execute, g) and launched(q, "t") == n, launched(q, "t")
            finally:
                q.close()

        crash_everywhere(c, "0.31 " + kind, root, p.dir, "restore-" + kind,
                         lambda d, r=rel, k=kind: "" if k == "empty" else os.path.join(d, r), verify)


if __name__ == "__main__":
    if len(sys.argv) == 5 and sys.argv[1] == "child":
        child(*sys.argv[2:])
    else:
        raise SystemExit("Запускается только из s0win.py")
