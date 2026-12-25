"""ATM-FP-2, реализация стороны Windows. Написана отдельно от atm/fp2_atm.py: функции и готовые строки байтов."""
import hashlib
import json
import re
import unicodedata
from pathlib import Path

DATA = json.loads((Path(__file__).resolve().parent.parent / "atm" / "unicode15.json").read_text(encoding="utf-8"))
ASSIGNED = re.compile("[" + "".join(f"\\U{a:08x}-\\U{b:08x}" for a, b in DATA["ranges"]) + "]*")
NONCHAR = re.compile("[\ufdd0-\ufdef" + "".join(chr(p * 0x10000 + e) for p in range(17) for e in (0xFFFE, 0xFFFF)) + "]")
FORBIDDEN = re.compile("[\x00-\x1f\x7f<>:\"\\\\|?*\u200b-\u200f\u202a-\u202e\u2060-\u206f\ufeff]")
DEVICE = re.compile("(con|prn|aux|nul|com[1-9\u00b9\u00b2\u00b3]|lpt[1-9\u00b9\u00b2\u00b3]|conin\\$|conout\\$) *(\\..*)?", re.I | re.S)
GITDIR = re.compile(r"\.git|git~[0-9]+", re.I)
WHY = ("HIDDEN_ENV", "HIDDEN_KEY", "HIDDEN_CONTAINER", "HIDDEN_UNKNOWN", "HIDDEN_POLICY", "IGNORED_NEW")


class Refused(ValueError):
    pass


def require(ok, why):
    if not ok:
        raise Refused(why)


def path_text(raw):
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as e:
        raise Refused("не UTF-8") from e
    require(not FORBIDDEN.search(text), "запрещённый символ")
    require(ASSIGNED.fullmatch(text) and not NONCHAR.search(text), "символ не назначен в Unicode 15.0")
    require(unicodedata.is_normalized("NFC", text), "не NFC")
    for part in text.split("/"):
        require(part not in ("", ".", "..") and not part.endswith((".", " ")), "недопустимая часть пути")
        require(not DEVICE.fullmatch(part), "зарезервированное имя")
        require(not GITDIR.fullmatch(part), "служебный каталог Git")
        require(len(part.encode()) <= 255 and len(part.encode("utf-16-le")) // 2 <= 255, "длинное имя")
    return text


def check_set(paths):
    require(len(set(paths)) == len(paths), "повтор пути")
    folders = {"/".join(p.split("/")[:i]) for p in paths for i in range(1, p.count("/") + 1)}
    require(not folders & set(paths), "файл и каталог с одним именем")
    for key in (str.casefold, str.upper):
        every = folders | set(paths)
        require(len({key(x) for x in every}) == len(every), "конфликт регистра")


def git_id(fmt, kind, data):
    return hashlib.new(fmt, f"{kind} {len(data)}\0".encode() + data).hexdigest()


def record(fmt, raw, mode, data, reason=None, oid=None):
    require(fmt in ("sha1", "sha256"), "формат объектов")
    require(mode in ("100644", "100755"), "режим")
    require(reason is None or reason in WHY, "причина")
    path_text(raw)
    real = git_id(fmt, "blob", data)
    require(oid in (None, real), "идентификатор не соответствует содержимому")
    return {"path": raw, "mode": mode, "size": len(data), "sha256": hashlib.sha256(data).hexdigest(), "oid": real,
            "reason": reason}


def row(r):
    kind = f"E {r['reason']}" if r["reason"] else "F"
    return f"{kind} {r['mode']} {r['size']} {r['sha256']} {r['oid']} {len(r['path'])}:".encode() + r["path"] + b"\n"


def listing(records):
    return b"".join(row(r) for r in sorted(records, key=lambda r: r["path"]))


def exclusion_hash(fmt, hidden):
    return hashlib.sha256(f"ATM-EX-2\nobject-format {fmt}\ncount {len(hidden)}\n".encode() + listing(hidden)).hexdigest()


def fingerprint(fmt, records):
    check_set([path_text(r["path"]) for r in records])
    hidden = [r for r in records if r["reason"]]
    files = [r for r in records if not r["reason"]]
    head = f"ATM-FP-2\nobject-format {fmt}\nfiles {len(files)}\nexcluded {exclusion_hash(fmt, hidden)}\n".encode()
    return hashlib.sha256(head + listing(files)).hexdigest()


def full(records):
    return [dict(r, reason=None) for r in records]


def tree_id(fmt, records, prefix=b""):
    entries, folders = [], {}
    for r in records:
        rest = r["path"][len(prefix):]
        name, slash, _ = rest.partition(b"/")
        if slash:
            folders.setdefault(name, []).append(r)
        else:
            entries.append((name, r["mode"].encode() + b" " + name + b"\0" + bytes.fromhex(r["oid"])))
    for name, inner in folders.items():
        entries.append((name + b"/", b"40000 " + name + b"\0" + bytes.fromhex(tree_id(fmt, inner, prefix + name + b"/"))))
    return git_id(fmt, "tree", b"".join(e for _, e in sorted(entries)))


def evaluate(entry):
    try:
        fmt = entry["format"]
        rows = [record(fmt, bytes.fromhex(i["path_hex"]), i["mode"], bytes.fromhex(i["content_hex"]), i.get("reason"),
                       i.get("oid")) for i in entry["items"]]
        value = fingerprint(fmt, rows)
        return exclusion_hash(fmt, [r for r in rows if r["reason"]]) if entry.get("want") == "ex2" else value
    except Refused as e:
        return "REJECTED: " + str(e)
