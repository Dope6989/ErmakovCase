# Moodle и видеопортал

**Moodle подходит для курса с видеолекциями, тестами и домашними работами.** В проверенной настройке достаточно открыть страницу, чтобы Moodle засчитал лекцию. В [опыте E7](areas/analytics-as-is/Day4.md) Анна прошла тест и отправила работу. Карточка показала [100% курса](evidence/day4/anna-step2-after-quiz-and-assignment-mycourses.png) при 0 секундах воспроизведения.

Заказчику нужно назначать видео из курса, один раз настроить права и получать фактический прогресс просмотра. Предлагаем связать системы через [расширение Moodle](areas/analytics-architecture/Day4.md) без изменения ядра. Видеопортал хранит ролик и считает просмотренные отрезки. Moodle проверяет доступ и принимает статус и процент просмотра. На стенде проверили локальный MP4. Обмен с внешним порталом описан в проекте.

| Что нужно узнать | Где посмотреть |
|---|---|
| Что уже работает | [Результаты опытов](areas/analytics-as-is/observations.csv) · [Кабинет студента и отчёты преподавателя](areas/devops-course/Day4.md) |
| Что требуется и какие есть расхождения | [Требования заказчика R1–R4 и сценарий курса R5–R7](areas/analytics-to-be/Day4.md) · [Матрица расхождений](areas/analytics-gap/day-04-gap-analysis.md) |
| Как связать системы | [Назначение, вход и возврат результата](areas/analytics-architecture/Day2.md) · [Сбои и отзыв доступа](areas/analytics-architecture/Day3.md) |
| Сколько работы потребуется | [Оценка в человеко-часах](areas/analytics-estimation/Day4.md) — **160** со штатной шкалой курса или **188** с плавной. [Расчёт W1–W9](areas/analytics-estimation/estimate.csv) |
| Что входит в комплект | [Рабочий лист](semester-1/worksheet.docx) · [Программа на C](semester-1/check_env.c) · [Показ за три минуты](areas/devops-testing/Day4.md#показ-за-три-минуты) · [Бэклог](back-tracker.xlsx) |

## Как запустить

Для проверки сохранённых результатов достаточно Python 3.9 или новее. Выполните в корне проекта `python3 lab.py verify`. В Windows замените `python3` на `py -3`.

Для запуска сайта нужны Docker с Compose v2 и интернет при первой установке.

```sh
python3 lab.py start --demo
```

Дождитесь сообщения «COURSE1 готов». Откройте [Moodle](http://localhost:8080) и войдите как `teacher`, `anna` или `boris`. Пароли создаются локально в `.local/moodle-case-ermakov/moodle_local/users.csv`. Для почты откройте [Mailpit](http://localhost:8025).

[Запуск с исходным видео и CSV, смена порта и повторный вход](START.txt) · [Конфигурация Docker](docker-compose.yml) · [Скрипты настройки Moodle](setup/)

## Скриншоты стенда

| Что посмотреть | Ссылки |
|---|---|
| Работающий Docker | [Moodle, PostgreSQL и Mailpit в состоянии healthy](evidence/day1/docker/compose-ps.png) |
| Интерфейс Moodle и почта | [Вход](evidence/day1/docker/moodle-login.png) · [Кабинет администратора](evidence/day1/docker/moodle-dashboard.png) · [Mailpit](evidence/day1/docker/mailpit.png) · [Доставленное письмо](evidence/day4/settings/mailpit.png) |
| Подготовленный курс | [Лекция, тест и задание](evidence/day1/course/04-course-overview.jpg) · [Страница с видеоплеером](evidence/day1/course/05-video-player.jpg) |
| Результаты студентов | [Лекция до конца](evidence/day2/course/lecture-end.png) · [Тест на 4 из 5](evidence/day2/course/quiz-result.png) · [Отправленная работа](evidence/day2/course/file-submitted.png) |
| Доступ студентов | [Участники и роли](evidence/day1/course/01-participants-roles.png) · [Кабинет Анны](evidence/day1/course/02-anna-dashboard.png) · [Отчёт преподавателя](evidence/day1/zero-progress/teacher-completion-report.png) |

Снимки сделаны на [отдельных копиях стенда](areas/devops-course/Day1.md), поэтому порты, язык и полные названия курса могут отличаться. В версии из репозитория [максимум за тест — 5 баллов](evidence/day2/course/quiz-scale.png). Для [второй копии курса](areas/devops-course/Day2.md) выбрана шкала до 10.

## Команды проверки

| Что нужно проверить | Команда из корня проекта |
|---|---|
| [Сохранённые результаты](evidence/), [смету](areas/analytics-estimation/estimate.csv) и ссылки на файлы проекта без Docker | `python3 lab.py verify` |
| Все 16 примеров [программы на C](semester-1/check_env.c) с GCC или Clang | `python3 semester-1/run_cases.py` |
| Доступность запущенных сервисов | `python3 lab.py status` |
| Русский язык, отслеживание выполнения и подключение SMTP | `python3 lab.py settings` |
| Роли, наличие видео, задание и [шкалу теста](areas/devops-course/Day2.md) | `python3 lab.py validate` |
| Текущие отметки, оценки и отправку задания по каждому студенту | `python3 lab.py audit` |

Для [отправки контрольного письма](areas/devops-settings/Day2.md) и повторения опытов [с видео](areas/analytics-as-is/Day2.md), [тестом и заданием](areas/analytics-as-is/Day3.md) и [прохождением всего курса](areas/analytics-as-is/Day4.md) есть отдельные инструкции. Команды в таблице не отправляют письма и не меняют прогресс студентов.

## Бэклог команды

[Скачать бэклог в Excel](https://raw.githubusercontent.com/Dope6989/ErmakovCase/main/back-tracker.xlsx) · [Файл в репозитории](back-tracker.xlsx)

**Выполнено 36 из 36 задач (100%).** За четвёртый день готовы 9 из 9 задач. На листе «Задачи» есть ссылки на результаты, а в «Журнале вклада» указано, кто и что сделал.

## Материалы четвёртого дня

| № | Направление | Где посмотреть результат |
|---|---|---|
| 1 | [Запуск с нуля](areas/devops-docker/Day4.md) | [Три сервиса](evidence/day4/docker/services.png) · [Курс](evidence/day4/docker/course.png) · [Плеер](evidence/day4/docker/lecture.png) · [Протокол](evidence/day4/docker/fresh-start.json) |
| 2 | [Язык и почта после перезапуска](areas/devops-settings/Day4.md) | [Кабинет Анны](evidence/day4/settings/language.png) · [Новое письмо](evidence/day4/settings/mailpit.png) · [Протокол](evidence/day4/settings/restart.json) |
| 3 | [Кабинет студента и отчёты преподавателя](areas/devops-course/Day4.md) | [Курс Анны](evidence/day4/course/02-student-cabinet-anna.png) · [Журнал оценок](evidence/day4/course/03-admin-grades.png) · [Сверка двух шкал](evidence/day4/course/comparison.json) |
| 4 | [Проверка комплекта сдачи](areas/devops-testing/Day4.md) | [Рабочий лист](semester-1/worksheet.docx) · [16 проверок программы на C](evidence/day4/testing/check-env.txt) |
| 5 | [100% курса без запуска видео](areas/analytics-as-is/Day4.md) | [Шаги опыта E7](areas/analytics-as-is/day4-observations.csv) · [Карточка 66%](evidence/day4/recheck-student-quiz.png) · [Отчёт преподавателя](evidence/day4/recheck-teacher-quiz.png) · [Повторная проверка](evidence/day4/recheck.json) |
| 6 | [Критерии приёмки](areas/analytics-to-be/Day4.md) | [Источники требований R1–R7](areas/analytics-to-be/requirements.csv) · [Сценарии преподавателя и студента](areas/analytics-to-be/scenarios-to-be.md) |
| 7 | [Расхождения и объём доработок](areas/analytics-gap/day-04-gap-analysis.md) | [Матрица R1–R7 с доказательствами](areas/analytics-gap/gap.csv) · [Работы W1–W9](areas/analytics-estimation/estimate.csv) |
| 8 | [Схема интеграции и границы расширения](areas/analytics-architecture/Day4.md) | [Назначение и доступ](areas/analytics-architecture/Day2.md) · [Сбои, повторная отправка и отзыв доступа](areas/analytics-architecture/Day3.md) |
| 9 | [Пригодность Moodle и оценка доработок](areas/analytics-estimation/Day4.md) | [Смета W1–W9](areas/analytics-estimation/estimate.csv) · [Расчёт двух вариантов](areas/analytics-estimation/Day3.md) |

## Материалы по дням

<details>
<summary>Материалы третьего дня</summary>

| № | Направление | Где посмотреть результат |
|---|---|---|
| 1 | [Смена порта с 8080 на 8090](areas/devops-docker/Day3.md) | [Контейнеры](evidence/day3/docker/03-status.png) · [Сохранность пользователей, оценки 4 из 5 и вложения](evidence/day3/docker/port-check.json) |
| 2 | [Права на журнал](areas/devops-settings/Day3.md) | [Преподаватель](evidence/day3/settings/teacher-grades.png) · [Студент](evidence/day3/settings/anna-grades.png) · [Проверка прямой ссылки](evidence/day3/settings/roles.json) |
| 3 | [Восстановление курса без пользователей](areas/devops-course/Day3.md) | [Копия с материалами](evidence/day3/course/04-copy-course.png) · [Ноль участников](evidence/day3/course/05-copy-participants-zero.png) · [Сверка попыток, оценок и работ](evidence/day3/course/restore-check.json) |
| 4 | [Проверка программы](areas/devops-testing/Day3.md) | [Рабочий лист с блок-схемой](semester-1/worksheet.docx) · [Восемь основных примеров](semester-1/cases.csv) · [Запуск всех 16 проверок](semester-1/run_cases.py) |
| 5 | [Перемотка, тест и задание](areas/analytics-as-is/Day3.md) | [Пять замеров](areas/analytics-as-is/day3-observations.csv) · [Повтор на демостенде](evidence/day3/recheck.json). При просмотре 4,18% ролика Moodle засчитал треть курса |
| 6 | [Правила зачёта](areas/analytics-to-be/Day3.md) | Допущения о пороге просмотра, перемотке, весах, нагрузке и задержке обновления |
| 7 | [Сравнение решений](areas/analytics-gap/day-03-gap-analysis.md) | Что можно настроить в Moodle, когда подойдёт готовый модуль и где понадобится доработка |
| 8 | [Сбои и отзыв доступа](areas/analytics-architecture/Day3.md) | Схема повторной доставки, защита от дублей и пример одного ролика в двух курсах |
| 9 | [Два варианта шкалы](areas/analytics-estimation/Day3.md) | Базовая оценка со штатной шкалой — 160 человеко-часов, с плавной — 188 |

</details>

<details>
<summary>Материалы второго дня</summary>

| № | Направление | Где посмотреть результат |
|---|---|---|
| 1 | [Перезапуск Docker](areas/devops-docker/Day2.md) | [Первичная сверка](evidence/day2/docker/initial-check.json) · [Сохранность данных курса, оценки и вложения](evidence/day2/docker/restart.json) |
| 2 | [Почта Moodle](areas/devops-settings/Day2.md) | [Контрольное письмо в Mailpit](evidence/day2/settings-mailpit.png) · [Протокол приёма](evidence/day2/settings-mailpit.json) |
| 3 | [Видео, тест и домашняя работа](areas/devops-course/Day2.md) | Условия зачёта, [пять ответов](evidence/day2/course/quiz-summary.png) и [проверка скачанного файла](evidence/day2/course/check.json) |
| 4 | [Проверка готовности компьютера](areas/devops-testing/Day2.md) | [Программа на C](semester-1/check_env.c) · [Блок-схема](evidence/day2/testing/01-flowchart.jpg) · [Контрольные запуски](evidence/day2/testing/02-check-env.jpg) |
| 5 | [Сравнение двух просмотров](areas/analytics-as-is/Day2.md) | [E1. Без запуска](evidence/day2/anna-open-without-play.png) · [E2. Полный просмотр](evidence/day2/p5_student_03-full-ended.png) · [Деморолик](evidence/day2/demo-check.json) · [Исходная видеолекция](evidence/day2/source-check.json) |
| 6 | [Сценарии преподавателя и студента](areas/analytics-to-be/scenarios-to-be.md) | Как назначить видео, получить доступ, увидеть прогресс и сдать работу. [Критерии R1–R7](areas/analytics-to-be/requirements.csv) |
| 7 | [Анализ расхождений](areas/analytics-gap/day-02-gap-analysis.md) | Как Moodle засчитывает страницу и домашнюю работу, что показывает шкала курса |
| 8 | [Схемы интеграции](areas/analytics-architecture/Day2.md) | Как назначить видео, проверить права через Moodle и вернуть процент просмотра после единого входа |
| 9 | [Оценка трудозатрат](areas/analytics-estimation/Day2.md) | Базовая оценка основных работ — 160 человеко-часов. [Диапазоны по каждой работе](areas/analytics-estimation/estimate.csv) |

</details>

<details>
<summary>Материалы первого дня</summary>

| № | Направление | Что проверили или подготовили |
|---|---|---|
| 1 | [Запуск Docker](areas/devops-docker/Day1.md) | Команды запуска и состояние трёх сервисов |
| 2 | [Настройки Moodle](areas/devops-settings/Day1.md) | Русский язык, отслеживание выполнения и почта |
| 3 | [Учебный курс](areas/devops-course/Day1.md) | Импорт из CSV, роли и состав курса |
| 4 | [Проверка инструкции](areas/devops-testing/Day1.md) | Условие готовности компьютера и проверка запуска |
| 5 | [Возможности Moodle](areas/analytics-as-is/Day1.md) | Нулевой прогресс трёх студентов и [журнал наблюдений](areas/analytics-as-is/observations.csv) |
| 6 | [Требования R1–R7](areas/analytics-to-be/requirements.csv) | Требования заказчика (R1–R4), сценарий проверки курса (R5–R7) и гипотезы команды |
| 7 | [Анализ расхождений](areas/analytics-gap/day-01-gap-analysis.md) | Что умеет Moodle и [какие доработки нужны](areas/analytics-gap/gap.csv) |
| 8 | [Архитектура](areas/analytics-architecture/data-ownership.md) | Где хранятся данные и [схема взаимодействия](areas/analytics-architecture/Day4.md#границы-расширения) |
| 9 | [Состав работ](areas/analytics-estimation/Day1.md) | [Операции W1–W9](areas/analytics-estimation/estimate.csv), связанные требования и допущения об API |

</details>
