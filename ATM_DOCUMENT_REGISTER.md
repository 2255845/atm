# ATM — реестр и навигация по документам

**Обновлено:** 26.12.2026  
**Назначение:** быстрый переход к актуальным документам и явное разделение утверждённых требований, предложений и исторических материалов.  
**Важно:** наличие документа в репозитории само по себе не означает утверждение, реализацию, испытание или разрешение на запуск.

## 1. Действующие правила команды

- [README.md](README.md) — общий регламент команды; основной источник организационных правил.
- [CLAUDE_CODE_TEAM_INSTRUCTIONS.md](CLAUDE_CODE_TEAM_INSTRUCTIONS.md) — роль и ограничения Claude Code.
- [CODEX_TEAM_INSTRUCTIONS.md](CODEX_TEAM_INSTRUCTIONS.md) — роль и ограничения Codex.

## 2. Утверждённая архитектура ATM

- [AI_TEAM_MANAGER_ARCHITECTURE_v0.3.10.md](AI_TEAM_MANAGER_ARCHITECTURE_v0.3.10.md) — **последняя утверждённая архитектура**. Версия существенна; имя сохраняет номер версии.
- [AI_TEAM_MANAGER_v0.3.10_CHANGELOG.md](AI_TEAM_MANAGER_v0.3.10_CHANGELOG.md) — история изменений v0.3.10.
- [AI_TEAM_MANAGER_v0.3.10_OWNER_APPROVAL_REPORT.md](AI_TEAM_MANAGER_v0.3.10_OWNER_APPROVAL_REPORT.md) — оформление решения владельца.
- [AI_TEAM_MANAGER_v0.3.10_FINAL_CODEX_REVIEW.md](AI_TEAM_MANAGER_v0.3.10_FINAL_CODEX_REVIEW.md) — заключение независимого ревью.
- [AI_TEAM_MANAGER_v0.3.10_REPORT.md](AI_TEAM_MANAGER_v0.3.10_REPORT.md) и [AI_TEAM_MANAGER_v0.3.10_R3_FIX_REPORT.md](AI_TEAM_MANAGER_v0.3.10_R3_FIX_REPORT.md) — отчёты по подготовке утверждённой редакции.
- [AI_TEAM_MANAGER_v0.3.2_OPEN_QUESTIONS.md](AI_TEAM_MANAGER_v0.3.2_OPEN_QUESTIONS.md) — исторический реестр вопросов, связанный с архитектурной линией; не использовать отдельно от актуальных решений владельца.

## 3. Неутверждённые проектные материалы

- [AI_TEAM_MANAGER_ARCHITECTURE_v0.3.11_PROPOSAL.md](AI_TEAM_MANAGER_ARCHITECTURE_v0.3.11_PROPOSAL.md) — предложение, **не утверждено**; не заменяет v0.3.10.
- [AI_TEAM_MANAGER_v0.3.11_CHANGELOG.md](AI_TEAM_MANAGER_v0.3.11_CHANGELOG.md) — история изменений предложения.
- [ATM_V0.3.11_IMPLEMENTATION_PLAN.md](ATM_V0.3.11_IMPLEMENTATION_PLAN.md) — план по предложению v0.3.11; не утверждён и не разрешает реализацию.
- [AI_TEAM_MANAGER_v0.3.11_R22_RESOLUTION_REPORT.md](AI_TEAM_MANAGER_v0.3.11_R22_RESOLUTION_REPORT.md) — исторический отчёт по замечаниям.
- [ATM_ORCHESTRATOR_NETWORK_ANALYSIS.md](ATM_ORCHESTRATOR_NETWORK_ANALYSIS.md) — анализ сетевого ограничения оркестратора; решение не принято.
- [AI_TEAM_MANAGER_SECTION_STATUS.md](AI_TEAM_MANAGER_SECTION_STATUS.md) — краткая сводка текущего статуса архитектурных документов и открытых ограничений.

## 4. Текущая задача по прототипу

- [PROMPT_CLAUDE_PROTOTYPE_DISCOVERY.md](PROMPT_CLAUDE_PROTOTYPE_DISCOVERY.md) — read-only исследование репозитория и подготовка плана минимального прототипа. Не разрешает писать код, устанавливать пакеты или менять систему.

## 5. Закрытый контур Stage 0A — только исторический материал

Stage 0A **закрыт и не разрешён**. Ничего из этого раздела не запускать и не использовать как основу прототипа без отдельного решения владельца.

- [ATM_STAGE_0A_EXECUTION_PLAN.md](ATM_STAGE_0A_EXECUTION_PLAN.md) — исторический план закрытого этапа.
- [ATM_STAGE_0A_BOOTSTRAP.ps1](ATM_STAGE_0A_BOOTSTRAP.ps1) — bootstrap закрытого этапа; не запускать.
- [ATM_STAGE_0A_KIT/README.md](ATM_STAGE_0A_KIT/README.md) — описание неисполнявшегося проверочного комплекта.
- [ATM_STAGE_0A_KIT/DEPENDENCIES.md](ATM_STAGE_0A_KIT/DEPENDENCIES.md) — историческая ведомость зависимостей.
- Остальные файлы `ATM_STAGE_0A_KIT/` — части замороженного комплекта, не приложение ATM и не разрешённая среда разработки.

## 6. История ревью

Отчёты `r*` и `r*.md` — исторические результаты отдельных проверок, а не действующие инструкции и не разрешения. Последняя документальная цепочка:

- [r39.md](r39.md) — финальное независимое документальное ревью.
- [r40.md](r40.md) — ограниченная коррекция finding 39-01.
- [r41.md](r41.md) — независимая проверка коррекции; findings 39-02–39-05 остались открытыми.

Документальный цикл закрыт. R42 и дальнейшие плановые документальные ревью не запускать.

## 7. Принципы поддержки реестра

- Номер версии сохраняется в имени, когда он идентифицирует конкретную редакцию архитектуры, changelog или отчёта.
- У документов общего назначения номер версии в имени не добавляется.
- Завершённые prompts не хранятся в корне как активные задания; Git-история сохраняет предыдущие редакции и удаления.
- При изменении состава репозитория обновляются этот реестр и ссылки в действующих документах.
- Ни один документ не отменяет прямые ограничения и разрешения владельца.
