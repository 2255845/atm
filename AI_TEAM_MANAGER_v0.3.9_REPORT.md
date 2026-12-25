# AI Team Manager v0.3.9: отчёт владельцу

Дата: 25.12.2026. Подготовил Claude Code. Комплект v0.3.9 **предложен, не утверждён**. Отчёт не разрешает этап 0 или реализацию.

## А. Инвентаризация

Папка `D:\gh\projects\_AI_TEAM\` не является Git-репозиторием, поэтому проверялись файлы на диске. Таблица описывает состояние до начала работы; хеши относятся к исходным файлам. Имена в столбце ссылок сокращены.

| Файл | Версия | Статус | Назначение | На него ссылаются | Доступен | Нужен в v0.3.9 | SHA-256 до работы |
|---|---|---|---|---|---|---|---|
| `AI_TEAM_MANAGER_ARCHITECTURE_v0.3.7.md` | 0.3.7 | утверждена, действует | архитектура | SECTION_STATUS, v0.3.2_OPEN_QUESTIONS, v0.3.7_CHANGELOG, ATM_DOCUMENT_REGISTER, ATM_STARTUP_CHECKLIST | да | да, без изменений | `8454df2692f8e4bd59a0cba9e4171e45887a3fcdc1763641edb4f6a2c40b4608` |
| `AI_TEAM_MANAGER_ARCHITECTURE_v0.3.8.md` | 0.3.8 | не утверждалась | исходная редакция | SECTION_STATUS, v0.3.2_OPEN_QUESTIONS, ATM_DOCUMENT_REGISTER, ATM_STARTUP_CHECKLIST | да | для сравнения, без изменений | `170195ab4cb8b2361bfc39b0cc4fbd15459045e226f4cd30728c6026128cd794` |
| `AI_TEAM_MANAGER_SECTION_STATUS.md` | – | рабочий | статусы разделов | ARCHITECTURE_v0.3.7, ARCHITECTURE_v0.3.8, v0.3.2_OPEN_QUESTIONS, v0.3.3_CHANGELOG, v0.3.4_CHANGELOG, v0.3.5_CHANGELOG, v0.3.8_CHANGELOG, ATM_DOCUMENT_REGISTER | да | да, обновлён | `11abbf052e2b23f1d83afa2534789533622af3a8ab3cb976b9116e09b61333c8` |
| `AI_TEAM_MANAGER_v0.3.2_CHANGELOG.md` | 0.3.2 | исторический | история изменений | ARCHITECTURE_v0.3.7, ARCHITECTURE_v0.3.8 | да | только как история | `825d872ea919258172ca97609e8363324fc583c035e73a94bdfec7a6f4efc589` |
| `AI_TEAM_MANAGER_v0.3.2_OPEN_QUESTIONS.md` | – | рабочий | вопросы владельцу | ARCHITECTURE_v0.3.7, ARCHITECTURE_v0.3.8, v0.3.2_CHANGELOG, v0.3.8_CHANGELOG, ATM_DOCUMENT_REGISTER | да | да, обновлён | `ff88f3a6f6dfecdfdc53c0ed89e6217ddc0918f0a714f6fb65a0bac10b726ecb` |
| `AI_TEAM_MANAGER_v0.3.3_CHANGELOG.md` | 0.3.3 | исторический | история изменений | ARCHITECTURE_v0.3.7, ARCHITECTURE_v0.3.8 | да | только как история | `42550616c4b7b2b9283a06eced5767ddfd110a85798c299e1b8ce32406494243` |
| `AI_TEAM_MANAGER_v0.3.4_CHANGELOG.md` | 0.3.4 | исторический | история изменений | ARCHITECTURE_v0.3.7, ARCHITECTURE_v0.3.8 | да | только как история | `56252d6c859b950c81a0acdd82a88094e18ae82179c10549de6d6f8aaa7cf500` |
| `AI_TEAM_MANAGER_v0.3.5_CHANGELOG.md` | 0.3.5 | исторический | история изменений | ARCHITECTURE_v0.3.7, ARCHITECTURE_v0.3.8 | да | только как история | `bc310aa6741b7e3851a74edf0f1302dbcfe401d1d6cc41b473ce4f29215d42bf` |
| `AI_TEAM_MANAGER_v0.3.6_CHANGELOG.md` | 0.3.6 | исторический | история изменений | ARCHITECTURE_v0.3.7, ARCHITECTURE_v0.3.8 | да | только как история | `4002838d5f2596755ade2c993fd887bb608500c7cf3ca47f98518a0c96dac651` |
| `AI_TEAM_MANAGER_v0.3.7_CHANGELOG.md` | 0.3.7 | в утверждённом комплекте | история изменений | ARCHITECTURE_v0.3.7, ARCHITECTURE_v0.3.8, SECTION_STATUS, ATM_DOCUMENT_REGISTER, ATM_STARTUP_CHECKLIST | да | да, без изменений | `7e89cdf9713f5967e66737180ce766177aa683e4ac27cf42720845668dcc626f` |
| `AI_TEAM_MANAGER_v0.3.8_CHANGELOG.md` | 0.3.8 | не утверждался | изменения v0.3.8 | ARCHITECTURE_v0.3.8, ATM_DOCUMENT_REGISTER, ATM_STARTUP_CHECKLIST | да | да, без изменений | `69caa08d369ffea464b3d17b9bc62a74c09b9e0b6fc5e6afe1bde3be996fc012` |
| `ATM_DOCUMENT_REGISTER.md` | – | рабочий | реестр документов | v0.3.8_CHANGELOG | да | да, обновлён | `8dd705baacc93498990f71547859a881b9fd1dbebdf1540af4487639c700a64d` |
| `ATM_STARTUP_CHECKLIST.md` | 1.1 | предложен | стартовый чек-лист | ATM_DOCUMENT_REGISTER | да | да, обновлён до 1.2 | `219fa1cbb2137b05bf5438e57534025db95caef75b5561d2d1b4c7dc507e26f2` |
| `CLAUDE_CODE_TEAM_INSTRUCTIONS.md` | 1.0 | утверждена | инструкция Claude | ARCHITECTURE_v0.3.7, ARCHITECTURE_v0.3.8, ATM_DOCUMENT_REGISTER, ATM_STARTUP_CHECKLIST, REPORT-2026-12-24 | да | да, без изменений | `dbcfda17ee1cc33bda43ca938073c5d4482ede458d39e6661faf74c41e42c4da` |
| `CODEX_TEAM_INSTRUCTIONS.md` | 1.0 | утверждена | инструкция Codex | ARCHITECTURE_v0.3.7, ARCHITECTURE_v0.3.8, ATM_DOCUMENT_REGISTER, ATM_STARTUP_CHECKLIST | да | да, без изменений | `06a5ee1ae018084303d791811ebfb1aebbfaa830b69530fe7d001c3d8b03e1fc` |
| `README.md` | 1.0 | утверждён | общий регламент | ARCHITECTURE_v0.3.7, ARCHITECTURE_v0.3.8, ATM_DOCUMENT_REGISTER, ATM_STARTUP_CHECKLIST, CLAUDE_CODE_TEAM_INSTRUCTIONS, CODEX_FINAL_REVIEW_LAYERO_2026-12-24, CODEX_REVIEW_2026-12-24, CODEX_REVIEW_LOCAL_FIXES_2026-12-24, CODEX_TEAM_INSTRUCTIONS, FINAL_TEAM_REPORT_2026-12-24.DRAFT, FINAL_TEAM_REPORT_2026-12-24, REPORT-2026-12-24-CODEX-FIXES, REPORT-2026-12-24 | да | да, без изменений | `b171c2bc510c4f280ada1c8d7f1f741cf73697328b6569a1a1bfd45bdee5c996` |
| `CODEX_FINAL_REVIEW_LAYERO_2026-12-24.md` | – | исторический | отчёт или ревью от 24.12.2026, не ATM | FINAL_TEAM_REPORT_2026-12-24.DRAFT, FINAL_TEAM_REPORT_2026-12-24, REPORT-2026-12-24-CODEX-FIXES | да | нет | `1f07631bac06a3a8a079ab7fec0b275001238890173278faeae1c321a6d6eb86` |
| `CODEX_REVIEW_2026-12-24.md` | – | исторический | отчёт или ревью от 24.12.2026, не ATM | CODEX_FINAL_REVIEW_LAYERO_2026-12-24, FINAL_TEAM_REPORT_2026-12-24.DRAFT, FINAL_TEAM_REPORT_2026-12-24, REPORT-2026-12-24-LAYERO | да | нет | `0a71e7e8027df48012f8dae05047c80c0961b9b04cf05dc809717caac8d56889` |
| `CODEX_REVIEW_LOCAL_FIXES_2026-12-24.md` | – | исторический | отчёт или ревью от 24.12.2026, не ATM | FINAL_TEAM_REPORT_2026-12-24.DRAFT, FINAL_TEAM_REPORT_2026-12-24, REPORT-2026-12-24-CODEX-FIXES | да | нет | `9297c8ff9af72c3d030d0e416b6852c967f799b27bd0fcf30e06852d86b360eb` |
| `FINAL_TEAM_REPORT_2026-12-24.DRAFT.md` | – | исторический | отчёт или ревью от 24.12.2026, не ATM | FINAL_TEAM_REPORT_2026-12-24 | да | нет | `027774759579b3b9040c5f3fb0eddd8d956b5a38f51597532d6fae35317a12d3` |
| `FINAL_TEAM_REPORT_2026-12-24.md` | – | исторический | отчёт или ревью от 24.12.2026, не ATM | нет | да | нет | `b9444ddea9b497ddc5741cf28511acf518e78ae5b4b64d86b64c520bca9ba1ba` |
| `REPORT-2026-12-24-CODEX-FIXES.md` | – | исторический | отчёт или ревью от 24.12.2026, не ATM | CODEX_REVIEW_LOCAL_FIXES_2026-12-24, FINAL_TEAM_REPORT_2026-12-24.DRAFT, FINAL_TEAM_REPORT_2026-12-24, REPORT-2026-12-24-LAYERO | да | нет | `8cdbe68672bb4fa778bca90e717ed5f1b540c8f03e5e81ae808d91ab8e5f3847` |
| `REPORT-2026-12-24-LAYERO.md` | – | исторический | отчёт или ревью от 24.12.2026, не ATM | CODEX_FINAL_REVIEW_LAYERO_2026-12-24, CODEX_REVIEW_LOCAL_FIXES_2026-12-24, FINAL_TEAM_REPORT_2026-12-24.DRAFT, FINAL_TEAM_REPORT_2026-12-24, REPORT-2026-12-24-CODEX-FIXES | да | нет | `eb218d029ac305cd16ce94e664694d8d3510fb34395ecb60b49927f0fa905052` |
| `REPORT-2026-12-24.md` | – | исторический | отчёт или ревью от 24.12.2026, не ATM | CODEX_REVIEW_2026-12-24, FINAL_TEAM_REPORT_2026-12-24.DRAFT, FINAL_TEAM_REPORT_2026-12-24, REPORT-2026-12-24-LAYERO | да | нет | `b7e00e17d35b2989f73a66ecb349be7fd8e57e9c10862b8423695adcf422df4e` |

Другие материалы: `_archive/` (6 документов v0.1–v0.3.1), `_proposals/` (17 предложений и поручений), `_backup/` (резервные копии).

**Отсутствует в проверяемом комплекте:**

- заключение Codex по ATM: согласие с v0.3.7 известно со слов владельца;
- предпоследняя редакция changelog v0.3.7 (`f7e8609b…`): её копии нет, поздняя переработанная редакция сохранена.

**Прежние версии архитектуры сохранены, но часть имён вводит в заблуждение.** В `_backup/` редакции v0.3.3, v0.3.4 и v0.3.5 лежат под именем `AI_TEAM_MANAGER_ARCHITECTURE_v0.3.2.md`; настоящая версия указана внутри файла:

- v0.3.3 – `2026-12-24_before_P1-P7/` и более поздняя `2026-12-24_before_P8-P12/`;
- v0.3.4 – `2026-12-24_before_P13-P14/`;
- v0.3.5 – `2026-12-24_before_P15/`;
- v0.3.6 – `2026-12-25_before_O3-O12/`, имя соответствует версии.

Резервные копии не переименовывались.

Все файлы ATM, на которые ссылается v0.3.8, найдены.

## Б. Реестр замечаний

Critical и High не найдены.

| ID | Файл и раздел | Приоритет | Проблема | Исправление | Подтверждение | Связанные документы |
|---|---|---|---|---|---|---|
| З1 | Архитектура 16, 17.2, 18.3; чек-лист 2.4 | Medium | последствия провала 0.33 трактовались по-разному | решение не принято; везде добавлена ссылка на О16 и одинаковое временное правило | сверены все упоминания 0.33 и О16 | вопросы, статусы, changelog |
| З2 | Архитектура 7.3, 7.4, 14.6 | Medium | не определены значения и сверка `ledger_seq` и `ledger_hash` | подготовлены варианты и спецификация О14; действующие правила не изменены | О14 открыт во всех документах | вопросы, чек-лист 2.3 |
| З3 | Архитектура 7.3, 14.6 | Medium | при потере ответа отметка журнала в ATM может быть заменена до проверки | риск описан в О14, предложен вариант А | решение за владельцем | вопросы |
| З4 | Архитектура 14.6 | Medium | не описан одинаковый номер при разных хешах | подготовлены варианты и порядок О15; указано, что это состояние не считается совпадением | О15 открыт во всех документах | вопросы, чек-лист 2.3 |
| З5 | Архитектура 15.1 | Medium | источники показателей не были проверены | проверена официальная документация, добавлены таблица источников и правило «Нет данных» для API | ссылки в Приложении Б | чек-лист 8, О17 |
| З6 | Архитектура 14.4, шаг 8 | Low | в сверке копий не названы `ledger_seq` и `ledger_hash`, хотя они входят в watermark | поля добавлены | перечень шага сопоставлен с watermark | changelog |
| З7 | Реестр документов | Low | у восьми резервных копий нет списка хешей | утверждения не удалены, отсутствие доказательства отмечено в 1Г | проверено содержимое всех папок `_backup/` | чек-лист 7 |
| З8 | Реестр документов | Low | согласие Codex с v0.3.7 не подтверждено файлом | отмечено в 1Г | в файлах `CODEX_…REVIEW…` упоминаний ATM нет | реестр |
| З9 | Архитектура 17.6 | Low | нет отдельной проверки блоков использования | не исправлено: новая проверка изменила бы согласованное число 87 | предложение для этапа 4 | нет |

**Резервное копирование.** Правила 14.4 согласованы с 6.1, 8.6.5, 17.9 и чек-листом 7: обычная копия возможна при push с принятым риском и при `UNRESOLVED`, но запрещена при неизвестном исходе переноса или commit. Других противоречий не найдено.

**Инструкции Claude и Codex** не изменялись: необходимости не найдено.

## В. Вопросы владельцу

Полные варианты, последствия и зависимые документы: `AI_TEAM_MANAGER_v0.3.2_OPEN_QUESTIONS.md`.

| Вопрос | Варианты | Рекомендация Claude | Когда нужно решение |
|---|---|---|---|
| **О14.** Передача и сверка `ledger_seq` и `ledger_hash` | А: прежние значения и отдельная команда обновления; Б: прежние значения и обновление сразу; В: уже обновлённые значения | А | до проверки 0.31, если она использует эти поля, иначе до протокола этапа 1 |
| **О15.** Номер совпал, хеш отличается | А: блокировка, восстановление и новое поколение; Б: возможна замена только отметки ATM; В: предупреждение | А | как для О14 |
| **О16.** Провал 0.33 и этап 1 | А: блокирует этап 1; Б: закрывает только commit и push | А; Б только с запретом чтения Git для снимка до PASS | до оценки итогов 0А |
| **О17.** Фактические расходы API через ключ администратора | А: не использовать в MVP; Б: выдать отдельный доступ | А | до показа фактических расходов |

После решений потребуется внести выбранные правила в архитектуру и чек-лист отдельной правкой.

## Г. Результат

| Файл | Состояние | SHA-256 |
|---|---|---|
| `AI_TEAM_MANAGER_ARCHITECTURE_v0.3.9.md` | новый | `c3cc8a07358d26908c4131ad779abc2afab85b3241dd35e6474616e04d418140` |
| `AI_TEAM_MANAGER_v0.3.9_CHANGELOG.md` | новый | `e386eace9b2111d4bb13b170dca7ae8875d8bb97c9e1209fc9ff6ac3efc59ffa` |
| `ATM_STARTUP_CHECKLIST.md` | изменён | `36ac60d782a472db35895136cf3d97b78369d87e97a624d8ca99b9f4cd662b7d` |
| `ATM_DOCUMENT_REGISTER.md` | изменён | `d9cc7fe0ff67def8450bb95373db753008591384e6058298b0b4d1224b1abfc5` |
| `AI_TEAM_MANAGER_SECTION_STATUS.md` | изменён | `1b52ad31e0966834eb771c6fb3f54b8ec083795278aa8f250d6d31ad00463dd5` |
| `AI_TEAM_MANAGER_v0.3.2_OPEN_QUESTIONS.md` | изменён | `324da9e399d031d9832616e7636a3b6c93f552e65a9f8cebdfb7a9df21559851` |
| `README.md` | без изменений | `b171c2bc510c4f280ada1c8d7f1f741cf73697328b6569a1a1bfd45bdee5c996` |
| `CLAUDE_CODE_TEAM_INSTRUCTIONS.md` | без изменений | `dbcfda17ee1cc33bda43ca938073c5d4482ede458d39e6661faf74c41e42c4da` |
| `CODEX_TEAM_INSTRUCTIONS.md` | без изменений | `06a5ee1ae018084303d791811ebfb1aebbfaa830b69530fe7d001c3d8b03e1fc` |
| `AI_TEAM_MANAGER_ARCHITECTURE_v0.3.7.md` | без изменений | `8454df2692f8e4bd59a0cba9e4171e45887a3fcdc1763641edb4f6a2c40b4608` |
| `AI_TEAM_MANAGER_v0.3.7_CHANGELOG.md` | без изменений | `7e89cdf9713f5967e66737180ce766177aa683e4ac27cf42720845668dcc626f` |
| `AI_TEAM_MANAGER_ARCHITECTURE_v0.3.8.md` | без изменений | `170195ab4cb8b2361bfc39b0cc4fbd15459045e226f4cd30728c6026128cd794` |
| `AI_TEAM_MANAGER_v0.3.8_CHANGELOG.md` | без изменений | `69caa08d369ffea464b3d17b9bc62a74c09b9e0b6fc5e6afe1bde3be996fc012` |

Хеш этого отчёта указывается отдельно при передаче.

**Подтверждения:**

- архитектура и changelog v0.3.8 побайтно совпадают с копией, сделанной до работы;
- реестр, чек-лист, статусы и вопросы не имеют версии в имени файла и обновлены на месте; их редакции времён v0.3.8 сохранены в `_backup/2026-12-25_before_v0.3.9/`;
- README, v0.3.7 и обе инструкции не изменены;
- этап 0, реализация, агенты, установка и Git-операции не запускались, секреты не открывались.

**Ограничения:**

- ни один механизм ATM не испытан;
- источники показателей проверены только по документации, без запуска CLI и без сверки с установленными версиями;
- проверки документов выполнены автором правок и не заменяют независимое ревью.

## Д. Готовность к ревью Codex

**Комплект готов к независимому ревью.** Передать:

1. `AI_TEAM_MANAGER_ARCHITECTURE_v0.3.9.md` и `AI_TEAM_MANAGER_v0.3.9_CHANGELOG.md`;
2. `AI_TEAM_MANAGER_v0.3.2_OPEN_QUESTIONS.md`, `ATM_STARTUP_CHECKLIST.md`, `AI_TEAM_MANAGER_SECTION_STATUS.md`, `ATM_DOCUMENT_REGISTER.md`;
3. этот отчёт;
4. для сравнения: README, обе инструкции, архитектуру и changelog v0.3.7 и v0.3.8.

Открыты О14–О17. Они не мешают ревью, но до решений по О14 и О15 протокол доверия нельзя реализовать. Утверждение v0.3.9 и разрешение на этап 0А остаются отдельными решениями владельца.
