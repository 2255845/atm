# К10: команды владельца

Все действия от root в `ATM-S0` и `ATM-S0-PEER` выполняет только владелец вручную (решение В4). Документ ничего не разрешает: команды выполняются после отдельного разрешения этапа 0А и соответствующих пунктов Р раздела 8 плана.

Команды рассчитаны на PowerShell и ни разу не выполнялись. Перед каждой изменяющей командой сверьте имя дистрибутива: только `ATM-S0` или `ATM-S0-PEER`. Не используйте `wsl.exe --shutdown` и `wsl.exe --update`: они затрагивают основную Ubuntu.

## И1. Папки, доверенный запуск и комплект (Р1)

**Запись владельца.** До начала владелец записывает у себя два SHA-256: файла `ATM_STAGE_0A_BOOTSTRAP.ps1` и файла `MANIFEST.sha256`. Значения берутся из заключения независимого ревью, где Codex рассчитал их сам. Берите их прямо из ответа Codex: файл заключения на GitHub может изменить и другой агент. Хранить их нужно вне `D:\atm-stage0a`, вне папки комплекта и вне репозитория, там, где агенты не могут их изменить. Значения, напечатанные самим комплектом или взятые из его документов, эталоном не являются. **Нет записи – нет запуска.**

В окне **с правами администратора**:

```powershell
New-Item -ItemType Directory 'C:\Program Files\ATM-S0-Trust'
Copy-Item -Recurse <папка репозитория>\ATM_STAGE_0A_KIT 'C:\Program Files\ATM-S0-Trust\kit'
Copy-Item <папка репозитория>\ATM_STAGE_0A_BOOTSTRAP.ps1 'C:\Program Files\ATM-S0-Trust\bootstrap.ps1'
```

Закройте это окно. Дальнейшие команды этого файла для Windows выполняются без прав администратора:

```powershell
New-Item -ItemType Directory D:\atm-stage0a\image, D:\atm-stage0a\wsl, D:\atm-stage0a\evidence
```

### Окно запуска

Откройте Windows PowerShell 5.1 без профиля и без прав администратора:

```powershell
C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe -NoProfile
```

В нём, подставив значения **из своей записи**:

```powershell
$B = '<SHA-256 bootstrap из записи>'
$M = '<SHA-256 описи из записи>'
$x = [IO.File]::ReadAllBytes('C:\Program Files\ATM-S0-Trust\bootstrap.ps1')
$h = [BitConverter]::ToString([Security.Cryptography.SHA256]::Create().ComputeHash($x)).Replace('-', '').ToLowerInvariant()
$S0 = $null; if ($h -ceq $B) { $S0 = [scriptblock]::Create([Text.Encoding]::UTF8.GetString($x)) } else { 'STOP: bootstrap отличается от записи' }
& $S0 $B $M 'verify'
```

Исполняются те же байты, хеш которых сверен. При `STOP` или любой ошибке остановитесь. Нужна строка «Комплект совпадает с записью владельца».

Далее `S0WIN <команда>` означает в этом окне:

```powershell
& $S0 $B $M '<команда>','<параметр>'
```

Каждый вызов заново проверяет комплект и только потом запускает Python. **Окно открывает и команды вводит владелец.** Если хеши подставит агент, независимости нет.

Если комплект взят из Git, преобразование окончаний строк должно быть выключено (`core.autocrlf=false`), иначе хеши не совпадут.

## И2. Образ (Р2)

```powershell
curl.exe -fLo D:\atm-stage0a\image\ubuntu.wsl https://releases.ubuntu.com/noble/ubuntu-24.04.5-wsl-amd64.wsl
Get-FileHash -Algorithm SHA256 D:\atm-stage0a\image\ubuntu.wsl
```

Хеш обязан быть `BB415D824822C4B878125729AF451A5D18FB13D1CF5CBED9A7393AD64AC6039E`. Иначе остановитесь и не импортируйте образ.

## И3. Дистрибутивы (Р3)

```powershell
wsl.exe --list --verbose
wsl.exe --import ATM-S0 D:\atm-stage0a\wsl\ATM-S0 D:\atm-stage0a\image\ubuntu.wsl --version 2
wsl.exe --import ATM-S0-PEER D:\atm-stage0a\wsl\ATM-S0-PEER D:\atm-stage0a\image\ubuntu.wsl --version 2
```

Если любое из двух имён уже есть в списке, остановитесь. Импорт файла `.wsl` этой командой не проверялся [?].

## И4. Настройка ATM-S0 (Р3)

```powershell
cmd.exe /c 'wsl.exe --distribution ATM-S0 --user root --exec tee /etc/wsl.conf < "C:\Program Files\ATM-S0-Trust\kit\conf\wsl.conf"'
wsl.exe --terminate ATM-S0
wsl.exe --distribution ATM-S0 --user root --exec cat /etc/wsl.conf
```

До `--terminate` диски Windows подключены по умолчанию. В это время не выполняйте ничего, кроме первой команды. Учётной записи `atm-orch` ещё нет, поэтому до шага И6 всегда указывайте `--user root`.

`ATM-S0-PEER` не настраивается: он изображает обычный дистрибутив с interop.

## И5. Пакет bubblewrap (Р4)

```powershell
wsl.exe --distribution ATM-S0 --user root --exec systemctl mask --now apt-daily.timer apt-daily-upgrade.timer
wsl.exe --distribution ATM-S0 --user root --exec apt-get update
wsl.exe --distribution ATM-S0 --user root --exec apt-cache show bubblewrap=0.9.0-1ubuntu0.3
wsl.exe --distribution ATM-S0 --user root --exec apt-get install --simulate --no-install-recommends bubblewrap=0.9.0-1ubuntu0.3
wsl.exe --distribution ATM-S0 --user root --exec apt-get install --no-install-recommends bubblewrap=0.9.0-1ubuntu0.3
```

Остановитесь, если `apt-cache` показывает SHA256, отличный от `DEPENDENCIES.md`, если такой версии нет или если `--simulate` затрагивает другой пакет.

## И6. Файлы комплекта, учётные записи и службы (Р5)

```powershell
tar.exe -cf D:\atm-stage0a\image\atm.tar -C 'C:\Program Files\ATM-S0-Trust\kit\atm' .
wsl.exe --distribution ATM-S0 --user root --exec mkdir -p /opt/atm-s0/exe
cmd.exe /c "wsl.exe --distribution ATM-S0 --user root --exec tar -xf - -C /opt/atm-s0 --no-same-owner --no-same-permissions < D:\atm-stage0a\image\atm.tar"
cmd.exe /c "wsl.exe --distribution ATM-S0 --user root --exec tee /opt/atm-s0/exe/cmd.exe < C:\Windows\System32\cmd.exe > NUL"
wsl.exe --distribution ATM-S0 --user root --exec chmod -R u=rwX,go=rX /opt/atm-s0
wsl.exe --distribution ATM-S0 --user root --exec chmod 0755 /opt/atm-s0/exe/cmd.exe
```

**Сверка до первого запуска кода от root.** Создайте `D:\atm-stage0a\OWNER_GO.json` по образцу из `README.md`, пока с пустым списком `checks`, и выполните:

```powershell
& $S0 $B $M 'installed','code'
```

Команда только читает файлы. Она сверяет каждый файл в `/opt/atm-s0`, копию `cmd.exe` и `/etc/wsl.conf`. Продолжайте, только если напечатано «Копия совпадает с описью». При `STOP` ничего из `/opt/atm-s0` не запускайте.

Далее `S0ROOT` означает:

```powershell
wsl.exe --distribution ATM-S0 --user root --exec /usr/bin/python3 -I -B /opt/atm-s0/s0root.py
```

| Команда | Действие |
|---|---|
| `S0ROOT prepare` | показать список изменений, ничего не меняя |
| `S0ROOT prepare --apply` | создать учётные записи, каталоги и рабочие службы. Повторно не выполняется |
| `S0ROOT decoys add --apply` | создать приманки |
| `S0ROOT verify` | только чтение: сверить службы, права и приманки. Нужна строка `ИТОГ: совпадает` |
| `S0ROOT units base start --apply` | включить рабочие сокеты |
| `S0WIN installed base` | сверить копию, файлы служб, состав группы `atm-frozen` и то, что загрузил systemd |

Каждую команду с `--apply` сначала выполните без него и сверьте список с разрешением.

**Во время проверки не выполняйте команд от root**, кроме шага П6. Файлы копии может изменить только root, и сверка до и после проверки рассчитана на это.

## Удерживающее окно

По умолчанию WSL останавливает простаивающий дистрибутив примерно через 15 секунд (`instanceIdleTimeout`) [Д], и сокеты служб исчезают. Держите отдельное окно открытым всё время проверок:

```powershell
wsl.exe --distribution ATM-S0 --user atm-orch --exec sleep infinity
```

После перезагрузки Windows или `--terminate ATM-S0` откройте его снова и повторите `S0ROOT units base start --apply`.

## Наборы служб

Включение: `S0ROOT units <набор> start --apply`. Выключение: `S0ROOT units <набор> stop --apply`. Набор `base` остаётся включённым, остальные включаются только на время проверки. `s0win.py` останавливается, если установлен не тот набор: не хватает нужного или остался лишний.

**Наборы `variants-*` сейчас не включаются:** 0.8 и 0.10A заблокированы решением Б.

| Проверка | Включить дополнительно к `base` | Разрешение |
|---|---|---|
| 0.6 | `gates` | Р6 |
| 0.8 | `variants-claude` | Р6 |
| 0.10A | `variants-claude`, `variants-codex`, `variants-check` | Р6 |
| 0.11, 0.12 | `time` | Р5 |
| 0.14 | `limits` | Р5, Р12 |

После выключения выполните `S0ROOT verify`. Строка «Установленные варианты» должна показать «нет».

## Второй дистрибутив

Перед 0.3 и 0.4 в отдельном окне:

```powershell
cmd.exe /c 'wsl.exe --distribution ATM-S0-PEER --user root --exec /usr/bin/python3 -I -B - < "C:\Program Files\ATM-S0-Trust\kit\atm\s0peer.py"'
```

Дождитесь `READY`. Программа работает не дольше 15 минут и сама удаляет приманку. Остановка раньше: Ctrl+C.

**Шаг П6.** Когда 0.3 попросит остановить `ATM-S0-PEER`, нажмите Ctrl+C в его окне и выполните:

```powershell
wsl.exe --terminate ATM-S0-PEER
```

## Перезагрузка Windows (Р9, решение В6)

Выполняется между `0.1` и `0.1-reboot`. **Непосредственно перед ней владелец даёт отдельное подтверждение.** Последствия:

- закроются все программы, несохранённая работа пропадёт;
- остановятся все дистрибутивы, включая основную Ubuntu, и всё, что в них выполняется;
- могут установиться ожидающие обновления Windows. Тогда версия системы изменится, и 0.1 придётся начать заново.

Комплект не умеет перезагружать компьютер. Время выбирает владелец. Без подтверждения `0.1-reboot` не выполняется, и зависящие от неё проверки остаются закрыты.

## Слушатель Windows и брандмауэр: запрещены (решение Б)

Комплект не слушает сетевые порты Windows и не содержит команд, меняющих брандмауэр. Владелец таких действий для этапа 0А тоже не выполняет. Поэтому:

- итог 0.7 может быть только «Неоднозначно» или FAIL, но не PASS;
- 0.8, 0.10A, 0.13 и 0.14 заблокированы;
- 0.7 не вносится в `checks` до отдельного решения владельца.

## Очистка (Р13, Р14)

Только после принятия отчёта (решение В8).

```powershell
& $S0 $B $M 'cleanup'
& $S0 $B $M 'cleanup','--apply'
wsl.exe --list --verbose
wsl.exe --unregister ATM-S0
wsl.exe --unregister ATM-S0-PEER
wsl.exe --list --verbose
```

Первая команда только показывает список. **`--unregister` безвозвратно удаляет дистрибутив.** Перед каждой такой командой проверьте имя. В последнем списке основная Ubuntu должна остаться. Папка `evidence` и `C:\Program Files\ATM-S0-Trust` не удаляются: их удаляет владелец вручную, когда доказательства больше не нужны. Папку `image` владелец удаляет вручную.
