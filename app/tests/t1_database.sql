-- Written by the T1 code (8a35c37) and dumped with sqlite3.Connection.iterdump
PRAGMA application_id = 1096043856;
PRAGMA user_version = 1;
BEGIN TRANSACTION;
CREATE TABLE events(
        id INTEGER PRIMARY KEY, task_id INTEGER NOT NULL REFERENCES tasks(id), at TEXT NOT NULL,
        from_status TEXT, to_status TEXT NOT NULL, note TEXT NOT NULL);
INSERT INTO "events" VALUES(1,1,'2026-12-29T08:12:26.862793+00:00',NULL,'created','Задача создана');
INSERT INTO "events" VALUES(2,2,'2026-12-29T08:12:26.863673+00:00',NULL,'created','Задача создана');
INSERT INTO "events" VALUES(3,3,'2026-12-29T08:12:26.864325+00:00',NULL,'created','Задача создана');
INSERT INTO "events" VALUES(4,4,'2026-12-29T08:12:26.865037+00:00',NULL,'created','Задача создана');
INSERT INTO "events" VALUES(5,2,'2026-12-29T08:12:26.865579+00:00','created','assigned','Назначена симулятору Claude. Симуляция не запущена');
INSERT INTO "events" VALUES(6,1,'2026-12-29T08:12:26.866327+00:00','created','assigned','Назначена симулятору Claude. Симуляция не запущена');
INSERT INTO "events" VALUES(7,1,'2026-12-29T08:12:26.866887+00:00','assigned','running','Пользователь запустил симуляцию');
INSERT INTO "events" VALUES(8,1,'2026-12-29T08:12:26.867404+00:00','running','completed','Получен и сохранён результат (SYNTHETIC / SIMULATED)');
INSERT INTO "events" VALUES(9,3,'2026-12-29T08:12:26.868240+00:00','created','assigned','Назначена симулятору Claude. Симуляция не запущена');
INSERT INTO "events" VALUES(10,2,'2026-12-29T08:12:26.868853+00:00','assigned','running','Пользователь запустил симуляцию');
INSERT INTO "events" VALUES(11,2,'2026-12-29T08:12:26.869450+00:00','running','failed','Симуляция завершилась ошибкой');
INSERT INTO "events" VALUES(12,3,'2026-12-29T08:12:26.870055+00:00','assigned','running','Пользователь запустил симуляцию');
CREATE TABLE projects(
        id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE, created_at TEXT NOT NULL);
INSERT INTO "projects" VALUES(1,'База T1','2026-12-29T08:12:26.861814+00:00');
CREATE TABLE tasks(
        id INTEGER PRIMARY KEY, project_id INTEGER NOT NULL REFERENCES projects(id),
        title TEXT NOT NULL, description TEXT NOT NULL, assignee TEXT, status TEXT NOT NULL,
        result TEXT, error TEXT, created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
        CHECK (status IN ('created', 'assigned', 'running', 'completed', 'failed', 'interrupted')),
        CHECK ((status = 'created') = (assignee IS NULL)),
        CHECK ((status = 'completed') = (result IS NOT NULL)),
        CHECK ((status = 'failed') = (error IS NOT NULL)),
        CHECK (result IS NULL OR substr(result, 1, 21) = 'SYNTHETIC / SIMULATED'));
INSERT INTO "tasks" VALUES(1,1,'Успех','Описание','claude-simulator','completed','SYNTHETIC / SIMULATED
Симулятор Claude обработал задачу «Успех».
Длина описания: 8 симв.
Это заранее заданный тестовый текст. Настоящий агент не запускался, работа по задаче не выполнялась.',NULL,'2026-12-29T08:12:26.862793+00:00','2026-12-29T08:12:26.867404+00:00');
INSERT INTO "tasks" VALUES(2,1,'Ошибка','Описание','claude-simulator','failed',NULL,'RuntimeError: сбой','2026-12-29T08:12:26.863673+00:00','2026-12-29T08:12:26.869450+00:00');
INSERT INTO "tasks" VALUES(3,1,'Остановлена','Описание','claude-simulator','running',NULL,NULL,'2026-12-29T08:12:26.864325+00:00','2026-12-29T08:12:26.870055+00:00');
INSERT INTO "tasks" VALUES(4,1,'Новая','Описание',NULL,'created',NULL,NULL,'2026-12-29T08:12:26.865037+00:00','2026-12-29T08:12:26.865037+00:00');
CREATE TRIGGER events_no_update BEFORE UPDATE ON events BEGIN SELECT RAISE(ABORT, 'events are append-only'); END;
CREATE TRIGGER events_no_delete BEFORE DELETE ON events BEGIN SELECT RAISE(ABORT, 'events are append-only'); END;
CREATE TRIGGER events_no_replace BEFORE INSERT ON events
        WHEN EXISTS (SELECT 1 FROM events WHERE id = NEW.id)
        BEGIN SELECT RAISE(ABORT, 'events are append-only'); END;
COMMIT;
