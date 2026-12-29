## Проверка комплекта сдачи

Пересобрали `check_env.c` в GCC без предупреждений и повторили 16 запусков. Все результаты совпали с ожидаемыми. В рабочем листе есть блок-схема и таблицы с фактическим выводом.

В лист добавили результат командной проверки смены порта с `8080` на `8090`. После смены порта сохранились учётные записи, результат теста и файл задания. [Отчёт о смене порта](https://github.com/Dope6989/ErmakovCase/blob/main/areas/devops-docker/Day3.md)

Подобрали три снимка для сдачи:

- `01-containers.png` показывает Moodle, PostgreSQL и Mailpit в статусе `Up`. [Командный снимок списка контейнеров](https://github.com/Dope6989/ErmakovCase/blob/devops-testing/DAY-1_DOCKER/3.png)
- `02-course1.png` показывает курс `COURSE1` с видео, тестом и заданием. [Командный снимок курса](https://github.com/Dope6989/ErmakovCase/blob/main/evidence/day4/anna-100-course.png)
- `03-mailpit.jpg` показывает тестовое письмо из Moodle в локальном Mailpit.

## Ссылки на GitHub

Проверили отчёты за три дня и два снимка второго дня. Файлы в ветке `devops-testing` совпадают с локальными версиями. [Папка отчётов и снимков](https://github.com/Dope6989/ErmakovCase/tree/devops-testing/areas/devops-testing)

Ссылка из `Day3.md` ведёт к таблице с результатами. Во всех восьми строках `actual` совпадает с `expected`. [Таблица проверок](https://github.com/Dope6989/ErmakovCase/blob/devops-testing/semester-1/cases.csv)
