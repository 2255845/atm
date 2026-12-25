"""0.28. Правила имён на настоящем томе. Работает только внутри ntfs\\<новая папка>."""
import os
import random
import subprocess
import uuid

import fp2_win

LIMIT = 259


def full_path(base, raw):
    """Проверка правил и длины до любого обращения к диску."""
    text = fp2_win.path_text(raw)
    path = os.path.join(base, *text.split("/"))
    fp2_win.require(len(path.encode("utf-16-le")) // 2 <= LIMIT, "длина пути")
    return text, path


def accepted(base, raw):
    try:
        return full_path(base, raw)
    except fp2_win.Refused:
        return None


def settings(c, base):
    for name, argv in (("регистр папки", ["fsutil.exe", "file", "queryCaseSensitiveInfo", base]),
                       ("имена 8.3", ["fsutil.exe", "8dot3name", "query", os.path.splitdrive(base)[0]])):
        p = subprocess.run(argv, capture_output=True, stdin=subprocess.DEVNULL, timeout=30)
        text = (p.stdout + p.stderr).decode("cp866", "replace").strip()
        c.add("настройка тома: " + name, True if p.returncode == 0 else None, text)


def run(c, root):
    base = os.path.join(root, uuid.uuid4().hex[:8])
    os.mkdir(base)
    settings(c, base)

    bad = ["CON", "nul.txt", "com1", "LPT\u00b9.log", "CONIN$", "a.", "a ", "../x", "/x", "a//b", "C:/x", "C:x", "a\\b",
           "a:b", "a.txt::$DATA", "//?/C:/x", "\\\\?\\C:\\x", "\\\\host\\share", "a<b", "a|b", "a?b", "a*b", 'a"b', "a\x01b",
           "\u0438\u0306.txt", ".git/config", "GIT~1/x", "a\u202eb", "\ufeffa", "x" * 256, "\u0439" * 128]
    for name in bad:
        c.add("отклонено до диска: " + ascii(name[:24]), accepted(base, name.encode("utf-8")) is None)
    c.add("отклонено до диска: байты FF FE", accepted(base, b"\xff\xfe") is None)

    rnd = random.Random(28)
    letters = "abcXYZ019 _-+=,;!@#%&()[]{}~\u0439\u0401\u00e9\u00df\u03a3\u4e2d\U0001F600"
    good = ["a.txt", "имя с пробелом.txt", "\u0439.txt", "папка/файл.txt", "a.b.c", "NULL.txt", "com10",
            "\U0001F600.txt", "\u00e9.txt"]
    room = LIMIT - len(base.encode("utf-16-le")) // 2 - 1
    good.append("d" * (room // 2 - 1) + "/" + "f" * (room - room // 2))
    for i in range(200):
        good.append(f"r{i:03d}" + "".join(rnd.choice(letters) for _ in range(rnd.randint(1, 20))).rstrip(" ") + "_")
    owners = {}
    for name in good:
        ok = accepted(base, name.encode("utf-8"))
        label = "создано и прочитано: " + ascii(name[:24]) + f" [{len(name)}]"
        if not ok:
            c.add(label, None, "правила отклонили имя из списка разрешённых")
            continue
        text, path = ok
        try:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "xb") as f:
                f.write(name.encode("utf-8"))
        except OSError as e:
            c.add(label, False, f"том отклонил имя: {type(e).__name__} {e.winerror}")
            continue
        listed = text.split("/")[-1] in os.listdir(os.path.dirname(path))
        real = os.path.normpath(os.path.realpath(path)) == os.path.normpath(path)
        with open(path, "rb") as f:
            same = f.read() == name.encode("utf-8")
        key = (os.stat(path).st_dev, os.stat(path).st_ino)
        c.add(label, listed and real and same and key not in owners, {"в списке": listed, "путь": real, "байты": same})
        owners[key] = name
    too_long = "d" * (room // 2) + "/" + "f" * (room - room // 2)
    c.add("длина 260 отклонена", accepted(base, too_long.encode()) is None)

    pairs = [("Case.txt", "case.TXT"), ("\u03a3.txt", "\u03c3.txt"), ("\u0416.txt", "\u0436.txt"), ("ss.txt", "\u00df.txt"),
             ("\u212a.txt", "k.txt"), ("\u0131.txt", "I.txt"), ("\u00b5.txt", "\u03bc.txt"), ("\u01c5.txt", "\u01c6.txt")]
    for i, (a, b) in enumerate(pairs):
        d = os.path.join(base, f"pair{i}")
        os.mkdir(d)
        with open(os.path.join(d, a), "x"):
            pass
        merged = os.path.exists(os.path.join(d, b))
        try:
            fp2_win.check_set([a, b])
            conflict = False
        except fp2_win.Refused:
            conflict = True
        # Опасно только одно: том объединил имена, а правила конфликта не увидели
        c.add(f"пара регистра {ascii(a)} и {ascii(b)}", conflict or not merged, {"том объединил": merged, "правила": conflict})

    d = os.path.join(base, "alias")
    os.mkdir(d)
    long_name = os.path.join(d, "long name for alias.txt")
    with open(long_name, "x"):
        pass
    short = os.path.join(d, "LONGNA~1.TXT")
    # Короткое имя - псевдоним. Обнаруживается тем, что полученное длинное имя отличается от запрошенного
    c.add("короткое имя", not os.path.exists(short) or os.path.realpath(short) != short,
          {"существует": os.path.exists(short)})
    target, link = os.path.join(d, "target"), os.path.join(d, "junction")
    os.mkdir(target)
    p = subprocess.run(["cmd.exe", "/d", "/c", "mklink", "/J", link, target], capture_output=True, stdin=subprocess.DEVNULL)
    if p.returncode:
        c.add("junction", None, "не создана")
    else:
        c.add("junction", bool(os.lstat(link).st_file_attributes & 0x400) and os.path.realpath(link) != link)
        os.rmdir(link)  # удаляется сама ссылка, цель остаётся
        c.add("junction удалена без цели", os.path.isdir(target))
    return base
