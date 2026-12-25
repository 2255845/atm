"""ATM-FP-2, реализация стороны ATM. Написана отдельно от win/fp2_win.py: классы и поток байтов."""
import bisect
import hashlib
import json
import os
import unicodedata


class Rejected(Exception):
    pass


with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "unicode15.json"), encoding="utf-8") as _f:
    _RANGES = json.load(_f)["ranges"]
_STARTS = [a for a, _ in _RANGES]
REASONS = {"HIDDEN_ENV", "HIDDEN_KEY", "HIDDEN_CONTAINER", "HIDDEN_UNKNOWN", "HIDDEN_POLICY", "IGNORED_NEW"}
RESERVED = {"con", "prn", "aux", "nul", "conin$", "conout$"} | {
    p + d for p in ("com", "lpt") for d in "123456789\u00b9\u00b2\u00b3"}


def check_char(c):
    n = ord(c)
    if n < 0x20 or n == 0x7F or c in '<>:"\\|?*':
        raise Rejected("запрещённый символ")
    if 0x200B <= n <= 0x200F or 0x202A <= n <= 0x202E or 0x2060 <= n <= 0x206F or n == 0xFEFF:
        raise Rejected("невидимый символ")
    i = bisect.bisect_right(_STARTS, n) - 1
    if i < 0 or n > _RANGES[i][1] or 0xFDD0 <= n <= 0xFDEF or n & 0xFFFE == 0xFFFE:
        raise Rejected("символ не назначен в Unicode 15.0")


class Path:
    def __init__(self, raw):
        self.raw = raw
        try:
            self.text = raw.decode("utf-8", "strict")
        except UnicodeDecodeError:
            raise Rejected("не UTF-8")
        if not self.text:
            raise Rejected("пустой путь")
        for c in self.text:
            check_char(c)
        if unicodedata.normalize("NFC", self.text) != self.text:
            raise Rejected("не NFC")
        self.parts = self.text.split("/")
        for p in self.parts:
            self.check_part(p)

    @staticmethod
    def check_part(p):
        if p in ("", ".", ".."):
            raise Rejected("недопустимая часть пути")
        if p[-1] in ". ":
            raise Rejected("точка или пробел в конце")
        low = p.lower()
        if low.partition(".")[0].rstrip(" ") in RESERVED:
            raise Rejected("зарезервированное имя")
        if low == ".git" or (low.startswith("git~") and low[4:].isdigit()):
            raise Rejected("служебный каталог Git")
        if len(p.encode("utf-8")) > 255 or len(p.encode("utf-16-le")) > 510:
            raise Rejected("длинное имя")


class Record:
    def __init__(self, path, mode, size, sha256, oid, reason=None):
        self.path, self.mode, self.size, self.sha256, self.oid, self.reason = Path(path), mode, size, sha256, oid, reason

    def line(self):
        head = b"E " + self.reason.encode("ascii") if self.reason else b"F"
        fields = [self.mode, str(self.size), self.sha256, self.oid, f"{len(self.path.raw)}:"]
        return head + b" " + " ".join(fields).encode("ascii") + self.path.raw + b"\n"


class Snapshot:
    def __init__(self, fmt):
        if fmt not in ("sha1", "sha256"):
            raise Rejected("формат объектов")
        self.fmt, self.hex, self.files, self.hidden = fmt, 40 if fmt == "sha1" else 64, [], []

    def oid(self, content):
        h = hashlib.new(self.fmt)
        h.update(b"blob %d\0" % len(content))
        h.update(content)
        return h.hexdigest()

    def add(self, path, mode, size, sha256, oid, reason=None, content=None):
        if mode not in ("100644", "100755"):
            raise Rejected("режим")
        for value, length in ((sha256, 64), (oid, self.hex)):
            if len(value) != length or value.strip("0123456789abcdef"):
                raise Rejected("хеш")
        if type(size) is not int or size < 0:
            raise Rejected("размер")
        if reason is not None and reason not in REASONS:
            raise Rejected("причина")
        if content is not None and (len(content) != size or hashlib.sha256(content).hexdigest() != sha256
                                    or self.oid(content) != oid):
            raise Rejected("содержимое не соответствует записи")
        (self.hidden if reason else self.files).append(Record(path, mode, size, sha256, oid, reason))

    def check_names(self):
        seen, dirs, leaves = {}, set(), set()
        for r in self.files + self.hidden:
            if r.path.text in leaves:
                raise Rejected("повтор пути")
            leaves.add(r.path.text)
            for i in range(1, len(r.path.parts) + 1):
                prefix = "/".join(r.path.parts[:i])
                if i < len(r.path.parts):
                    dirs.add(prefix)
                for key in (("fold", prefix.casefold()), ("upper", prefix.upper())):
                    if seen.setdefault(key, prefix) != prefix:
                        raise Rejected("конфликт регистра")
        if dirs & leaves:
            raise Rejected("файл и каталог с одним именем")

    def exclusions(self):
        out = bytearray(f"ATM-EX-2\nobject-format {self.fmt}\ncount {len(self.hidden)}\n".encode("ascii"))
        for r in sorted(self.hidden, key=lambda x: x.path.raw):
            out += r.line()
        return hashlib.sha256(out).hexdigest()

    def fingerprint(self):
        self.check_names()
        h = hashlib.sha256()
        h.update(f"ATM-FP-2\nobject-format {self.fmt}\nfiles {len(self.files)}\nexcluded {self.exclusions()}\n".encode())
        for r in sorted(self.files, key=lambda x: x.path.raw):
            h.update(r.line())
        return h.hexdigest()

    def tree(self):
        """Корневое дерево Git из всех записей, включая скрытые."""
        root = {}
        for r in self.files + self.hidden:
            node, parts = root, r.path.raw.split(b"/")
            for p in parts[:-1]:
                node = node.setdefault(p, {})
            node[parts[-1]] = r
        return self._tree(root).hex()

    def _tree(self, node):
        body = b""
        for name in sorted(node, key=lambda n: n + b"/" if isinstance(node[n], dict) else n):
            item = node[name]
            if isinstance(item, dict):
                body += b"40000 " + name + b"\0" + self._tree(item)
            else:
                body += item.mode.encode() + b" " + name + b"\0" + bytes.fromhex(item.oid)
        h = hashlib.new(self.fmt)
        h.update(b"tree %d\0" % len(body) + body)
        return h.digest()


def build(entry):
    """Вектор: {'format', 'items': [{'path_hex','mode','content_hex','reason','oid'?}]}."""
    snap = Snapshot(entry["format"])
    for it in entry["items"]:
        content = bytes.fromhex(it["content_hex"])
        snap.add(bytes.fromhex(it["path_hex"]), it["mode"], len(content), hashlib.sha256(content).hexdigest(),
                 it.get("oid") or snap.oid(content), it.get("reason"), content)
    return snap


def evaluate(entry):
    try:
        snap = build(entry)
        value = snap.fingerprint()
        return snap.exclusions() if entry.get("want") == "ex2" else value
    except Rejected as e:
        return "REJECTED: " + str(e)
