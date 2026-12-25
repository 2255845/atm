"""Варианты служб для 0.6, 0.8, 0.10A-0.12 и 0.14. Строятся из рабочих файлов, рабочие файлы не меняются."""
import os
import re

HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "units")
ROLES = ("claude", "codex", "check")
MARK = "# --- protective ---\n"


def base():
    out = {}
    for r in ROLES:
        for name in (f"atm-{r}@.service", f"atm-{r}.socket"):
            with open(os.path.join(HERE, name), encoding="utf-8") as f:
                out[name] = f.read()
    return out


def protective(role):
    """Список строк защиты роли. Каждая удаляется по одной."""
    return [l for l in base()[f"atm-{role}@.service"].split(MARK)[1].splitlines() if l]


def replace(text, key, value):
    new, n = re.subn(rf"(?m)^{key}=.*$", f"{key}={value}", text)
    if n != 1:
        raise SystemExit(f"Ошибка комплекта: параметр {key} найден {n} раз")
    return new


def variant(role, suffix, edit=lambda t: t, connections=1):
    b = base()
    name = f"atm-s0-{role}-{suffix}"
    socket = replace(b[f"atm-{role}.socket"], "ListenStream", f"/run/atm/s0-{role}-{suffix}.sock")
    socket = replace(socket, "MaxConnections", str(connections))
    return {name + "@.service": edit(b[f"atm-{role}@.service"]), name + ".socket": socket}


def limits(memory):
    def edit(t):
        for k, v in (("CPUQuota", "20%"), ("MemoryMax", memory), ("TasksMax", "32"), ("LimitFSIZE", "8M"),
                     ("RuntimeMaxSec", "20")):
            t = replace(t, k, v)
        if t.count("size=2G") != 1:
            raise SystemExit("Ошибка комплекта: size")
        return t.replace("size=2G", "size=128M").replace(MARK, "Environment=S0_OUT_LIMIT=1048576\n" + MARK)
    return edit


def sets():
    """Имя набора -> файлы. Набор включает и выключает владелец."""
    nolock = lambda t: t.replace(MARK, "Environment=S0_NOLOCK=1\n" + MARK)  # noqa: E731
    hung = lambda t: replace(replace(t, "ExecStart", "/usr/bin/python3 -I -B /opt/atm-s0/hung_runner.py"),  # noqa: E731
                             "RuntimeMaxSec", "30")
    out = {"base": base(), "gates": {}, "time": {}, "limits": {}}
    out["gates"].update(variant("check", "g1", nolock, 64))
    out["gates"].update(variant("check", "g3", nolock, 1))
    out["gates"].update(variant("check", "g4", connections=64))
    out["time"].update(variant("check", "t30", lambda t: replace(t, "RuntimeMaxSec", "30")))
    out["time"].update(variant("check", "hung", hung))
    out["limits"].update(variant("check", "lim", limits("64M")))
    out["limits"].update(variant("check", "limdisk", limits("256M")))
    for role in ROLES:
        files = {}
        for i, line in enumerate(protective(role)):
            files.update(variant(role, f"v{i:02d}", lambda t, x=line: t.replace(MARK, "\0").replace(
                "\n" + x + "\n", "\n", 1).replace("\0", MARK) if t.count("\n" + x + "\n") == 1 else bad(x)))
        out["variants-" + role] = files
    return out


def bad(line):
    raise SystemExit("Ошибка комплекта: строка защиты не единственная: " + line)
