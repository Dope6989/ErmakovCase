# Moodle и видеопортал

Оцениваем, подходит ли Moodle для курсов с видео, тестами и домашними работами. Заказчику нужно назначать ролик в курсе, проверять доступ студента и получать с видеопортала статус и процент просмотра. Системы остаются отдельными, ядро Moodle не меняется.

**Результат первого дня.** На стенде работает курс `COURSE1` с локальным MP4. В [исходных замерах](areas/analytics-gap/day-01-gap-analysis.md) студент получил 33,33% курса, просто открыв страницу лекции. Для учёта фактического просмотра [предлагаем передавать результат с видеопортала](areas/analytics-architecture/data-ownership.md). Обмен с порталом пока не реализован.

## Что открыть для проверки

| Что посмотреть | Ссылки |
|---|---|
| Работающий Docker | [Moodle, PostgreSQL и Mailpit в состоянии healthy](evidence/day1/docker/compose-ps.png) |
| Интерфейс Moodle и почта | [Вход](evidence/day1/docker/moodle-login.png) · [Кабинет администратора](evidence/day1/docker/moodle-dashboard.png) · [Mailpit](evidence/day1/docker/mailpit.png) |
| Подготовленный курс | [Лекция, тест и задание](evidence/day1/course/04-course-overview.jpg) · [Страница с видеоплеером](evidence/day1/course/05-video-player.jpg) |
| Доступ студентов | [Участники и роли](evidence/day1/course/01-participants-roles.png) · [Кабинет Анны](evidence/day1/course/02-anna-dashboard.png) · [Отчёт преподавателя](evidence/day1/zero-progress/teacher-completion-report.png) |

Снимки сделаны на [отдельных копиях стенда](areas/devops-course/Day1.md), поэтому порты, язык и полные названия курса могут отличаться.

## Бэклог команды

[Скачать бэклог в Excel](https://raw.githubusercontent.com/Dope6989/ErmakovCase/main/back-tracker.xlsx) · [Файл в репозитории](back-tracker.xlsx)

На листе «Задачи» выберите день, ответственного или статус в фильтре. «Дашборд» показывает ход работы по всем девяти ролям. В «Журнале вклада» указано, кто что сделал и где лежит результат.

## Материалы первого дня

| № | Направление | Что проверили или подготовили |
|---|---|---|
| 1 | [Запуск Docker](areas/devops-docker/Day1.md) | Команды запуска и состояние трёх сервисов |
| 2 | [Настройки Moodle](areas/devops-settings/Day1.md) | Русский язык, отслеживание выполнения и почта |
| 3 | [Учебный курс](areas/devops-course/Day1.md) | Импорт из CSV, роли и состав курса |
| 4 | [Проверка инструкции](areas/devops-testing/Day1.md) | Условие готовности компьютера и проверка запуска |
| 5 | [Возможности Moodle](areas/analytics-as-is/Day1.md) | Нулевой прогресс трёх студентов и [журнал наблюдений](areas/analytics-as-is/observations.csv) |
| 6 | [Требования R1–R7](areas/analytics-to-be/requirements.csv) | Задачи заказчика, пояснения преподавателя и гипотезы команды |
| 7 | [Анализ расхождений](areas/analytics-gap/day-01-gap-analysis.md) | Что умеет Moodle и [какие доработки нужны](areas/analytics-gap/gap.csv) |
| 8 | [Архитектура](areas/analytics-architecture/data-ownership.md) | Где хранятся данные и [как связать две системы](areas/analytics-architecture/draft.mmd) |
| 9 | [Состав работ](areas/analytics-estimation/Day1.md) | [Операции W1–W9](areas/analytics-estimation/estimate.csv) и допущения для последующей оценки в часах |

## Как запустить

Нужны Python 3.9+, Docker с Compose v2 и интернет для первой установки. Из корня проекта выполните команду ниже. В Windows замените `python3` на `py -3`.

```sh
python3 lab.py start --demo
```

После сообщения «COURSE1 готов» откройте [Moodle](http://localhost:8080) или [Mailpit](http://localhost:8025). В [инструкции](START.txt) указано, где взять учебные пароли и как запустить стенд с выданным видео. [Конфигурация Docker](docker-compose.yml) и [скрипты настройки Moodle](setup/) лежат в репозитории.

Без запуска Docker команда `python3 lab.py verify` сверяет [сохранённые результаты первого дня](evidence/day1/) и [исходные замеры](evidence/baseline/).
