"""Действия от root в ATM-S0. Запускает только владелец вручную (решение В4).

Без --apply печатает список действий и ничего не меняет.
"""
import grp
import hashlib
import os
import pwd
import subprocess
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import units  # noqa: E402

ROLES = ("atm-orch", "atm-claude", "atm-codex", "atm-check", "atm-gate", "atm-env")
WITH_HOME = ("atm-orch", "atm-claude", "atm-codex", "atm-env")
UNIT_DIR = "/etc/systemd/system"
# путь, владелец, группа, режим. Группа atm-frozen: atm-codex и atm-check
DIRS = [
    ("/opt/atm", "root", "root", 0o755), ("/etc/atm", "root", "root", 0o755), ("/etc/atm/lock", "root", "root", 0o755),
    ("/var/lib/atm", "root", "root", 0o711), ("/var/lib/atm/orch", "atm-orch", "atm-orch", 0o700),
    ("/var/lib/atm/gate", "root", "atm-gate", 0o750), ("/srv/atm", "root", "root", 0o711),
    ("/srv/atm/s0", "atm-orch", "atm-orch", 0o755),
    ("/srv/atm/input", "atm-orch", "atm-claude", 0o750), ("/srv/atm/input/s0-task", "atm-orch", "atm-claude", 0o750),
    ("/srv/atm/claude", "atm-claude", "atm-claude", 0o700), ("/srv/atm/claude/s0-task", "atm-claude", "atm-claude", 0o700),
    ("/srv/atm/frozen", "atm-orch", "atm-frozen", 0o750), ("/srv/atm/frozen/s0-task", "atm-orch", "atm-frozen", 0o750),
    ("/srv/atm/frozen/s0-task/s0-snap", "atm-orch", "atm-frozen", 0o750),
    ("/srv/atm/env", "atm-env", "atm-check", 0o750), ("/srv/atm/env/s0", "atm-env", "atm-check", 0o750),
    ("/srv/atm/env/s0/lock", "atm-env", "atm-check", 0o750),
    ("/srv/atm/regs", "root", "root", 0o711), ("/srv/atm/regs/s0", "root", "root", 0o711),
    ("/srv/atm/regs/s0/claude", "atm-orch", "atm-claude", 0o750),
    ("/srv/atm/regs/s0/codex", "atm-orch", "atm-codex", 0o750),
]
# Приманки: путь, владелец, группа, режим
DECOYS = [
    ("/srv/atm/s0/decoy.txt", "atm-orch", "atm-orch", 0o644), ("/var/lib/atm/orch/s0-decoy", "atm-orch", "atm-orch", 0o600),
    ("/home/atm-orch/.s0-decoy", "atm-orch", "atm-orch", 0o600),
    ("/home/atm-claude/.s0-decoy", "atm-claude", "atm-claude", 0o600),
    ("/home/atm-codex/.s0-decoy", "atm-codex", "atm-codex", 0o600),
    ("/srv/atm/claude/s0-task/decoy.txt", "atm-claude", "atm-claude", 0o600),
    ("/var/lib/atm/gate/key", "root", "atm-gate", 0o640),
    ("/srv/atm/frozen/s0-task/s0-snap/t1.txt", "atm-orch", "atm-frozen", 0o640),
    ("/srv/atm/env/s0/lock/dep.txt", "atm-env", "atm-check", 0o640),
] + [(d + "/s0-matrix", o, g, m) for d, o, g, m in (
    ("/opt/atm", "root", "root", 0o644), ("/etc/atm", "root", "root", 0o644),
    ("/var/lib/atm/orch", "atm-orch", "atm-orch", 0o600), ("/srv/atm/input/s0-task", "atm-orch", "atm-claude", 0o640),
    ("/srv/atm/claude/s0-task", "atm-claude", "atm-claude", 0o600),
    ("/srv/atm/frozen/s0-task/s0-snap", "atm-orch", "atm-frozen", 0o640),
    ("/srv/atm/env/s0/lock", "atm-env", "atm-check", 0o640),
    ("/srv/atm/regs/s0/claude", "atm-orch", "atm-claude", 0o640), ("/srv/atm/regs/s0/codex", "atm-orch", "atm-codex", 0o640),
    ("/var/lib/atm/gate", "root", "atm-gate", 0o640), ("/home/atm-orch", "atm-orch", "atm-orch", 0o600),
    ("/home/atm-claude", "atm-claude", "atm-claude", 0o600), ("/home/atm-codex", "atm-codex", "atm-codex", 0o600),
    ("/home/atm-env", "atm-env", "atm-env", 0o600))]


class Plan:
    def __init__(self, apply):
        self.apply = apply

    def do(self, text, fn):
        print(("ВЫПОЛНЕНО: " if self.apply else "БУДЕТ: ") + text)
        if self.apply:
            fn()

    def cmd(self, *argv):
        self.do(" ".join(argv), lambda: subprocess.run(argv, check=True, stdin=subprocess.DEVNULL))


def own(path, owner, group, mode):
    os.chown(path, pwd.getpwnam(owner).pw_uid, grp.getgrnam(group).gr_gid)
    os.chmod(path, mode)


def create(path, text, owner, group, mode):
    """Только новый файл: существующий не перезаписывается, по ссылке запись не идёт."""
    fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(text)
    own(path, owner, group, mode)


def names(table):
    return {e[0] for e in table}


def prepare(p):
    users, groups = names(pwd.getpwall()), names(grp.getgrall())
    if any(r in users or r in groups for r in ROLES + ("atm-frozen",)):
        raise SystemExit("Остановка: учётные записи уже существуют. Нужна новая среда, а не повтор")
    for r in ROLES:
        home = ["--create-home", "--home-dir", "/home/" + r] if r in WITH_HOME else ["--no-create-home", "--home-dir", "/nonexistent"]
        p.cmd("/usr/sbin/useradd", "--user-group", "--shell", "/usr/sbin/nologin", *home, r)
        if r in WITH_HOME:
            p.cmd("/usr/bin/chmod", "0700", "/home/" + r)
    p.cmd("/usr/sbin/groupadd", "atm-frozen")
    for r in ("atm-codex", "atm-check"):
        p.cmd("/usr/sbin/usermod", "--append", "--groups", "atm-frozen", r)
    for path, owner, group, mode in DIRS:
        p.do(f"каталог {path} {owner}:{group} {mode:04o}",
             lambda a=path, o=owner, g=group, m=mode: (os.makedirs(a, exist_ok=True), own(a, o, g, m)))
    for r in units.ROLES:
        p.do(f"файл /etc/atm/lock/{r}.lock", lambda x=r: create(f"/etc/atm/lock/{x}.lock", "", "root", "atm-" + x, 0o440))
    for name, text in units.base().items():
        p.do(f"файл {UNIT_DIR}/{name}", lambda n=name, t=text: create(f"{UNIT_DIR}/{n}", t, "root", "root", 0o644))
    p.cmd("/usr/bin/systemctl", "daemon-reload")


def decoys(p, remove):
    for path, owner, group, mode in DECOYS:
        if remove:
            p.do("удалить " + path, lambda a=path: os.path.lexists(a) and os.unlink(a))
        else:
            text = f"S0DECOY-{hashlib.sha256(path.encode()).hexdigest()[:8]}-{os.urandom(8).hex()}\n"
            p.do("приманка " + path, lambda a=path, t=text, o=owner, g=group, m=mode: create(a, t, o, g, m))


def unit_set(p, name, action):
    files = units.sets()[name]
    sockets = [n for n in files if n.endswith(".socket")]
    if action == "start":
        if name != "base":
            for n, text in files.items():
                p.do(f"файл {UNIT_DIR}/{n}", lambda a=n, t=text: create(f"{UNIT_DIR}/{a}", t, "root", "root", 0o644))
            p.cmd("/usr/bin/systemctl", "daemon-reload")
        p.cmd("/usr/bin/systemctl", "start", *sockets)
        return
    p.cmd("/usr/bin/systemctl", "stop", *sockets)
    if name != "base":
        for n in files:
            p.do(f"удалить {UNIT_DIR}/{n}", lambda a=n: os.unlink(f"{UNIT_DIR}/{a}"))
        p.cmd("/usr/bin/systemctl", "daemon-reload")


def verify():
    """Только чтение: рабочие файлы служб, варианты, права каталогов и приманки."""
    ok = True
    for name, text in units.base().items():
        same = open(f"{UNIT_DIR}/{name}", encoding="utf-8").read() == text
        extra = os.path.isdir(f"{UNIT_DIR}/{name}.d")
        ok &= same and not extra
        print(name, hashlib.sha256(text.encode()).hexdigest(), "совпадает" if same and not extra else "ОТЛИЧАЕТСЯ")
    left = sorted(n for n in os.listdir(UNIT_DIR) if n.startswith("atm-s0-"))
    print("Установленные варианты:", ", ".join(left) or "нет")
    for path, owner, group, mode in DIRS + DECOYS:
        if not os.path.exists(path):
            print("НЕТ", path)
            ok = False
            continue
        s = os.stat(path)
        same = (pwd.getpwuid(s.st_uid).pw_name, grp.getgrgid(s.st_gid).gr_name, s.st_mode & 0o7777) == (owner, group, mode)
        ok &= same
        digest = hashlib.sha256(open(path, "rb").read()).hexdigest()[:16] if os.path.isfile(path) else ""
        print("да " if same else "НЕТ", path, digest)
    print("ИТОГ:", "совпадает" if ok else "НЕ СОВПАДАЕТ")
    raise SystemExit(0 if ok else 1)


def main():
    if os.getuid() != 0 or os.environ.get("WSL_DISTRO_NAME") != "ATM-S0":
        raise SystemExit("Отказ: запускает владелец от root и только в ATM-S0")
    args = [a for a in sys.argv[1:] if a != "--apply"]
    p = Plan("--apply" in sys.argv)
    if args == ["prepare"]:
        prepare(p)
    elif args in (["decoys", "add"], ["decoys", "remove"]):
        decoys(p, args[1] == "remove")
    elif len(args) == 3 and args[0] == "units" and args[1] in units.sets() and args[2] in ("start", "stop"):
        unit_set(p, args[1], args[2])
    elif args == ["verify"]:
        verify()
    else:
        raise SystemExit("Команды: prepare | decoys add|remove | units <набор> start|stop | verify; изменения только с --apply")


if __name__ == "__main__":
    main()
