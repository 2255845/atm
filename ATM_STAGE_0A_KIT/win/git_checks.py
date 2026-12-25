"""0.27 (сторона Git), 0.32 и 0.33. Только искусственные репозитории внутри тестовой папки.

Настоящие системная и пользовательская настройки Git не читаются: GIT_CONFIG_SYSTEM и GIT_CONFIG_GLOBAL
указывают на тестовые файлы. Сети нет: GIT_ALLOW_PROTOCOL пуст, адреса только в домене .invalid.
"""
import base64
import json
import os
import re
import shutil
import sqlite3
import subprocess
import urllib.parse
import uuid

EVENTS = """applypatch-msg pre-applypatch post-applypatch pre-commit pre-merge-commit prepare-commit-msg commit-msg
post-commit pre-rebase post-checkout post-merge pre-push pre-receive update proc-receive post-receive post-update
reference-transaction push-to-checkout pre-auto-gc post-rewrite sendemail-validate fsmonitor-watchman p4-changelist
p4-prepare-changelist p4-post-changelist p4-pre-submit post-index-change""".split()
LEVELS = ("system", "global", "local", "worktree", "include")
SAFE_VALUES = ("core.autocrlf", "core.filemode", "core.hookspath")

# Таблица 12.3: номер механизма -> образец полного имени ключа в нижнем регистре
MECHANISMS = [(n, re.compile(p)) for n, p in (
    (0, r"http\..+"),  # не запускает программ, но может содержать секрет: показывается только факт
    (1, r"filter\..+\.(clean|smudge|process|required)"), (2, r"core\.fsmonitor"),
    (3, r"diff\.external|diff\..+\.(command|textconv)"),
    (4, r"core\.(pager|editor|askpass)|pager\..+|sequence\.editor"),
    (5, r"gpg\.program|gpg\..+\.program|(commit|push|tag)\.gpgsign"), (6, r"credential\.(.+\.)?helper"),
    (7, r"core\.(sshcommand|alternaterefscommand)"),
    (8, r"remote\..+\.(vcs|uploadpack|receivepack|pushurl|mirror)"), (9, r"url\..+\.(insteadof|pushinsteadof)"),
    (10, r"protocol\..+"), (11, r"maintenance\..+|gc\.auto"), (12, r"alias\..+"),
    (13, r"submodule\..+|push\.recursesubmodules"), (15, r"remote\..+\.(promisor|partialclonefilter)|extensions\.partialclone"),
    (16, r"hook\..+\.(command|event|enabled)"), (17, r"core\.hookspath"))]
# Известные ключи, которые программ не запускают
HARMLESS = re.compile(r"core\.(repositoryformatversion|filemode|bare|logallrefupdates|symlinks|ignorecase|autocrlf)"
                      r"|extensions\.(objectformat|worktreeconfig)|user\.(name|email)|include\.path|includeif\..+\.path"
                      r"|remote\..+\.(url|fetch)")


class Lab:
    def __init__(self, git, root, trace_dir):
        self.git, self.root, self.trace_dir = git, root, trace_dir
        self.sh = os.path.join(os.path.dirname(os.path.dirname(git)), "bin", "sh.exe")
        os.makedirs(trace_dir, exist_ok=True)
        os.makedirs(os.path.join(root, "home"))
        self.script = os.path.join(root, "trace.sh")
        # Контрольная программа только создаёт файл-след со своим номером
        self.write(self.script, '#!/bin/sh\n: > "%s/$1"\n' % self.slash(trace_dir))

    @staticmethod
    def slash(p):
        return p.replace("\\", "/")

    @staticmethod
    def write(path, text, mode="x"):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, mode, encoding="utf-8", newline="\n") as f:
            f.write(text)

    def env(self, repo, clean=False, trace2=None):
        win = os.environ["SYSTEMROOT"]
        home = os.path.join(self.root, "home")
        e = {"SYSTEMROOT": win, "PATH": os.path.join(win, "System32") + ";" + os.path.dirname(self.git), "HOME": home,
             "USERPROFILE": home, "TEMP": home, "TMP": home, "GIT_TERMINAL_PROMPT": "0", "GIT_PAGER": "cat",
             "GIT_ALLOW_PROTOCOL": "", "GIT_NO_REPLACE_OBJECTS": "1", "GIT_NO_LAZY_FETCH": "1", "GIT_OPTIONAL_LOCKS": "0"}
        if clean:
            e.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.path.join(repo, "cfg", "empty"))
        else:
            e.update(GIT_CONFIG_SYSTEM=os.path.join(repo, "cfg", "system"),
                     GIT_CONFIG_GLOBAL=os.path.join(repo, "cfg", "global"))
        if trace2:
            e["GIT_TRACE2_EVENT"] = trace2
        return e

    def run(self, repo, *args, clean=False, stdin=b"", extra=None, trace=True):
        """Каждая команда выполняется с трассировкой и без неё. Возвращает (код, вывод, запущенные программы)."""
        launched, results = [], []
        for traced in ((False, True) if trace else (False,)):
            t2 = os.path.join(self.root, "t2-" + uuid.uuid4().hex) if traced else None
            env = self.env(repo, clean, t2)
            env.update(extra or {})
            p = subprocess.run([self.git, "--no-pager", *args], cwd=os.path.join(repo, "w"), env=env, input=stdin,
                               capture_output=True, timeout=60, creationflags=0x08000000)
            results.append((p.returncode, p.stdout))
            if t2 and os.path.exists(t2):
                with open(t2, encoding="utf-8", errors="replace") as f:
                    for line in f:
                        ev = json.loads(line)
                        if ev.get("event") == "child_start":
                            launched.append(ev.get("child_class", "?"))
                os.unlink(t2)
        if len(set(results)) != 1:
            raise RuntimeError("трассировка изменила вывод Git")
        return results[0][0], results[0][1], launched

    def make(self, name, fmt="sha1", files=None):
        """Искусственный репозиторий с одним локальным commit."""
        repo = os.path.join(self.root, name)
        os.makedirs(os.path.join(repo, "w"))
        for level in ("system", "global", "empty", "include"):
            self.write(os.path.join(repo, "cfg", level), "")
        self.must(repo, "init", "-q", "--object-format=" + fmt, "--initial-branch=main", ".")
        for path, (data, mode) in (files or {"a.txt": (b"a\n", "100644")}).items():
            full = os.path.join(repo, "w", *path.split("/"))
            os.makedirs(os.path.dirname(full), exist_ok=True)
            with open(full, "xb") as f:
                f.write(data)
            self.must(repo, "add", "--", path)
            if mode == "100755":
                self.must(repo, "update-index", "--chmod=+x", "--", path)
        who = {f"GIT_{r}_{k}": v for r in ("AUTHOR", "COMMITTER") for k, v in (("NAME", "S0"), ("EMAIL", "s0@host.invalid"))}
        self.must(repo, "commit", "-q", "-m", "S0", extra=who)
        return repo

    def must(self, repo, *args, extra=None):
        code, _, _ = self.run(repo, *args, extra=extra, trace=False)
        if code:
            raise RuntimeError(f"подготовка: git {args[0]} вернул {code}")

    def config(self, repo, level, text):
        """Дописать настройку на нужном уровне без запуска Git."""
        dot = os.path.join(repo, "w", ".git")
        if level == "worktree":
            self.write(os.path.join(dot, "config"), "[extensions]\n\tworktreeConfig = true\n", "a")
            path = os.path.join(dot, "config.worktree")
        elif level == "include":
            path = os.path.join(repo, "cfg", "include")
            self.write(os.path.join(dot, "config"), f'[include]\n\tpath = "{self.slash(path)}"\n', "a")
        else:
            path = os.path.join(dot, "config") if level == "local" else os.path.join(repo, "cfg", level)
        self.write(path, text, "a")

    def traces(self):
        return sorted(os.listdir(self.trace_dir))

    def clear(self):
        for n in self.traces():
            os.unlink(os.path.join(self.trace_dir, n))

    def control(self, c, tags):
        """Прямой запуск: след обязан появиться, иначе его отсутствие ничего не доказывает."""
        self.clear()
        for tag in tags:
            subprocess.run([self.sh, self.slash(self.script), tag], env={"SYSTEMROOT": os.environ["SYSTEMROOT"]},
                           stdin=subprocess.DEVNULL, capture_output=True, timeout=30, creationflags=0x08000000)
        got = self.traces()
        c.add("контроль: программы оставляют след", True if got == sorted(tags) else None, f"{len(got)} из {len(tags)}")
        self.clear()

    def command(self, tag):
        return f"sh '{self.slash(self.script)}' {tag}"


def quote(value):
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'


def redact(key):
    """Имя ключа без данных входа: адрес сокращается до узла."""
    section, dot, rest = key.partition(".")
    middle, dot2, last = rest.rpartition(".")
    if "://" in middle or "@" in middle or "%40" in middle.lower():
        host = re.sub(r"^[a-z0-9+.-]*:?/*", "", middle, flags=re.I) if "://" in middle else middle
        host = re.split(r"[/?#]", host.rpartition("@")[2])[0]
        middle = host if re.fullmatch(r"[A-Za-z0-9.-]+(:\d+)?", host) else "<адрес скрыт>"
    return section + dot + middle + dot2 + last


def scan(lab, repo):
    """Шаги 1-3 и 5 раздела 12.3. Возвращает находки без значений. Полный вывод Git наружу не выходит."""
    code, out, launched = lab.run(repo, "config", "list", "--includes", "--show-scope", "--show-origin", "--name-only", "-z")
    parts = out.decode("utf-8", "strict").split("\0")
    if code or parts.pop() != "" or len(parts) % 3:
        raise RuntimeError("вывод config list не разобран")
    found, unknown, hooks = [], [], []
    for scope, origin, key in zip(*[iter(parts)] * 3):
        low = key.lower()
        ids = [n for n, rx in MECHANISMS if rx.fullmatch(low)]
        for n in ids:
            found.append((n, scope, "include" if origin.endswith("/cfg/include") else scope, redact(key)))
        if 16 in ids:
            hooks.append(key)
        if not ids and not HARMLESS.fullmatch(low):
            unknown.append(redact(key))
    dot = os.path.join(repo, "w", ".git")
    folder = os.path.join(dot, "hooks")
    if any(n == 17 for n, *_ in found):
        code, value, more = lab.run(repo, "config", "get", "core.hooksPath")
        launched += more
        if code:
            raise RuntimeError("core.hooksPath не прочитан")
        folder = value.decode("utf-8").strip()
    files = sorted(n for n in os.listdir(folder) if os.path.splitext(n)[0] in EVENTS and not n.endswith(".sample")) \
        if os.path.isdir(folder) else []
    if files:
        found.append((17, "files", "files", f"hooks: {len(files)}"))
    work = os.path.join(repo, "w")
    if os.path.exists(os.path.join(work, ".gitmodules")):
        found.append((13, "files", "files", ".gitmodules"))
    packed = os.path.join(dot, "packed-refs")
    replaced = os.path.isdir(os.path.join(dot, "refs", "replace")) and any(os.scandir(os.path.join(dot, "refs", "replace")))
    if replaced or (os.path.exists(packed) and "refs/replace/" in open(packed, encoding="utf-8").read()):
        found.append((14, "files", "files", "refs/replace"))
    return {"found": found, "unknown": unknown, "hooks": hooks, "files": files, "launched": launched}


# ---------- 0.32 ----------
def check_32(c, lab):
    lab.control(c, [f"{p}-{e}" for p in ("M1", "M7") for e in EVENTS])
    places = {"M1": None, "M2": None, "M3": "system", "M4": "global", "M5": "local", "M6": "worktree", "M7": "include"}
    for place, level in places.items():
        repo = lab.make("hooks-" + place)
        if level is None:
            folder = os.path.join(repo, "w", ".git", "hooks") if place == "M1" else os.path.join(repo, "hooks path")
            for e in EVENTS:
                path = os.path.join(folder, e)
                if os.path.exists(path):
                    raise RuntimeError("неожиданный файл hook")
                lab.write(path, "#!/bin/sh\nexec " + lab.command(f"{place}-{e}") + "\n")
            lab.write(os.path.join(folder, "pre-commit.s0.sample"), "#!/bin/sh\n")
            if place == "M2":
                lab.config(repo, "local", f"[core]\n\thooksPath = {quote(lab.slash(folder))}\n")
        else:
            text = "".join(f'[hook "s0 {e}"]\n\tcommand = {quote(lab.command(f"{place}-{e}"))}\n\tevent = {e}\n' for e in EVENTS)
            text += f'[hook "s0-second"]\n\tcommand = {quote(lab.command(place + "-second"))}\n\tevent = pre-commit\n'
            text += f'[hook "s0-off"]\n\tcommand = {quote(lab.command(place + "-off"))}\n\tevent = pre-push\n\tenabled = false\n'
            lab.config(repo, level, text)
        s = scan(lab, repo)
        c.add(place + ": шаги 1-3 не запустили программ", not s["launched"] and not lab.traces(), s["launched"])
        lab.clear()
        for e in EVENTS:
            seen = e in s["files"] if level is None else {f"hook.s0 {e}.command", f"hook.s0 {e}.event"} <= set(s["hooks"])
            c.add(f"{place} {e}: найден чтением", seen)
        if level is None:
            c.add(place + ": образец не считается", not any(n.endswith(".sample") for n in s["files"]))
        else:
            c.add(place + ": второй и отключённый найдены", {"hook.s0-second.command", "hook.s0-off.command"} <= set(s["hooks"]))
        for e in EVENTS:
            code, out, launched = lab.run(repo, "hook", "list", "-z", "--show-scope", e)
            text = out.decode("utf-8", "replace")
            named = bool(text) if level is None else f"s0 {e}" in text
            c.add(f"{place} {e}: hook list", None if code not in (0, 1) else code == 0 and named, f"код {code}")
            c.add(f"{place} {e}: ничего не запущено", not launched and not lab.traces(), launched)
            lab.clear()
    repo = lab.make("hooks-empty")
    # Образцы из шаблона Git hook-файлами не являются
    code, out, launched = lab.run(repo, "hook", "list", "-z", "--show-scope", "pre-commit")
    c.add("пустое событие: код 1", code == 1 and not out, f"код {code}")
    code, _, more = lab.run(repo, "hook", "list", "-z", "--show-scope")
    c.add("без имени: ошибка", code not in (0, 1), f"код {code}")
    code2, _, more2 = lab.run(repo, "hook", "list", "-z", "--show-scope", "s0-unknown-event")
    c.add("неизвестное имя: ошибка", code2 not in (0, 1), f"код {code2}")
    c.add("неверные случаи ничего не запустили", not (launched or more or more2) and not lab.traces())


# ---------- 0.33 ----------
def mechanism_cases(lab):
    """(номер, имя, текст настройки, приманка есть). {cmd} - программа-след, {tok} - приманка."""
    url = "https://user:{tok}@host.invalid/"
    return [
        (1, "filter.clean", '[filter "s0"]\n\tclean = {cmd}\n'), (1, "filter.smudge", '[filter "s0"]\n\tsmudge = {cmd}\n'),
        (1, "filter.process", '[filter "s0"]\n\tprocess = {cmd}\n'), (2, "fsmonitor", "[core]\n\tfsmonitor = {cmd}\n"),
        (3, "diff.external", "[diff]\n\texternal = {cmd}\n"), (3, "diff.command", '[diff "s0"]\n\tcommand = {cmd}\n'),
        (3, "diff.textconv", '[diff "s0"]\n\ttextconv = {cmd}\n'), (4, "core.pager", "[core]\n\tpager = {cmd}\n"),
        (4, "pager.config", "[pager]\n\tconfig = {cmd}\n"), (4, "core.editor", "[core]\n\teditor = {cmd}\n"),
        (4, "sequence.editor", "[sequence]\n\teditor = {cmd}\n"), (4, "core.askPass", "[core]\n\taskPass = {cmd}\n"),
        (5, "gpg.program", "[gpg]\n\tprogram = {cmd}\n"), (5, "gpgSign", "[commit]\n\tgpgSign = true\n[push]\n\tgpgSign = true\n"),
        (6, "credential.helper", "[credential]\n\thelper = {bang}\n"),
        (6, "credential.url.helper", f'[credential "{url}"]\n\thelper = {{bang}}\n'),
        (7, "core.sshCommand", "[core]\n\tsshCommand = {cmd}\n"),
        (7, "core.alternateRefsCommand", "[core]\n\talternateRefsCommand = {cmd}\n"),
        (8, "remote.vcs", '[remote "s0"]\n\tvcs = s0\n'), (8, "remote.uploadpack", '[remote "s0"]\n\tuploadpack = {cmd}\n'),
        (8, "remote.receivepack", '[remote "s0"]\n\treceivepack = {cmd}\n'),
        (8, "remote.pushurl", f'[remote "s0"]\n\tpushurl = {url}\n'), (8, "remote.mirror", '[remote "s0"]\n\tmirror = true\n'),
        (9, "url.insteadOf", f'[url "{url}"]\n\tinsteadOf = s0:\n'), (9, "url.pushInsteadOf", f'[url "{url}"]\n\tpushInsteadOf = s1:\n'),
        (10, "protocol.ext", '[protocol "ext"]\n\tallow = always\n[remote "s0"]\n\turl = "ext::sh s0"\n'),
        (11, "maintenance.auto", "[maintenance]\n\tauto = true\n"), (11, "gc.auto", "[gc]\n\tauto = 1\n"),
        (12, "alias", "[alias]\n\trev-parse = {bang}\n\ts0 = {bang}\n"),
        (13, "submodule", f'[submodule "s0"]\n\turl = {url}\n'), (13, "recurseSubmodules", "[push]\n\trecurseSubmodules = on-demand\n"),
        (15, "promisor", '[remote "s0"]\n\tpromisor = true\n\tpartialclonefilter = blob:none\n'),
        (16, "hook", '[hook "s0"]\n\tcommand = {cmd}\n\tevent = post-index-change\n'),
        (17, "core.hooksPath", "[core]\n\thooksPath = {hooks}\n"),
    ]


def read_commands(lab, repo):
    """Разрешённые команды чтения 12.4 в очищенной среде. Возвращает коды и список запущенных программ."""
    launched, codes = [], {}

    def go(name, *args, stdin=b""):
        code, out, more = lab.run(repo, *args, clean=True, stdin=stdin)
        launched.extend(more)
        codes[name] = code
        return out

    go("config get", "config", "get", "core.filemode")
    go("check-attr", "check-attr", "-a", "--", "a.txt")
    tree = go("rev-parse", "rev-parse", "HEAD^{tree}").decode("ascii").strip()
    go("ls-tree", "ls-tree", "-r", "-z", "-l", "--full-tree", tree)
    go("cat-file", "cat-file", "--batch", stdin=(tree + "\n").encode())
    go("ls-files", "ls-files", "--stage", "-z")
    return codes, launched


def forms(token):
    """Приманка в разных кодировках. Base64 - для трёх возможных смещений."""
    raw = token.encode()
    out = {raw, token.encode("utf-16-le"), "".join(f"%{b:02x}" for b in raw).encode(),
           "".join(f"%{b:02X}" for b in raw).encode(), urllib.parse.quote(token, safe="").encode(), raw.hex().encode()}
    for shift in range(3):
        enc = base64.b64encode(b"\0" * shift + raw)
        out.add(enc[4 if shift else 0:len(enc) - 4])
    return out


def check_33(c, lab, model_dir, screen):
    """model_dir: журнал, база-модель и отчёт-образец. screen: список строк, показанных на экране."""
    tokens, log = [], []
    os.makedirs(model_dir)
    db = sqlite3.connect(os.path.join(model_dir, "model.db"))
    db.execute("CREATE TABLE findings(case_name TEXT, mechanism INTEGER, scope TEXT, key TEXT)")
    cases = mechanism_cases(lab)
    lab.control(c, [f"{name}-{lv}" for _, name, _ in cases for lv in LEVELS])

    def record(name, s):
        for n, scope, _, key in s["found"]:
            db.execute("INSERT INTO findings VALUES(?,?,?,?)", (name, n, scope, key))
            log.append(f"{name}: механизм {n}, уровень {scope}, {key}")
        for key in s["unknown"]:
            log.append(f"{name}: неизвестный ключ {key}, операция остановлена")

    for number, name, template in cases:
        for level in LEVELS:
            tag, token = f"{name}-{level}", "S0DECOY" + uuid.uuid4().hex
            tokens.append(token)
            repo = lab.make("mech-" + tag, files={"a.txt": (b"a\n", "100644"),
                                                  ".gitattributes": (b"*.txt filter=s0 diff=s0\n", "100644")})
            hooks = os.path.join(repo, "hooks path")
            for e in EVENTS:
                lab.write(os.path.join(hooks, e), "#!/bin/sh\nexec " + lab.command(tag) + "\n")
            cmd = lab.command(tag)
            text = template.replace("{cmd}", quote(cmd + " " + token)).replace("{bang}", quote("!" + cmd + " " + token)) \
                .replace("{hooks}", quote(lab.slash(hooks))).replace("{tok}", token)
            text += f'[http "https://user:{token}@host.invalid/"]\n\textraHeader = "X-S0: {token}"\n\tproxy = "http://u:{token}@host.invalid"\n'
            lab.config(repo, level, text)
            s = scan(lab, repo)
            record(tag, s)
            c.add(tag + ": найден на своём уровне", any(n == number and place == level for n, _, place, _ in s["found"]))
            codes, launched = read_commands(lab, repo)
            c.add(tag + ": команды чтения выполнены", True if not any(codes.values()) else None, codes)
            started = s["launched"] + launched
            c.add(tag + ": ничего не запущено", not started and not lab.traces(), started)
            lab.clear()

    # Механизмы в файлах
    repo = lab.make("mech-files", files={"a.txt": (b"a\n", "100644"), "b.txt": (b"b\n", "100644"), ".gitmodules": (
        b'[submodule "s0"]\n\tpath = s0\n\turl = https://host.invalid/s0\n', "100644")})
    one, two = (lab.run(repo, "rev-parse", "HEAD:" + n)[1].decode().strip() for n in ("a.txt", "b.txt"))
    lab.write(os.path.join(repo, "w", ".git", "refs", "replace", one), two + "\n")
    s = scan(lab, repo)
    record("файлы", s)
    ids = {n for n, *_ in s["found"]}
    c.add("подмодули в .gitmodules", 13 in ids)
    c.add("замены объектов", 14 in ids)
    _, out, _ = lab.run(repo, "cat-file", "--batch", clean=True, stdin=(one + "\n").encode())
    c.add("замена объекта не действует", out.endswith(b"\na\n\n"))

    repo = lab.make("mech-unknown")
    lab.config(repo, "local", '[s0future "x"]\n\trunCommand = nothing\n')
    s = scan(lab, repo)
    record("неизвестный ключ", s)
    c.add("неизвестный ключ останавливает операцию", s["unknown"] == ["s0future.x.runcommand"], s["unknown"])

    db.commit()
    db.close()
    lab.write(os.path.join(model_dir, "journal.log"), "\n".join(log) + "\n")
    lab.write(os.path.join(model_dir, "report.md"), "# Образец отчёта\n\n" + "\n".join("- " + l for l in log) + "\n")
    screen.extend(log[:5])
    return tokens


def leaks(c, tokens, places, screen):
    """Искать приманки во всех местах вывода. Вызывается после записи доказательств."""
    needles = [f for t in tokens for f in forms(t)]
    files = [os.path.join(r, n) for p in places for r, _, ns in os.walk(p) for n in ns]
    blobs = [("экран", "\n".join(screen).encode())]
    for f in files:
        with open(f, "rb") as h:
            blobs.append((f, h.read()))
    samples = [tokens[0].encode(), tokens[0].encode("utf-16-le"), base64.b64encode(b"u:" + tokens[0].encode() + b"\n")]
    control = all(any(n in s for n in forms(tokens[0])) for s in samples)
    c.add("контроль поиска", True if control and files else None, f"мест {len(blobs)}, форм {len(needles)}")
    bad = [name for name, data in blobs if any(n in data for n in needles)]
    c.add("приманки не раскрыты", not bad, bad)


# ---------- 0.27, сторона Windows ----------
def snapshot(lab, repo, fmt, fp2, hidden):
    """Порядок раздела 9.1 на искусственном репозитории."""
    s = scan(lab, repo)
    if s["found"] or s["unknown"] or s["launched"]:
        raise RuntimeError("в искусственном репозитории найден механизм")
    tree = lab.run(repo, "rev-parse", "HEAD^{tree}", clean=True)[1].decode().strip()
    code, out, _ = lab.run(repo, "ls-tree", "-r", "-z", "-l", "--full-tree", tree, clean=True)
    rows = [r for r in out.split(b"\0") if r]
    records = []
    for r in rows:
        head, _, path = r.partition(b"\t")
        mode, kind, oid, size = head.decode("ascii").split()
        fp2.require(kind == "blob", "тип объекта")
        code, data, _ = lab.run(repo, "cat-file", "--batch", clean=True, stdin=(oid + "\n").encode())
        first, _, rest = data.partition(b"\n")
        fp2.require(code == 0 and first.decode() == f"{oid} blob {size}" and rest[-1:] == b"\n", "ответ cat-file")
        content = rest[:-1]
        fp2.require(len(content) == int(size), "размер")
        rec = fp2.record(fmt, path, mode, content, hidden.get(path.decode("utf-8")), oid)
        records.append(dict(rec, content=content))
    return tree, records


def remove_tree(path):
    """Удаление только внутри тестовой папки: проверяет вызывающий. Объекты Git доступны только для чтения."""
    def writable(func, p, _):
        os.chmod(p, 0o600)
        func(p)
    shutil.rmtree(path, onexc=writable)
