"""Сверка установленной копии. Только чтение: ничего не создаёт, не исправляет и не удаляет.

s0win.py передаёт этот текст в ATM-S0 через stdin и дописывает первой строкой список UNITS. Поэтому копию
проверяет код из проверенного комплекта Windows, а не код из самой копии. Работает от пользователя nobody.
"""
import grp
import hashlib
import json
import os
import pwd
import stat
import subprocess

ROOT = "/opt/atm-s0"
UNIT_DIRS = ("/etc/systemd/system", "/etc/systemd/system.control", "/run/systemd/system", "/run/systemd/system.control",
             "/run/systemd/transient", "/run/systemd/generator", "/run/systemd/generator.early", "/run/systemd/generator.late",
             "/usr/local/lib/systemd/system", "/usr/lib/systemd/system")
PARENTS = ("/", "/opt", "/etc", "/etc/systemd", "/etc/systemd/system")
SHOW = ("Id", "LoadState", "ActiveState", "FragmentPath", "DropInPaths", "NeedDaemonReload")


def entry(path):
    s = os.lstat(path)
    out = {"type": "dir" if stat.S_ISDIR(s.st_mode) else "file" if stat.S_ISREG(s.st_mode) else "other",
           "uid": s.st_uid, "gid": s.st_gid, "mode": oct(stat.S_IMODE(s.st_mode)), "ino": s.st_ino, "ctime_ns": s.st_ctime_ns}
    if out["type"] == "file":
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
        with os.fdopen(fd, "rb") as f:
            out["sha256"] = hashlib.sha256(f.read()).hexdigest()
            now = os.fstat(f.fileno())
        if (now.st_ino, now.st_ctime_ns) != (s.st_ino, s.st_ctime_ns):
            raise RuntimeError("файл изменился во время чтения: " + path)
        out["nlink"] = s.st_nlink
    return out


def fail(e):
    raise e


def scan(base, keep=lambda rel: True):
    out = {}
    for root, dirs, names in os.walk(base, onerror=fail):
        for n in dirs + names:
            path = os.path.join(root, n)
            if keep(os.path.relpath(path, base)):
                out[path] = entry(path)
    return out


def show(units):
    if not units:
        return []
    p = subprocess.run(["/usr/bin/systemctl", "show", "-p", ",".join(SHOW), "--", *units], capture_output=True, text=True,
                       timeout=60, check=True, stdin=subprocess.DEVNULL)
    return [dict(line.split("=", 1) for line in block.splitlines()) for block in p.stdout.strip().split("\n\n")]


def main():
    units = {}
    for d in UNIT_DIRS:
        if os.path.isdir(d):
            units.update(scan(d, lambda rel: any(p.startswith("atm-") for p in rel.split("/"))))
    try:
        frozen = grp.getgrnam("atm-frozen")
        frozen = {"gid": frozen.gr_gid, "members": sorted(
            {*frozen.gr_mem, *(u.pw_name for u in pwd.getpwall() if u.pw_gid == frozen.gr_gid)})}
    except KeyError:
        frozen = None
    tools = {}
    for p in ("/usr/bin/python3", "/usr/bin/bwrap", "/usr/lib/systemd/systemd", "/usr/bin/systemctl"):
        real = os.path.realpath(p)
        tools[p] = {"path": real, **entry(real)} if os.path.exists(real) else None
    print(json.dumps({
        "distro": os.environ.get("WSL_DISTRO_NAME"), "uid": os.getuid(), "root": entry(ROOT), "files": scan(ROOT),
        "parents": {p: entry(p) for p in PARENTS}, "wsl_conf": entry("/etc/wsl.conf"), "units": units, "loaded": show(UNITS),
        "frozen_group": frozen, "tools": tools}, ensure_ascii=False))


main()
