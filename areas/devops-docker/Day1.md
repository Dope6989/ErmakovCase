# День 1. Запуск Moodle, PostgreSQL и Mailpit

В Windows PowerShell из папки `moodle_local` с готовым файлом `settings.env` запущен проект `my-lms`.

```powershell
docker compose --env-file settings.env up -d
docker compose --env-file settings.env ps
```

[Вывод Docker Compose](../../evidence/day1/docker/compose-ps.png) показывает статус `healthy` у всех трёх контейнеров.

| Сервис | Назначение | Результат |
|---|---|---|
| Moodle | Учебная платформа | На порту 8080 открылись [форма входа](../../evidence/day1/docker/moodle-login.png) и [кабинет администратора](../../evidence/day1/docker/moodle-dashboard.png). |
| PostgreSQL | База данных Moodle | Порт 5432 доступен внутри сети Docker. На компьютер он не проброшен. |
| Mailpit | Приём учебных писем | На порту 8025 открылся [пустой почтовый ящик](../../evidence/day1/docker/mailpit.png). |

После проверки команда `docker compose --env-file settings.env stop` [остановила все три контейнера](../../evidence/day1/docker/compose-stop.png).

## Проверка конфигурации команды

В отдельной копии `moodle-case-verify26` параметры сервисов совпадают с [конфигурацией проекта](../../docker-compose.yml). Внешние порты выбраны при запуске этой копии. Результат команды `python3 lab.py status` от 26 декабря 2026 года, 19:19 UTC.

| Контейнер | Состояние | Доступ |
|---|---|---|
| Moodle 5.3.2 | running, healthy | http://localhost:18090/login/index.php — HTTP 200 |
| PostgreSQL 17 | running, healthy | Внутри сети Docker |
| Mailpit 1.35.1 | running, healthy | http://localhost:18025/ — HTTP 200 |
