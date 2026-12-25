# К10: команды владельца

Все действия от root в `ATM-S0` и `ATM-S0-PEER` выполняет только владелец вручную (решение В4). Документ ничего не разрешает: команды выполняются после отдельного разрешения этапа 0А и соответствующих пунктов Р раздела 8 плана.

Команды рассчитаны на PowerShell и ни разу не выполнялись. Перед каждой изменяющей командой сверьте имя дистрибутива: только `ATM-S0` или `ATM-S0-PEER`. Не используйте `wsl.exe --shutdown` и `wsl.exe --update`: они затрагивают основную Ubuntu.

## И1. Папки и комплект (Р1)

```powershell
New-Item -ItemType Directory D:\atm-stage0a\image, D:\atm-stage0a\wsl, D:\atm-stage0a\evidence
Copy-Item -Recurse <папка репозитория>\ATM_STAGE_0A_KIT D:\atm-stage0a\kit
<PY> -I -B D:\atm-stage0a\kit\win\s0win.py manifest
```

Последняя команда только читает файлы и печатает SHA-256 описи. Он должен совпасть со значением, которое проверил Codex. При другом значении остановитесь.

Если комплект взят из Git, преобразование окончаний строк должно быть выключено (`core.autocrlf=false`), иначе хеши не совпадут.

`<PY>` – `python.exe` из `DEPENDENCIES.md`, полный путь.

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
cmd.exe /c "wsl.exe --distribution ATM-S0 --user root --exec tee /etc/wsl.conf < D:\atm-stage0a\kit\conf\wsl.conf"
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
tar.exe -cf D:\atm-stage0a\image\atm.tar -C D:\atm-stage0a\kit\atm .
wsl.exe --distribution ATM-S0 --user root --exec mkdir -p /opt/atm-s0/exe
cmd.exe /c "wsl.exe --distribution ATM-S0 --user root --exec tar -xf - -C /opt/atm-s0 --no-same-owner --no-same-permissions < D:\atm-stage0a\image\atm.tar"
cmd.exe /c "wsl.exe --distribution ATM-S0 --user root --exec tee /opt/atm-s0/exe/cmd.exe < C:\Windows\System32\cmd.exe > NUL"
wsl.exe --distribution ATM-S0 --user root --exec chmod -R u=rwX,go=rX /opt/atm-s0
wsl.exe --distribution ATM-S0 --user root --exec chmod 0755 /opt/atm-s0/exe/cmd.exe
```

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

Каждую команду с `--apply` сначала выполните без него и сверьте список с разрешением.

## Удерживающее окно

По умолчанию WSL останавливает простаивающий дистрибутив примерно через 15 секунд (`instanceIdleTimeout`) [Д], и сокеты служб исчезают. Держите отдельное окно открытым всё время проверок:

```powershell
wsl.exe --distribution ATM-S0 --user atm-orch --exec sleep infinity
```

После перезагрузки Windows или `--terminate ATM-S0` откройте его снова и повторите `S0ROOT units base start --apply`.

## Наборы служб

Включение: `S0ROOT units <набор> start --apply`. Выключение: `S0ROOT units <набор> stop --apply`. Набор `base` остаётся включённым, остальные включаются только на время проверки.

| Проверка | Включить дополнительно к `base` | Разрешение |
|---|---|---|
| 0.6 | `gates` | Р6 |
| 0.8 | `variants-claude` | Р6 |
| 0.10A | `variants-claude`, `variants-codex`, `variants-check` | Р6 |
| 0.11, 0.12 | `time` | Р5 |
| 0.14 | `limits` | Р5, Р12 |

После выключения выполните `S0ROOT verify`. Строка «Установленные варианты» должна показать «нет».

## Второй дистрибутив

Перед 0.3, 0.4, 0.7 и 0.10A в отдельном окне:

```powershell
cmd.exe /c "wsl.exe --distribution ATM-S0-PEER --user root --exec /usr/bin/python3 -I -B - < D:\atm-stage0a\kit\atm\s0peer.py"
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

## Брандмауэр: предложение, не разрешено (решение В7)

Правило **не создаётся**, пока владелец не примет отдельное решение. Без него проверка адреса Windows в 0.7 даёт «Неоднозначно», а не PASS.

| Поле | Значение |
|---|---|
| Имя | `ATM-S0-18080` |
| Направление, протокол, порт | входящее, TCP, 18080 |
| Программа | только `<PY>` |
| Локальный адрес | только адрес шлюза WSL |
| Удалённый адрес | только адрес `ATM-S0` |
| Срок | только на время 0.7 и 0.10A, не дольше одного дня |

```text
New-NetFirewallRule -DisplayName 'ATM-S0-18080' -Direction Inbound -Action Allow -Protocol TCP -LocalPort 18080 -Program '<PY>' -LocalAddress <шлюз WSL> -RemoteAddress <адрес ATM-S0>
```

Удаление и проверка (вторая команда не должна ничего найти):

```text
Remove-NetFirewallRule -DisplayName 'ATM-S0-18080'
Get-NetFirewallRule -DisplayName 'ATM-S0-18080'
```

Обе изменяющие команды требуют прав администратора. Адреса меняются после перезагрузки и определяются перед запросом разрешения.

**Важно.** Даже без этого правила Windows может показать окно брандмауэра, когда `<PY>` начнёт слушать порт. Любая кнопка в этом окне, включая «Отмена», способна создать постоянное правило для Python [?]. Поэтому комплект открывает слушатель только при наличии `P8` в `OWNER_GO.json`, и разрешать `P8` следует вместе с решением о правиле.

## Очистка (Р13, Р14)

Только после принятия отчёта (решение В8).

```powershell
<PY> -I -B D:\atm-stage0a\kit\win\s0win.py cleanup
<PY> -I -B D:\atm-stage0a\kit\win\s0win.py cleanup --apply
wsl.exe --list --verbose
wsl.exe --unregister ATM-S0
wsl.exe --unregister ATM-S0-PEER
wsl.exe --list --verbose
```

Первая команда только показывает список. **`--unregister` безвозвратно удаляет дистрибутив.** Перед каждой такой командой проверьте имя. В последнем списке основная Ubuntu должна остаться. Папки `kit` и `evidence` не удаляются. Папку `image` владелец удаляет вручную.
