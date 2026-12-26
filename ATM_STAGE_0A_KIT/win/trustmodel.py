"""Временная модель двух баз для 0.29-0.31. Не рабочий код ATM: проверяет правила разделов 8.5-8.7 и 14.4-14.7.

Ledger - журнал доверия Windows, Atm - рабочая база ATM. Обе базы SQLite, каждая запись - одна транзакция.
point() вызывается до и после каждой записи. В дочернем процессе он прерывает работу через os._exit.
"""
import hashlib
import json
import os
import sqlite3
import uuid

CRASH_AT = int(os.environ.get("S0_CRASH_AT", "0"))
_n = 0


def point():
    global _n
    _n += 1
    if _n == CRASH_AT:
        os._exit(86)


def h(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def new():
    return str(uuid.uuid4())


class Denied(Exception):
    pass


def need(ok, why):
    if not ok:
        raise Denied(why)


class Base:
    SCHEMA = ""

    def __init__(self, path, fresh=False):
        need(fresh or os.path.exists(path), "базы нет")
        self.path = path
        self.db = sqlite3.connect(path, isolation_level=None)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA synchronous=FULL")
        self.db.execute("PRAGMA foreign_keys=ON")
        if fresh:
            self.db.executescript("BEGIN;CREATE TABLE meta(k TEXT PRIMARY KEY, v TEXT);" + self.SCHEMA + "COMMIT;")

    def tx(self):
        return Tx(self.db)

    def q(self, sql, *a):
        return self.db.execute(sql, a).fetchall()

    def get(self, k):
        r = self.q("SELECT v FROM meta WHERE k=?", k)
        return json.loads(r[0][0]) if r else None

    def put(self, k, v):
        self.db.execute("INSERT OR REPLACE INTO meta VALUES(?,?)", (k, json.dumps(v)))

    def close(self):
        self.db.close()

    def checkpoint(self):
        return self.q("PRAGMA wal_checkpoint(TRUNCATE)")[0][0] == 0


class Tx:
    """Одна транзакция с точками прерывания до начала, до COMMIT и после него."""

    def __init__(self, db):
        self.db = db

    def __enter__(self):
        point()
        self.db.execute("BEGIN IMMEDIATE")

    def __exit__(self, kind, *_):
        if kind:
            self.db.execute("ROLLBACK")
            return
        point()
        self.db.execute("COMMIT")
        point()


class Ledger(Base):
    SCHEMA = """
CREATE TABLE ledger(seq INTEGER PRIMARY KEY, body TEXT NOT NULL, hash TEXT NOT NULL);
CREATE TABLE tasks(task TEXT PRIMARY KEY, state TEXT NOT NULL, attempt INTEGER NOT NULL DEFAULT 0,
  valid INTEGER NOT NULL DEFAULT 0 CHECK(valid<=3), fix INTEGER NOT NULL DEFAULT 0 CHECK(fix<=2));
CREATE TRIGGER monotonic BEFORE UPDATE ON tasks
  WHEN NEW.attempt<OLD.attempt OR NEW.valid<OLD.valid OR NEW.fix<OLD.fix
  BEGIN SELECT RAISE(ABORT,'счётчик не уменьшается'); END;
CREATE TRIGGER keep_task BEFORE DELETE ON tasks BEGIN SELECT RAISE(ABORT,'записи не удаляются'); END;
CREATE TABLE grants(id TEXT PRIMARY KEY, kind TEXT NOT NULL, task TEXT NOT NULL REFERENCES tasks, n INTEGER NOT NULL,
  run TEXT UNIQUE, gen TEXT NOT NULL, state TEXT NOT NULL, source TEXT, UNIQUE(kind,task,n), UNIQUE(kind,source));
CREATE TRIGGER final_grant BEFORE UPDATE ON grants WHEN OLD.state<>'GRANTED'
  BEGIN SELECT RAISE(ABORT,'исход попытки не меняется'); END;
CREATE TRIGGER keep_grant BEFORE DELETE ON grants BEGIN SELECT RAISE(ABORT,'записи не удаляются'); END;
CREATE TABLE counted(task TEXT NOT NULL, run TEXT UNIQUE, input_fp TEXT UNIQUE, result TEXT, record TEXT UNIQUE,
  n INTEGER CHECK(n<=3), UNIQUE(task,n));
CREATE TRIGGER keep_counted BEFORE DELETE ON counted BEGIN SELECT RAISE(ABORT,'записи не удаляются'); END;
CREATE TABLE inbox(atm TEXT, no INTEGER, hash TEXT, PRIMARY KEY(atm,no));
CREATE TABLE outbox(op TEXT PRIMARY KEY, body TEXT, state TEXT);
"""

    def note(self, body):
        """Запись цепочки. Вызывается только внутри транзакции."""
        seq, prev = self.head()
        text = json.dumps(body, sort_keys=True, ensure_ascii=False)
        self.db.execute("INSERT INTO ledger VALUES(?,?,?)", (seq + 1, text, h([seq + 1, prev, text])))

    def head(self):
        r = self.q("SELECT seq, hash FROM ledger ORDER BY seq DESC LIMIT 1")
        return r[0] if r else (0, "")

    def hash_at(self, seq):
        r = self.q("SELECT hash FROM ledger WHERE seq=?", seq)
        return r[0][0] if r else None

    def chain_ok(self):
        prev = ""
        for i, (seq, body, value) in enumerate(self.q("SELECT seq, body, hash FROM ledger ORDER BY seq"), 1):
            if seq != i or value != h([seq, prev, body]):
                return False
            prev = value
        return True

    def open_for_work(self):
        need(self.get("state") == "RUNNING", "состояние не RUNNING")
        need(not self.get("restoring"), "восстановление не завершено")
        need(not self.get("incident"), "нарушение целостности")

    # --- задачи и разрешения, раздел 8.6 ---
    def task(self, name):
        with self.tx():
            self.open_for_work()
            self.db.execute("INSERT INTO tasks(task,state) VALUES(?,'ACTIVE')", (name,))
            self.note(["task", name])

    def active(self, task):
        r = self.q("SELECT state FROM tasks WHERE task=?", task)
        need(r and r[0][0] == "ACTIVE", "задача не продолжается")

    def used(self, task):
        return self.q("SELECT (SELECT valid FROM tasks WHERE task=?1) + (SELECT count(*) FROM grants WHERE task=?1 AND "
                      "kind='review' AND state IN ('GRANTED','UNRESOLVED'))", task)[0][0]

    def grant_review(self, task):
        with self.tx():
            self.open_for_work()
            self.active(task)
            need(self.used(task) < 3, "нет свободного слота ревью")
            n = self.q("SELECT attempt FROM tasks WHERE task=?", task)[0][0] + 1
            g = {"id": new(), "kind": "review", "task": task, "n": n, "run": new(), "gen": self.get("gen"), "op": new()}
            self.db.execute("UPDATE tasks SET attempt=? WHERE task=?", (n, task))
            self.issue(g, None)
        return g

    def grant_fix(self, task, record):
        with self.tx():
            self.open_for_work()
            self.active(task)
            need(self.q("SELECT 1 FROM counted WHERE task=? AND record=?", task, record), "нет такого заключения")
            n = self.q("SELECT fix FROM tasks WHERE task=?", task)[0][0] + 1
            need(n <= 2, "циклы исправлений исчерпаны")
            need(self.used(task) < 3, "нет свободного слота ревью")
            g = {"id": new(), "kind": "fix", "task": task, "n": n, "run": new(), "gen": self.get("gen"), "op": new()}
            self.db.execute("UPDATE tasks SET fix=? WHERE task=?", (n, task))
            self.issue(g, record)
        return g

    def issue(self, g, source):
        self.db.execute("INSERT INTO grants VALUES(?,?,?,?,?,?,'GRANTED',?)",
                        (g["id"], g["kind"], g["task"], g["n"], g["run"], g["gen"], source))
        self.db.execute("INSERT INTO outbox VALUES(?,?,'PENDING')", (g["op"], json.dumps(g)))
        self.note(["grant", g["id"], g["task"], g["n"]])

    def accept_review(self, g, answer):
        """Windows сама считает хеши. Возвращает True, если заключение засчитано сейчас."""
        need(self.get("gen") == g["gen"], "прежнее поколение")
        result = h(answer["text"])
        record = h([g["run"], answer["input_fp"], result])
        with self.tx():
            self.open_for_work()
            old = self.q("SELECT result, record FROM counted WHERE run=? OR input_fp=?", g["run"], answer["input_fp"])
            if old and old[0] == (result, record):
                return False
            row = self.q("SELECT state, task FROM grants WHERE id=? AND run=?", g["id"], g["run"])
            if old or not row or row[0][0] != "GRANTED":
                self.db.execute("UPDATE tasks SET state='DIVERGED' WHERE task=?", (g["task"],))
                self.note(["diverged", g["task"]])
                return None
            self.active(g["task"])
            n = self.q("SELECT valid FROM tasks WHERE task=?", g["task"])[0][0] + 1
            self.db.execute("INSERT INTO counted VALUES(?,?,?,?,?,?)", (g["task"], g["run"], answer["input_fp"], result, record, n))
            self.db.execute("UPDATE tasks SET valid=? WHERE task=?", (n, g["task"]))
            self.db.execute("UPDATE grants SET state='VALID' WHERE id=?", (g["id"],))
            self.note(["valid", g["id"], record])
        return True

    def settle(self, g, proof):
        """PROVEN_INVALID только при собственном доказательстве Windows, иначе UNRESOLVED и остановка задачи."""
        state = "PROVEN_INVALID" if proof in ("not_started", "criteria_failed") else "UNRESOLVED"
        with self.tx():
            self.db.execute("UPDATE grants SET state=? WHERE id=?", (state, g["id"]))
            if state == "UNRESOLVED":
                self.db.execute("UPDATE tasks SET state='STOPPED' WHERE task=?", (g["task"],))
            self.note(["settle", g["id"], state])
        return state

    def owner_continue(self, task):
        """Решение владельца продолжить остановленную задачу. Слот UNRESOLVED при этом остаётся занятым."""
        with self.tx():
            self.open_for_work()
            need(self.q("SELECT state FROM tasks WHERE task=?", task)[0][0] == "STOPPED", "задача не остановлена")
            self.db.execute("UPDATE tasks SET state='ACTIVE' WHERE task=?", (task,))
            self.note(["continue", task])

    def counters(self):
        return {t: [a, v, f, s] for t, a, v, f, s in self.q("SELECT task,attempt,valid,fix,state FROM tasks ORDER BY task")}


class Atm(Base):
    SCHEMA = """
CREATE TABLE ops(op TEXT PRIMARY KEY, hash TEXT, state TEXT, result TEXT);
CREATE TABLE events(no INTEGER PRIMARY KEY, body TEXT);
CREATE TABLE tasks(task TEXT PRIMARY KEY, state TEXT, valid INTEGER DEFAULT 0, fix INTEGER DEFAULT 0);
"""

    def event(self, body):
        self.db.execute("INSERT INTO events SELECT coalesce(max(no),0)+1, ? FROM events", (json.dumps(body, sort_keys=True),))

    def event_hash(self, no):
        r = self.q("SELECT body FROM events WHERE no=?", no)
        return h([self.get("atm"), no, r[0][0]]) if r else None

    def last_event(self):
        return self.q("SELECT coalesce(max(no),0) FROM events")[0][0]

    def work_allowed(self, gen):
        need(self.get("state") == "RUNNING", "состояние не RUNNING")
        need(not self.get("integrity"), "нарушение целостности")
        need(gen is not None and self.get("gen") == gen, "поколение доверия не совпадает")

    def execute(self, g):
        """Имитация Codex или Claude по разрешению. Повторная доставка возвращает сохранённый итог."""
        digest = h(g)
        old = self.q("SELECT hash, state, result FROM ops WHERE op=?", g["op"])
        if old:
            need(old[0][0] == digest, "другое содержимое op_id")
            return old[0][1], json.loads(old[0][2]) if old[0][2] else None
        with self.tx():
            self.work_allowed(g["gen"])
            self.db.execute("INSERT OR IGNORE INTO tasks(task,state) VALUES(?,'ACTIVE')", (g["task"],))
            need(self.q("SELECT state FROM tasks WHERE task=?", g["task"])[0][0] == "ACTIVE", "задача закрыта")
            self.db.execute("INSERT INTO ops VALUES(?,?,'ACCEPTED',NULL)", (g["op"], digest))
        with self.tx():
            self.db.execute("UPDATE ops SET state='STARTED' WHERE op=?", (g["op"],))
        self.launches(g)
        answer = {"text": f"ответ {g['run']}", "input_fp": h(["input", g["run"]])}
        with self.tx():
            self.db.execute("UPDATE ops SET state='SUCCEEDED', result=? WHERE op=?", (json.dumps(answer), g["op"]))
            col = "valid" if g["kind"] == "review" else "fix"
            self.db.execute(f"UPDATE tasks SET {col}={col}+1 WHERE task=?", (g["task"],))
            self.event([g["kind"], g["id"]])
        return "SUCCEEDED", answer

    def launches(self, g):
        """Внешний счётчик фактических запусков: он не восстанавливается вместе с базами."""
        point()
        with open(os.path.join(os.path.dirname(self.path), "launches.log"), "a", encoding="ascii") as f:
            f.write(f"{g['task']} {g['kind']} {g['id']}\n")
            f.flush()
            os.fsync(f.fileno())
        point()

    def recover(self):
        """После перезапуска STARTED без процесса становится OUTCOME_UNKNOWN и сам не повторяется."""
        with self.tx():
            self.db.execute("UPDATE ops SET state='OUTCOME_UNKNOWN' WHERE state='STARTED'")

    def op_get(self, op):
        r = self.q("SELECT state, result FROM ops WHERE op=?", op)
        return (r[0][0], json.loads(r[0][1]) if r[0][1] else None) if r else ("UNKNOWN_OP", None)

    def counters(self):
        return {t: [v, f, s] for t, v, f, s in self.q("SELECT task,valid,fix,state FROM tasks ORDER BY task")}

    def hello_ok(self):
        """Значения ответа hello.ok, по которым раздел 14.5 допускает первую настройку."""
        return {"gen": self.get("gen"), "acked": self.get("acked"), "counters": self.counters()}

    # --- раздел 8.7: отметку меняют только две команды ---
    def advance(self, m):
        """ledger.advance. Отсутствие любого поля - отказ."""
        fields = {"op", "atm", "gen", "prev_seq", "prev_hash", "seq", "hash"}
        need(set(m) == fields, "набор полей")
        old = self.q("SELECT hash, state FROM ops WHERE op=?", m["op"])
        if old:
            need(old[0][0] == h(m), "другое содержимое op_id")
            return old[0][1]
        with self.tx():
            need(not self.get("integrity") and not self.get("restoring"), "отметка заблокирована")
            need(m["atm"] == self.get("atm") and m["gen"] == self.get("gen"), "база или поколение")
            need([m["prev_seq"], m["prev_hash"]] == self.get("mark"), "прежние значения")
            need(m["seq"] > m["prev_seq"], "номер не больше")
            self.put("mark", [m["seq"], m["hash"]])
            self.db.execute("INSERT INTO ops VALUES(?,?,'SUCCEEDED',NULL)", (m["op"], h(m)))
        return "SUCCEEDED"

    def trust_commit(self, m):
        fields = {"op", "atm", "prev_gen", "gen", "last_event", "prev_mark", "seq", "hash"}
        need(set(m) == fields, "набор полей")
        old = self.q("SELECT hash, state FROM ops WHERE op=?", m["op"])
        if old:
            need(old[0][0] == h(m), "другое содержимое op_id")
            return old[0][1]
        with self.tx():
            need(m["atm"] == self.get("atm") and m["prev_gen"] == self.get("gen"), "база или поколение")
            need(m["last_event"] == self.last_event() and m["prev_mark"] == self.get("mark"), "событие или отметка")
            self.put("gen", m["gen"])
            self.put("mark", [m["seq"], m["hash"]])
            self.put("integrity", None)
            self.put("restoring", False)
            self.put("state", "RUNNING")
            self.db.execute("UPDATE tasks SET state='CLOSED_BY_RESTORE' WHERE state<>'DONE'")
            self.db.execute("UPDATE ops SET state='OUTCOME_UNKNOWN' WHERE state IN ('ACCEPTED','STARTED')")
            self.db.execute("INSERT INTO ops VALUES(?,?,'SUCCEEDED',NULL)", (m["op"], h(m)))
            self.event(["trust.commit", m["gen"]])
        return "SUCCEEDED"


def ledger_create(path, gen, restoring=None):
    led = Ledger(path, fresh=True)
    with led.tx():
        led.put("gen", gen)
        led.put("state", "RUNNING")
        led.put("restoring", restoring)
        led.put("incident", None)
        led.note(["created", gen])
    return led


def atm_create(path):
    atm = Atm(path, fresh=True)
    with atm.tx():
        for k, v in (("atm", new()), ("gen", None), ("mark", None), ("integrity", None), ("state", "READ_ONLY"), ("acked", 0)):
            atm.put(k, v)
    return atm


class Pair:
    """Обе базы, отдельный файл контрольных значений и порядок сверки."""

    def __init__(self, folder):
        self.dir = folder
        self.lp, self.ap, self.cp = (os.path.join(folder, n) for n in ("ledger.db", "atm.db", "control.json"))
        self.led = self.atm = None

    def open(self):
        self.led, self.atm = Ledger(self.lp), Atm(self.ap)
        return self

    def close(self):
        for b in (self.led, self.atm):
            if b:
                b.close()

    def control(self, value=None):
        if value is None:
            with open(self.cp, encoding="utf-8") as f:
                return json.load(f)
        point()
        with open(self.cp + ".new", "w", encoding="utf-8") as f:
            json.dump(value, f)
            f.flush()
            os.fsync(f.fileno())
        point()
        os.replace(self.cp + ".new", self.cp)
        point()
        return value

    def first_setup(self):
        """Шаг 5 раздела 14.5: нет журнала, файла контрольных значений и известных копий, а hello ATM DB пуст.

        Все условия проверяются до первой записи: при отказе ничего не создаётся и не меняется."""
        need(not any(os.path.exists(p) for p in (self.lp, self.cp)), "первая настройка: есть журнал или файл значений")
        need(not self.known_copies(), "первая настройка: известна резервная копия")
        if os.path.exists(self.ap):  # рабочую базу могла заранее создать сама служба ATM
            self.atm = Atm(self.ap)
            seen = self.atm.hello_ok()
            need(seen["gen"] is None, "первая настройка: поколение не null")
            need(seen["acked"] == 0, "первая настройка: last_acked_event_no не 0")
            need(seen["counters"] == {}, "первая настройка: счётчики не пусты")
        else:
            self.atm = atm_create(self.ap)
        self.led = ledger_create(self.lp, new(), restoring="first")
        self.finish_restore()
        return self

    def known_copies(self):
        """Известные копии модели: папка copies, в том числе незавершённые копии, и базы, сохранённые при восстановлении."""
        copies = os.path.join(self.dir, "copies")
        return ([n for n in os.listdir(copies)] if os.path.isdir(copies) else []) + [
            n for n in os.listdir(self.dir) if n.startswith("before-")]

    def finish_restore(self):
        """Шаг 8 раздела 14.5: решение владельца, trust.commit, затем отдельный файл и снятие отметки."""
        need(self.led.get("restoring"), "нет отметки восстановления")
        need(self.atm.get("atm"), "рабочая база не создана полностью")
        with self.led.tx():
            m = self.led.get("commit_msg")
            if not m or m["atm"] != self.atm.get("atm"):
                self.led.note(["owner.resume", self.led.get("gen")])
                seq, value = self.led.head()
                m = {"op": new(), "atm": self.atm.get("atm"), "prev_gen": self.atm.get("gen"), "gen": self.led.get("gen"),
                     "last_event": self.atm.last_event(), "prev_mark": self.atm.get("mark"), "seq": seq, "hash": value}
                self.led.put("commit_msg", m)
        self.atm.trust_commit(m)
        last = m["last_event"] + 1  # событие самой trust.commit
        with self.led.tx():
            self.led.db.execute("INSERT OR IGNORE INTO inbox VALUES(?,?,?)", (m["atm"], last, self.atm.event_hash(last)))
            for t, (valid, fix, _) in self.atm.counters().items():
                self.led.db.execute("UPDATE tasks SET valid=max(valid,?), fix=max(fix,?) WHERE task=? AND state='CLOSED_BY_RESTORE'",
                                    (min(valid, 3), min(fix, 2), t))
            self.led.put("atm", m["atm"])
            self.led.put("base", last)
            self.led.put("mark", [m["seq"], m["hash"]])
        with self.atm.tx():
            self.atm.put("acked", last)
        self.control({"gen": m["gen"], "seq": m["seq"], "hash": m["hash"]})
        with self.led.tx():
            self.led.put("commit_msg", None)
            self.led.put("restoring", None)
            self.led.put("state", "RUNNING")
            self.led.put("incident", None)

    def hello(self):
        """Сверка без изменений отметок. OK, LAG или причина блокировки."""
        led, atm = self.led, self.atm
        if led.get("restoring"):
            return "RESTORING"
        if led.get("incident") or atm.get("integrity"):
            return "INTEGRITY"
        if atm.get("atm") != led.get("atm"):
            return "ATM_ID"
        if atm.get("gen") != led.get("gen") or self.control()["gen"] != led.get("gen"):
            return "GENERATION"
        if not led.chain_ok():
            return self.integrity("цепочка")
        seq, value = led.head()
        for name, (a, ah) in (("ATM", atm.get("mark")), ("файл", [self.control()[k] for k in ("seq", "hash")])):
            if a > seq or led.hash_at(a) != ah:
                return self.integrity(name)
        r = led.q("SELECT no, hash FROM inbox WHERE atm=? ORDER BY no DESC LIMIT 1", atm.get("atm"))
        if r and atm.event_hash(r[0][0]) != r[0][1]:
            return "ROLLBACK"
        if atm.get("acked") > (r[0][0] if r else 0):
            return "LEDGER_OLD"
        for t, (valid, fix, state) in atm.counters().items():
            row = led.q("SELECT valid, fix, state FROM tasks WHERE task=?", t)
            if state == "ACTIVE" and (not row or (fix > row[0][1] or valid > row[0][0] + self.pending(t))):
                return "COUNTERS"
        return "OK" if atm.get("mark") == [seq, value] else "LAG"

    def pending(self, task):
        """Итог ревью мог уже появиться в ATM, но ещё не засчитан: разрешение выдано и видно в журнале."""
        return self.led.q("SELECT count(*) FROM grants WHERE task=? AND kind='review' AND state<>'VALID'", task)[0][0]

    def integrity(self, why):
        with self.led.tx():
            self.led.put("incident", {"id": new(), "why": why})
        with self.atm.tx():
            self.atm.put("integrity", why)
        return "INTEGRITY"

    def sync(self):
        """Принять события, подтвердить и сдвинуть отметку. Возвращает итог сверки."""
        state = self.hello()
        if state not in ("OK", "LAG"):
            return state
        atm_id = self.atm.get("atm")
        for no in range(self.atm.get("acked") + 1, self.atm.last_event() + 1):
            with self.led.tx():
                self.led.db.execute("INSERT OR IGNORE INTO inbox VALUES(?,?,?)", (atm_id, no, self.atm.event_hash(no)))
            with self.atm.tx():
                self.atm.put("acked", no)
        seq, value = self.led.head()
        prev = self.atm.get("mark")
        if seq > prev[0]:
            self.atm.advance({"op": new(), "atm": atm_id, "gen": self.led.get("gen"), "prev_seq": prev[0],
                              "prev_hash": prev[1], "seq": seq, "hash": value})
            self.control({"gen": self.led.get("gen"), "seq": seq, "hash": value})
        return "OK"

    # --- действия задачи с полной сверкой ---
    def deliver(self, g):
        """Доставить разрешение и принять итог. Потерянный итог сначала запрашивается через op_get."""
        need(self.hello() in ("OK", "LAG"), "сверка не пройдена")
        state, answer = self.atm.op_get(g["op"])
        if state == "UNKNOWN_OP":
            state, answer = self.atm.execute(g)
        with self.led.tx():
            self.led.db.execute("UPDATE outbox SET state='DELIVERED' WHERE op=?", (g["op"],))
        if g["kind"] == "fix":
            return state
        if state == "SUCCEEDED":
            return self.led.accept_review(g, answer)
        return self.led.settle(g, None)

    def resume(self):
        """После сбоя: разобрать операции без повтора внешнего действия, затем сверить."""
        self.atm.recover()
        if self.led.get("restoring"):
            self.finish_restore()
        state = self.hello()
        if state not in ("OK", "LAG"):
            return state
        for (text,) in self.led.q("SELECT body FROM outbox WHERE state='PENDING'"):
            g = json.loads(text)
            row = self.led.q("SELECT state FROM grants WHERE id=?", g["id"])
            if g["gen"] == self.led.get("gen") and row[0][0] == "GRANTED":
                try:
                    self.deliver(g)
                except Denied:
                    self.led.settle(g, None)
        for gid, task in self.led.q("SELECT id, task FROM grants WHERE state='GRANTED' AND kind='review'"):
            body = self.led.q("SELECT body FROM outbox WHERE body LIKE ?", f'%"{gid}"%')
            g = json.loads(body[0][0])
            st, answer = self.atm.op_get(g["op"])
            if st == "SUCCEEDED":
                self.led.accept_review(g, answer)
            else:
                self.led.settle(g, None)
        return self.sync()

    # --- 14.4: согласованная копия ---
    def backup(self, folder, hook=lambda step: None):
        led, atm, bid = self.led, self.atm, new()

        def step(n):
            hook(n)
            point()

        for b in (led, atm):
            with b.tx():
                b.put("state", "QUIESCING")
        step(1)
        step(2)  # разрешения закрыты: open_for_work требует RUNNING
        need(not atm.q("SELECT 1 FROM ops WHERE state IN ('ACCEPTED','STARTED','OUTCOME_UNKNOWN')")
             or self.resolved(), "есть незавершённые операции")
        step(3)
        need(not led.q("SELECT 1 FROM outbox WHERE state='PENDING'") and atm.get("acked") == atm.last_event(), "очереди не пусты")
        step(4)
        need(led.checkpoint() and atm.checkpoint(), "checkpoint заблокирован")
        step(5)
        seq, value = led.head()
        ops = h(atm.q("SELECT op, state FROM ops ORDER BY op"))
        mark = {"backup_id": bid, "gen": led.get("gen"), "atm": atm.get("atm"), "seq": seq, "hash": value,
                "event_no": atm.last_event(), "op_id": ops, "counters": h(led.counters())}
        for b in (led, atm):
            with b.tx():
                b.put("watermark", mark)
        need(led.get("watermark") == atm.get("watermark") == mark, "watermark")
        need(led.checkpoint() and atm.checkpoint(), "checkpoint заблокирован")
        step(6)
        part = os.path.join(folder, bid + ".part")
        os.makedirs(part)
        listing = {}
        for name, b in (("ledger.db", led), ("atm.db", atm)):
            out = sqlite3.connect(os.path.join(part, name))
            b.db.backup(out)
            out.close()
            listing[name] = file_hash(os.path.join(part, name))
            point()
        with open(os.path.join(part, "MANIFEST.json"), "w", encoding="utf-8") as f:
            json.dump(listing, f)
        step(7)
        compare(part)
        step(8)
        integrity(part)
        final = os.path.join(folder, bid)
        os.rename(part, final)  # только проверенная пара получает имя без .part
        step(9)
        for b in (led, atm):
            with b.tx():
                b.put("state", "RUNNING")
        step(10)
        return final

    def resolved(self):
        """OUTCOME_UNKNOWN не мешает копии, только если ревью уже UNRESOLVED (раздел 14.4)."""
        for (op,) in self.atm.q("SELECT op FROM ops WHERE state IN ('ACCEPTED','STARTED','OUTCOME_UNKNOWN')"):
            r = self.led.q("SELECT g.state FROM grants g JOIN outbox o ON o.op=? AND o.body LIKE '%'||g.id||'%'", op)
            if not r or r[0][0] != "UNRESOLVED":
                return False
        return True

    def owner_resume_after_copy(self):
        """Решение владельца возобновить работу после прерванной копии."""
        for b in (self.led, self.atm):
            if b.get("state") == "QUIESCING":
                with b.tx():
                    b.put("state", "RUNNING")

    # --- 14.5: восстановление ---
    def restore(self, kind, pair=None):
        """kind: atm, ledger, pair, empty. Прежние базы сохраняются. Завершает finish_restore после сверки."""
        need(kind in ("atm", "ledger", "pair", "empty"), "вид восстановления")
        if kind != "empty":
            need(not pair.endswith(".part"), "копия не завершена")
            compare(pair)
            integrity(pair)
        known = dict(self.known_counters())
        self.close()
        old = os.path.join(self.dir, "before-" + new())
        os.makedirs(old)
        for p in (self.lp, self.ap):
            for ext in ("", "-wal", "-shm"):
                if os.path.exists(p + ext):
                    copy(p + ext, os.path.join(old, os.path.basename(p) + ext))
        if kind in ("ledger", "pair"):
            place(os.path.join(pair, "ledger.db"), self.lp)
        self.led = Ledger(self.lp)
        self.mark_restore(kind)
        if kind in ("atm", "pair"):
            place(os.path.join(pair, "atm.db"), self.ap, renew=True)
        if kind == "empty":
            for ext in ("", "-wal", "-shm"):
                if os.path.exists(self.ap + ext):
                    os.unlink(self.ap + ext)
            self.atm = atm_create(self.ap)
        else:
            self.atm = Atm(self.ap)
        # Более высокие известные значения не теряются: раздел 14.5, шаг 7
        with self.led.tx():
            for t, (valid, fix) in known.items():
                self.led.db.execute("UPDATE tasks SET valid=max(valid,?), fix=max(fix,?) WHERE task=?", (valid, fix, t))
        return old

    def mark_restore(self, kind):
        """Новое поколение и отметка - одна транзакция: с этого момента прежние разрешения недействительны."""
        with self.led.tx():
            self.led.put("gen", new())
            self.led.put("restoring", kind)
            self.led.put("commit_msg", None)
            self.led.db.execute("UPDATE tasks SET state='CLOSED_BY_RESTORE' WHERE state<>'DONE'")
            self.led.db.execute("UPDATE grants SET state='UNRESOLVED' WHERE state='GRANTED'")
            self.led.note(["restore", kind, self.led.get("gen")])

    def known_counters(self):
        for t, (_, valid, fix, _) in self.led.counters().items():
            a = self.atm.counters().get(t, [0, 0, ""])
            yield t, (min(max(valid, a[0]), 3), min(max(fix, a[1]), 2))


def copy(src, dst):
    with open(src, "rb") as a, open(dst, "xb") as b:
        b.write(a.read())
        b.flush()
        os.fsync(b.fileno())


def place(src, dst, renew=False):
    """Сначала временный файл, затем замена: прерывание не оставляет половину базы или прежний atm_db_id."""
    tmp = dst + ".restore"
    if os.path.exists(tmp):
        os.unlink(tmp)
    copy(src, tmp)
    if renew:
        db = sqlite3.connect(tmp, isolation_level=None)
        db.execute("PRAGMA journal_mode=DELETE")
        db.executemany("INSERT OR REPLACE INTO meta VALUES(?,?)", [("atm", json.dumps(new())), ("state", '"READ_ONLY"')])
        db.close()
    point()
    for ext in ("-wal", "-shm"):
        if os.path.exists(dst + ext):
            os.unlink(dst + ext)
    os.replace(tmp, dst)
    point()


def file_hash(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def read_only(path):
    return sqlite3.connect("file:" + path.replace("\\", "/") + "?mode=ro&immutable=1", uri=True)


def compare(folder):
    """Шаг 8 раздела 14.4: контрольные значения внутри копий."""
    need(not folder.endswith(".part") or os.path.exists(os.path.join(folder, "MANIFEST.json")), "копия не завершена")
    marks, facts = [], []
    for name in ("ledger.db", "atm.db"):
        db = read_only(os.path.join(folder, name))
        try:
            meta = {k: json.loads(v) for k, v in db.execute("SELECT k, v FROM meta")}
            marks.append(meta.get("watermark"))
            if name == "atm.db":
                facts = [("atm", meta["atm"]), ("gen", meta["gen"]),
                         ("event_no", db.execute("SELECT coalesce(max(no),0) FROM events").fetchone()[0]),
                         ("op_id", h(db.execute("SELECT op, state FROM ops ORDER BY op").fetchall()))]
            else:
                need(marks[0], "нет watermark")
                need(meta["gen"] == marks[0]["gen"], "поколение журнала")
                need(meta["atm"] == marks[0]["atm"], "atm_db_id журнала")
                last = db.execute("SELECT seq, hash FROM ledger ORDER BY seq DESC LIMIT 1").fetchone()
                need(last == (marks[0]["seq"], marks[0]["hash"]), "последняя запись журнала")
                rows = db.execute("SELECT task,attempt,valid,fix,state FROM tasks ORDER BY task")
                need(h({t: [a, v, f, s] for t, a, v, f, s in rows}) == marks[0]["counters"], "счётчики журнала")
        except sqlite3.DatabaseError as e:
            raise Denied("копия повреждена") from e
        finally:
            db.close()
    need(marks[0] and marks[0] == marks[1], "watermark копий не совпадает")
    for k, v in facts:
        need(marks[0][k] == v, "значение внутри копии: " + k)


def integrity(folder):
    """Шаг 9 раздела 14.4."""
    with open(os.path.join(folder, "MANIFEST.json"), encoding="utf-8") as f:
        listing = json.load(f)
    need(set(listing) == {"ledger.db", "atm.db"}, "опись")
    for name, digest in listing.items():
        path = os.path.join(folder, name)
        need(file_hash(path) == digest, "SHA-256 копии")
        db = read_only(path)
        try:
            need(db.execute("PRAGMA integrity_check").fetchall() == [("ok",)], "integrity_check")
            need(not db.execute("PRAGMA foreign_key_check").fetchall(), "связи таблиц")
            if name == "ledger.db":
                prev = ""
                for seq, body, value in db.execute("SELECT seq, body, hash FROM ledger ORDER BY seq"):
                    need(value == h([seq, prev, body]), "цепочка журнала")
                    prev = value
        except sqlite3.DatabaseError as e:
            raise Denied("копия повреждена") from e
        finally:
            db.close()
