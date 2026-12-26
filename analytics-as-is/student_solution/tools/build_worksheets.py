"""Build filled copies of the semester worksheets, preserving the originals."""

from __future__ import annotations

import shutil
from pathlib import Path

from docx import Document
from docx.enum.table import WD_ALIGN_VERTICAL
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Inches, Pt, RGBColor
from docx.text.paragraph import Paragraph


ROOT = Path(__file__).resolve().parents[1]
SOURCE = Path(r"C:\Users\Grisaia\Downloads\2_Studentu\2_Студенту")
DATE = "26.12.2026"
GRAY = RGBColor(0x55, 0x55, 0x55)


def style_run(
    run,
    *,
    size: float = 11.5,
    bold: bool = False,
    italic: bool = False,
    font: str = "Times New Roman",
    color: RGBColor | None = None,
) -> None:
    run.font.name = font
    run.font.size = Pt(size)
    run.bold = bold
    run.italic = italic
    if color is not None:
        run.font.color.rgb = color
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.get_or_add_rFonts()
    for attr in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        rfonts.set(qn(attr), font)


def set_cell_margins(cell, top: int = 40, left: int = 70, bottom: int = 40, right: int = 70) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    tc_mar = tc_pr.find(qn("w:tcMar"))
    if tc_mar is None:
        tc_mar = OxmlElement("w:tcMar")
        tc_pr.append(tc_mar)
    for tag, value in (("w:top", top), ("w:left", left), ("w:bottom", bottom), ("w:right", right)):
        node = tc_mar.find(qn(tag))
        if node is None:
            node = OxmlElement(tag)
            tc_mar.append(node)
        node.set(qn("w:w"), str(value))
        node.set(qn("w:type"), "dxa")


def clear_cell(cell):
    for paragraph in list(cell.paragraphs[1:]):
        paragraph._element.getparent().remove(paragraph._element)
    paragraph = cell.paragraphs[0]
    for child in list(paragraph._p):
        if child.tag != qn("w:pPr"):
            paragraph._p.remove(child)
    return paragraph


def set_cell_text(
    cell,
    text: str,
    *,
    size: float = 9.0,
    bold: bool = False,
    italic: bool = False,
    font: str = "Times New Roman",
    align=WD_ALIGN_PARAGRAPH.LEFT,
    color: RGBColor | None = None,
    margin: tuple[int, int, int, int] = (40, 70, 40, 70),
) -> None:
    paragraph = clear_cell(cell)
    paragraph.alignment = align
    fmt = paragraph.paragraph_format
    fmt.space_before = Pt(0)
    fmt.space_after = Pt(0)
    fmt.line_spacing = 1.0
    for index, line in enumerate(text.split("\n")):
        if index:
            br_run = paragraph.add_run()
            style_run(br_run, size=size, font=font)
            br_run.add_break()
        run = paragraph.add_run(line)
        style_run(run, size=size, bold=bold, italic=italic, font=font, color=color)
    cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
    set_cell_margins(cell, *margin)


def add_para_after(
    element,
    doc: Document,
    text: str,
    *,
    size: float = 11.5,
    font: str = "Times New Roman",
    bold: bool = False,
    italic: bool = False,
    bold_prefix: str = "",
    color: RGBColor | None = None,
    left_indent_cm: float = 0.0,
    space_before: float = 0.0,
    space_after: float = 4.0,
) -> Paragraph:
    paragraph = doc.add_paragraph()
    element.addnext(paragraph._p)
    paragraph.style = doc.styles["Normal"]
    fmt = paragraph.paragraph_format
    fmt.left_indent = Cm(left_indent_cm)
    fmt.space_before = Pt(space_before)
    fmt.space_after = Pt(space_after)
    fmt.line_spacing = 1.05
    if bold_prefix and text.startswith(bold_prefix):
        run = paragraph.add_run(bold_prefix)
        style_run(run, size=size, bold=True, italic=italic, font=font, color=color)
        rest = text[len(bold_prefix):]
        if rest:
            run = paragraph.add_run(rest)
            style_run(run, size=size, bold=bold, italic=italic, font=font, color=color)
    else:
        run = paragraph.add_run(text)
        style_run(run, size=size, bold=bold, italic=italic, font=font, color=color)
    return paragraph


def set_para_text(
    paragraph: Paragraph,
    text: str,
    *,
    size: float = 11.5,
    font: str = "Times New Roman",
    bold: bool = False,
    italic: bool = False,
    bold_prefix: str = "",
    color: RGBColor | None = None,
) -> None:
    for child in list(paragraph._p):
        if child.tag != qn("w:pPr"):
            paragraph._p.remove(child)
    fmt = paragraph.paragraph_format
    fmt.space_before = Pt(0)
    fmt.space_after = Pt(4)
    fmt.line_spacing = 1.05
    if bold_prefix and text.startswith(bold_prefix):
        run = paragraph.add_run(bold_prefix)
        style_run(run, size=size, bold=True, italic=italic, font=font, color=color)
        rest = text[len(bold_prefix):]
        if rest:
            run = paragraph.add_run(rest)
            style_run(run, size=size, bold=bold, italic=italic, font=font, color=color)
    else:
        run = paragraph.add_run(text)
        style_run(run, size=size, bold=bold, italic=italic, font=font, color=color)


def find_para(doc: Document, prefix: str) -> Paragraph:
    for paragraph in doc.paragraphs:
        if paragraph.text.strip().startswith(prefix):
            return paragraph
    raise LookupError(f"paragraph not found: {prefix!r}")


def fill_header(doc: Document) -> None:
    table = doc.tables[0]
    set_cell_text(table.cell(0, 1), "[укажите № команды и группу]", size=9.5, italic=True)
    set_cell_text(table.cell(1, 1), "[укажите участников и роли]", size=9.5, italic=True)
    set_cell_text(table.cell(2, 1), DATE, size=9.5)


def mark_personal_fields(doc: Document) -> None:
    for paragraph in doc.paragraphs:
        if paragraph.text.startswith("Кто что делал:"):
            set_para_text(
                paragraph,
                "Кто что делал: ______________________________________________________________ "
                "(заполните индивидуальный вклад)",
                size=11,
            )
            break


def add_answer(doc: Document, question_prefix: str, text: str) -> None:
    question = find_para(doc, question_prefix)
    add_para_after(
        question._p,
        doc,
        "Ответ: " + text,
        size=11,
        bold_prefix="Ответ:",
        left_indent_cm=0.6,
        space_before=1,
        space_after=6,
    )


def build_sem1() -> Path:
    source = SOURCE / "Семестр 1" / "02_Рабочий лист, 1 семестр.docx"
    output = ROOT / "sem1" / "02_Рабочий лист, 1 семестр (заполнен).docx"
    output.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, output)
    doc = Document(output)

    fill_header(doc)
    subtitle = find_para(doc, "Кейс «")
    add_para_after(
        subtitle._p,
        doc,
        "Статус на 26.12.2026: программа на C готова и проверена офлайн. "
        "Docker Desktop в рабочей среде отсутствует, поэтому контейнеры Moodle, PostgreSQL и Mailpit "
        "не запускались; поля, зависящие от стенда, помечены явно.",
        size=9.5,
        italic=True,
        color=GRAY,
        space_before=2,
        space_after=6,
    )

    # 1. Environment.
    env = doc.tables[1]
    env_rows = [
        ("Учебная платформа: сайт Moodle, курсы, пользователи, тесты и оценки."),
        ("База данных: хранит курсы, пользователей и оценки; снаружи не опубликована."),
        (
            "Учебный почтовик: принимает SMTP на порту 1025, показывает письма на "
            "http://localhost:8025; наружу не отправляет."
        ),
    ]
    for row, text in zip(env.rows[1:], env_rows):
        set_cell_text(row.cells[1], text, size=9)
        set_cell_text(row.cells[2], "Не запущен: Docker недоступен", size=8.5)

    questions = doc.tables[2]
    set_cell_text(
        questions.cell(1, 1),
        "Не измерено: Docker Desktop в рабочей среде отсутствует, стенд не запускался.",
        size=9,
    )
    set_cell_text(
        questions.cell(2, 1),
        "По docker-compose: внешний порт 8080 → 8090 и SITE_URL; открывается "
        "http://localhost:8090. Тома (курсы, пользователи, оценки, файлы) сохраняются; "
        "внутренний порт Moodle остаётся 8080, Mailpit — 8025. На стенде не проверено.",
        size=9,
    )
    set_cell_text(
        questions.cell(3, 1),
        "Запуск не выполнялся, поэтому наблюдаемых ошибок не было. На случай сбоев в "
        "инструкции описаны: занятый порт, не запущен Docker, неверный SMTP-адрес, invalidtoken.",
        size=9,
    )

    # 2. Readiness condition.
    condition = find_para(doc, "if (")
    expression = (
        "if (docker == 1 && port >= 1024 && port <= 65535 "
        "&& memory >= 4 && disk >= 10)"
    )
    set_para_text(condition, expression, size=9.5, font="Consolas")
    add_para_after(
        condition._p,
        doc,
        "Словами: Docker установлен (1), порт входит в диапазон 1024…65535 включительно, "
        "памяти не меньше 4 ГБ, свободно на диске не меньше 10 ГБ.",
        size=10.5,
        italic=True,
        color=GRAY,
        left_indent_cm=0.0,
        space_before=1,
        space_after=6,
    )

    # 3. Flowchart. The original empty 1x1 table is used as a frame for the picture.
    flow_cell = doc.tables[3].cell(0, 0)
    flow_cell.text = ""
    paragraph = flow_cell.paragraphs[0]
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    paragraph.paragraph_format.space_before = Pt(2)
    paragraph.paragraph_format.space_after = Pt(2)
    picture_run = paragraph.add_run()
    picture_run.add_picture(str(ROOT / "sem1" / "blok-shema.png"), width=Inches(6.15))
    caption = flow_cell.add_paragraph()
    caption.alignment = WD_ALIGN_PARAGRAPH.LEFT
    caption.paragraph_format.space_before = Pt(4)
    caption.paragraph_format.space_after = Pt(4)
    run = caption.add_run(
        "Порядок (первая сработавшая причина): ввод/допустимость → ERROR; docker = 0 → no docker; "
        "порт вне 1024…65535 → bad port; memory < 4 → low memory; disk < 10 → low disk; иначе READY. "
        "ERROR завершает программу с кодом 1, READY и NOT READY — с кодом 0."
    )
    style_run(run, size=9)

    # 4. Platform setup.
    setup = doc.tables[4]
    plans = {
        1: "Не проверялось. План: Language packs → установить ru → выбрать язык в меню.",
        2: "Не проверялось. План: курс COURSE1 + Page с lecture.mp4 + тест из 5 вопросов.",
        3: "Не проверялось. План: users.csv, разделитель «,», UTF-8; студенты зачислены на COURSE1.",
        4: (
            "Не проверялось. План: SMTP mailpit:1025 без логина и пароля; тест письма "
            "на anna@example.com → http://localhost:8025."
        ),
    }
    for index, plan in plans.items():
        set_cell_text(setup.cell(index, 1), "Нет (Docker недоступен)", size=8.5)
        set_cell_text(setup.cell(index, 2), plan, size=8.5)

    # 5. Think.
    add_answer(
        doc,
        "1.\tПочему",
        "Внутри контейнера Moodle localhost — это сам контейнер Moodle, а не соседний контейнер. "
        "Mailpit работает отдельно; Docker Compose даёт ему имя сервиса mailpit, по которому "
        "Moodle обращается к SMTP-порту 1025.",
    )
    add_answer(
        doc,
        "2.\tЧто пропадёт",
        "Исчезнет сам контейнер Moodle и его временный слой (незаписанные в тома изменения, логи "
        "контейнера). Останутся образ, контейнеры postgres и mailpit (если их не удаляли) и тома: "
        "html (файлы Moodle), data (moodledata: загруженные файлы и кэш), db (PostgreSQL с курсами, "
        "пользователями, оценками). После docker compose up Moodle пересоздаётся и продолжает "
        "работать с теми же данными. Если удалить и тома (down -v), данные пропадут.",
    )
    add_answer(
        doc,
        "3.\tЧем",
        "«Больше 1024» — строго больше: 1024 не подходит, допустимы 1025…65535. "
        "«Не меньше 1024» — больше или равно: 1024 подходит, допустимы 1024…65535. "
        "По условию задачи нужен вариант «не меньше 1024» (>= 1024).",
    )

    mark_personal_fields(doc)
    doc.save(output)
    return output


def build_sem2() -> Path:
    source = SOURCE / "Семестр 2" / "02_Рабочий лист, 2 семестр.docx"
    output = ROOT / "sem2" / "02_Рабочий лист, 2 семестр (заполнен).docx"
    output.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, output)
    doc = Document(output)

    fill_header(doc)
    subtitle = find_para(doc, "Кейс «")
    add_para_after(
        subtitle._p,
        doc,
        "Статус на 26.12.2026: Java-клиент готов и проверен офлайн (10 тестов). Реальные Moodle и "
        "Open edX не запускались: в рабочей среде нет Docker, адрес и логин Open edX не предоставлены, "
        "внешняя сеть недоступна. Стендовые поля ниже помечены явно.",
        size=9.5,
        italic=True,
        color=GRAY,
        space_before=2,
        space_after=6,
    )

    # 1. Connection table.
    connection = doc.tables[1]
    set_cell_text(
        connection.cell(1, 1),
        "http://localhost:8090/webservice/rest/server.php?moodlewsrestformat=json"
        "&wsfunction=core_course_get_courses\n"
        "(порт 8090 после шага 3; wstoken добавляется отдельно)",
        size=7.5,
        font="Consolas",
    )
    set_cell_text(
        connection.cell(1, 2),
        "http://<адрес-Open-edX>/api/courses/v1/courses/?page_size=100",
        size=7.5,
        font="Consolas",
    )
    set_cell_text(connection.cell(2, 1), "Да — wstoken (токен веб-службы)", size=9)
    set_cell_text(connection.cell(2, 2), "Нет", size=9)
    set_cell_text(connection.cell(3, 1), "fullname", size=10, font="Consolas")
    set_cell_text(connection.cell(3, 2), "name", size=10, font="Consolas")
    set_cell_text(
        connection.cell(4, 1),
        "Не измерено на стенде. По заданию ожидается 2: главная страница MY-LMS и COURSE1.",
        size=8.5,
    )
    set_cell_text(
        connection.cell(4, 2),
        "Не измерено: зависит от курсов на сервере; в офлайн-макете — 2.",
        size=8.5,
    )

    # 2. Failures table.
    failures = doc.tables[2]
    success = (
        "Moodle: OK, courses 2\n"
        "  - MY-LMS\n"
        "  - Программирование — COURSE1\n"
        "Open edX: OK, courses 2\n"
        "  - Основы программирования\n"
        "  - Учебная платформа"
    )
    invalid_token = (
        "Moodle: FAILED, invalid token\n"
        "Open edX: OK, courses 2\n"
        "  - Основы программирования\n"
        "  - Учебная платформа"
    )
    stopped = (
        "Moodle: FAILED, no connection\n"
        "Open edX: OK, courses 2\n"
        "  - Основы программирования\n"
        "  - Учебная платформа"
    )
    for row_index, text in ((1, success), (2, invalid_token), (3, stopped)):
        set_cell_text(failures.cell(row_index, 1), text, size=8, font="Consolas", margin=(30, 50, 30, 50))
        set_cell_text(failures.cell(row_index, 2), "Да (офлайн-макет)", size=8.5)

    add_para_after(
        failures._tbl,
        doc,
        "∗ Реальные Moodle и Open edX в этом сеансе недоступны (Docker отсутствует, адрес и логин "
        "Open edX не выданы, внешняя сеть недоступна). Вывод в таблице — результат офлайн-проверки "
        "против локального HTTP-макета; он подтверждает логику клиента, а не настройку платформ. "
        "Полный вывод и команды — в student_solution/sem2/test_evidence.txt.",
        size=9,
        italic=True,
        color=GRAY,
        space_before=3,
        space_after=6,
    )

    # 3. Comparison table.
    comparison = doc.tables[3]
    rows = [
        (
            "3 контейнера: moodle, postgres, mailpit; RAM не измерена.",
            "5",
            "Стенд не предоставлен; точно не измерено. Типовой Tutor — много сервисов и больше RAM.",
            "2",
        ),
        (
            "Один docker compose up + настройка в веб-интерфейсе.",
            "5",
            "Локальный Tutor ставится дольше; в кейсе выдан готовый внешний стенд.",
            "2",
        ),
        (
            "Курс, Page с видео и тест из 5 вопросов — в веб-интерфейсе.",
            "4",
            "Studio: разделы, видео (загрузка/кодирование или ссылка) и тест — больше действий.",
            "3",
        ),
        (
            "Пакет ru устанавливается из Language packs (по инструкции).",
            "5",
            "Локализация есть, но полнота зависит от версии и компонентов; не проверено.",
            "3",
        ),
        (
            "Page засчитывается по просмотру страницы; секунды видео и перемотка не отслеживаются.",
            "2",
            "Плеер отслеживает завершение видео; перемотка в конец не проверена.",
            "4",
        ),
        (
            "REST + токен; core_course_get_courses; invalidtoken приходит в JSON при HTTP 200.",
            "3",
            "Публичный GET без токена; поле name; ошибки — HTTP-кодом.",
            "5",
        ),
    ]
    for row_index, (m_fact, m_score, o_fact, o_score) in enumerate(rows, start=1):
        set_cell_text(comparison.cell(row_index, 1), m_fact, size=8, margin=(30, 50, 30, 50))
        set_cell_text(
            comparison.cell(row_index, 2),
            m_score,
            size=9,
            bold=True,
            align=WD_ALIGN_PARAGRAPH.CENTER,
            margin=(30, 30, 30, 30),
        )
        set_cell_text(comparison.cell(row_index, 3), o_fact, size=8, margin=(30, 50, 30, 50))
        set_cell_text(
            comparison.cell(row_index, 4),
            o_score,
            size=9,
            bold=True,
            align=WD_ALIGN_PARAGRAPH.CENTER,
            margin=(30, 30, 30, 30),
        )
    totals = comparison.rows[7]
    set_cell_text(totals.cells[1], "10+10+12+10+4+9", size=8, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER)
    set_cell_text(totals.cells[2], "55", size=10, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER)
    set_cell_text(totals.cells[3], "4+4+9+6+8+15", size=8, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER)
    set_cell_text(totals.cells[4], "46", size=10, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER)

    add_para_after(
        comparison._tbl,
        doc,
        "Оценки 1–5 — предварительные экспертные, не результат инструментальных замеров. "
        "Число контейнеров Moodle взято из docker-compose; RAM (docker stats), время создания курса, "
        "тест перемотки и доступ к Open edX не проверялись. После реальных опытов баллы и итог "
        "нужно обновить.",
        size=9,
        italic=True,
        color=GRAY,
        space_before=3,
        space_after=6,
    )

    # 4. Recommendation.
    set_para_text(
        find_para(doc, "Мы советуем:"),
        "Мы советуем: Moodle (предварительно, по таблице выше), потому что:",
        size=11,
        bold_prefix="Мы советуем:",
    )
    set_para_text(
        find_para(doc, "1.\t____"),
        "1.\tMoodle набирает 55 из 70 против 46: проще локальный запуск "
        "(3 контейнера, один docker compose) и русский язык.",
        size=11,
    )
    set_para_text(
        find_para(doc, "2.\t____"),
        "2.\tДля небольшого учебного курса важнее быстрый старт и простая настройка; более простой "
        "API Open edX без токена не перекрывает отставание по остальным весам.",
        size=11,
    )
    set_para_text(
        find_para(doc, "Когда лучше выбрать другую платформу:"),
        "Когда лучше выбрать другую платформу: когда нужны массовый MOOC, встроенная аналитика "
        "видео, публичный API без ключа и масштаб на большую аудиторию — тогда Open edX; также "
        "если готовый сервер уже есть и локальная установка не требуется.",
        size=11,
        bold_prefix="Когда лучше выбрать другую платформу:",
    )

    # 5. Think.
    add_answer(
        doc,
        "1.\tЧто пришлось",
        "Добавить класс, реализующий Lms (getName и getCourses), и одну строку "
        "platforms.add(new ThirdLms(...)). Цикл for и обработка LmsException в Main не меняются. "
        "Если третьей платформе нужны свои параметры, придётся расширить разбор args.",
    )
    add_answer(
        doc,
        "2.\tПочему токен",
        "Токен — секрет, дающий доступ к API. Если он в коде, то попадёт в репозиторий, архив, "
        "снимок экрана или чат; после утечки им сможет воспользоваться другой человек. Токен "
        "передают через аргумент командной строки или переменную окружения/хранилище секретов, "
        "не коммитят и при утечке отзывают. В сдаваемых файлах токена нет.",
    )
    add_answer(
        doc,
        "3.\tИзменится",
        "При наших предварительных оценках — нет. Moodle: 55 − 5·2 + 5·5 = 70; "
        "Open edX: 46 − 2·2 + 2·5 = 52. Moodle остаётся впереди; вывод нужно пересчитать "
        "после реальных замеров.",
    )

    mark_personal_fields(doc)
    doc.save(output)
    return output


def main() -> None:
    print(build_sem1())
    print(build_sem2())


if __name__ == "__main__":
    main()
