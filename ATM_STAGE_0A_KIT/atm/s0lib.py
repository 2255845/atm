"""Общая часть комплекта К10: случаи, итог, запись, безопасные пути. Только стандартная библиотека."""
import hashlib
import json
import os

PASS, FAIL, AMBIGUOUS, NOT_IN_0A, INFO = "PASS", "FAIL", "AMBIGUOUS", "NOT_CHECKED_IN_0A", "INFO"


def sha(data):
    return hashlib.sha256(data if isinstance(data, bytes) else data.encode("utf-8")).hexdigest()


class Cases:
    """Список случаев. Итог PASS возможен, только если выполнены все объявленные случаи."""

    def __init__(self):
        self.items = {}

    def add(self, name, ok, detail=None):
        """ok: True - PASS, False - FAIL, None - неоднозначно. Повтор имени не улучшает прежний итог."""
        result = PASS if ok is True else FAIL if ok is False else AMBIGUOUS
        old = self.items.get(name)
        if old and {old["result"], result} != {result}:
            result = FAIL if FAIL in (old["result"], result) else AMBIGUOUS
        self.items[name] = {"result": result, "detail": detail}

    def skip_0b(self, name, detail):
        """Свойство относится к 0Б. Не считается PASS и не влияет на итог 0А."""
        self.items[name] = {"result": NOT_IN_0A, "detail": detail}

    def info(self, name, detail):
        """Наблюдение без критерия. На итог не влияет."""
        self.items[name] = {"result": INFO, "detail": detail}

    def merge(self, prefix, items):
        for name, item in items.items():
            if item["result"] in (NOT_IN_0A, INFO):
                self.items[prefix + name] = item
            else:
                self.add(prefix + name, {PASS: True, FAIL: False}.get(item["result"]), item["detail"])

    def verdict(self, expected):
        for name in expected:
            if name not in self.items:
                self.add(name, None, "случай не выполнен")
        results = [i["result"] for i in self.items.values() if i["result"] not in (NOT_IN_0A, INFO)]
        if FAIL in results:
            return FAIL
        return PASS if results and all(r == PASS for r in results) else AMBIGUOUS


def denied(cases, name, attempt):
    """Попытка обязана быть отклонена. attempt: {'reached': bool|None, 'why': str}."""
    reached = attempt["reached"]
    cases.add(name, None if reached is None else not reached, attempt["why"])


def inside(base, path):
    """Полный путь строго внутри base после раскрытия ссылок, иначе ошибка."""
    base_real, real = os.path.realpath(base), os.path.realpath(path)
    if real == base_real or os.path.commonpath([base_real, real]) != base_real:
        raise SystemExit("Отказ: путь вне тестовой папки")
    return real


def dump(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, indent=1)


def write_new(path, text):
    """Прежний результат не перезаписывается."""
    with open(path, "x", encoding="utf-8", newline="\n") as f:
        f.write(text)
        f.flush()
        os.fsync(f.fileno())
