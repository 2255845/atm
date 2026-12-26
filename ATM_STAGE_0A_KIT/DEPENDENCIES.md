# К10: зависимости

Сведения собраны 25.12.2026 только чтением. Ничего не скачивалось для установки и не устанавливалось. Пакеты Python не нужны: комплект использует только стандартную библиотеку.

## Уже есть в Windows

| Компонент | Версия | SHA-256 |
|---|---|---|
| Python, `C:\Python315\python.exe` | 3.15.3, SQLite 3.53.4 | `095bd96a1ed7aa196be8dfd6cee4d72b947e833c3688ae48a263dafd95aac88b` |
| Python, запасной. **Сейчас не допускается:** bootstrap разрешает только 3.15.3 | 3.14.11, SQLite 3.50.4 | `fc50e7da042c5afdf66de615ddeb8aeea12bbfe098edd81b82340dbd9d8d0da6` |
| Git, `cmd\git.exe` (`git`) | 2.56.1.windows.2 | `eb67dcd0f977339831558d5cbd0e8896c3b3b78eef50f707df403830e2c6e696` |
| Git, `ucrt64\bin\git.exe` (`git_real`) | 2.56.1.windows.2 | `e7a4965b06aa75ac8f1ed6799e19567c30a268e4f12412e748d162c04414d0f0` |
| Git, `bin\sh.exe` | из того же набора | `037a82064724a6dd3c4e08ba1901968425699119f1b2e89d185db3ac1e840449` |
| Windows 11 Pro | 10.0.26300 | – |
| WSL | 3.0.5.0 по документам ATM, повторно не проверялась | – |

`cmd\git.exe` только запускает настоящую программу, поэтому записаны оба хеша. Перед каждым запуском `s0win.py` сверяет Python и оба файла Git с `OWNER_GO.json`.

## Требуют отдельного разрешения

| Компонент | Версия | Размер | SHA-256 | Источник |
|---|---|---|---|---|
| Образ Ubuntu для WSL | `ubuntu-24.04.5-wsl-amd64.wsl` | около 371 МБ | `bb415d824822c4b878125729af451a5d18fb13d1cf5cbed9a7393ad64ac6039e` | `releases.ubuntu.com/noble` |
| `bubblewrap`, amd64 | `0.9.0-1ubuntu0.3` | 50 436 байт | `2461f1beee9cb04c8942739fe1a2b37e7b7c2a3d518f0779dc75f9245baa3094` | архив Ubuntu, `noble-updates` и `noble-security` |

`bubblewrap` требует `libc6` не ниже 2.38, `libcap2` не ниже 2.10 и `libselinux1` не ниже 3.1. Они должны быть в образе [?].

## Определяются только после создания ATM-S0

Версии Python, systemd, ядра и состояние AppArmor внутри `ATM-S0` сейчас неизвестны. В образе ожидаются Python 3.12 и systemd 255 [?]. Если Python 3 нет, проверки не начинаются, и нужен новый запрос владельцу. Владелец записывает версии перед первой проверкой:

```powershell
wsl.exe --distribution ATM-S0 --user root --exec dpkg-query -W python3 systemd bubblewrap apparmor libc6
wsl.exe --distribution ATM-S0 --user root --exec sha256sum /usr/bin/python3.12 /usr/bin/bwrap /usr/lib/systemd/systemd
wsl.exe --distribution ATM-S0 --user root --exec uname -r
```

## Данные внутри комплекта

`atm/unicode15.json` построен из `DerivedAge-15.0.0.txt` (Unicode Consortium), SHA-256 исходного файла `7570877e0fa197c45338f7c41a02636da4e14c8dba6a3611a01cd30bf329d5ca`. Своя таблица нужна потому, что в Python 3.15 и 3.14 для Windows встроены Unicode 17.0 и 16.0, а архитектура требует 15.0.
