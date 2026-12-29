"""Проверка ссылок на файлы комплекта без доступа к сети и без установки Office."""
import re
from pathlib import Path
from urllib.parse import unquote, urlsplit
from xml.etree import ElementTree as ET
from zipfile import BadZipFile, ZipFile

ROOT = Path(__file__).resolve().parents[1]
REPO = 'Dope6989/ErmakovCase'


def target(source, reference):
    """Ссылки на main сверяем по содержимому локальной копии."""
    url = urlsplit(reference)
    path = unquote(url.path)
    if url.netloc:
        if url.hostname == 'github.com' and path.startswith(f'/{REPO}/'):
            match = re.fullmatch(rf'/{REPO}/(?:blob|tree)/main/(.+)', path)
            if not match:
                raise ValueError(f'{source.name} ссылается на другую ветку проекта — {reference}')
            dest = ROOT / match.group(1)
        elif url.hostname == 'raw.githubusercontent.com' and path.startswith(f'/{REPO}/main/'):
            dest = ROOT / path.split('/main/', 1)[1]
        else:
            return 0
    else:
        dest = source.parent / path if path else source
    dest = dest.resolve()
    if not dest.is_relative_to(ROOT) or not dest.exists():
        raise ValueError(f'{source.relative_to(ROOT)} — неверный путь {reference}')
    lines = re.fullmatch(r'L(\d+)(?:-L(\d+))?', url.fragment)
    if lines:
        first, last = lines.groups()
        if not 1 <= int(first) <= int(last or first) <= len(dest.read_bytes().splitlines()):
            raise ValueError(f'{source.name} — неверные номера строк в {reference}')
    elif url.fragment and dest.suffix == '.md':
        headings = re.findall(r'^#{1,6} +(.+)$', dest.read_text(encoding='utf-8'), re.M)
        anchors = {re.sub(r'[^\w -]', '', name.lower()).replace(' ', '-') for name in headings}
        if unquote(url.fragment) not in anchors:
            raise ValueError(f'{source.name} — отсутствует раздел {reference}')
    return 1


def office_links(path):
    count = 0
    try:
        with ZipFile(path) as book:
            if book.testzip():
                raise ValueError(f'Повреждён файл {path.name}.')
            for name in book.namelist():
                if not name.endswith('.rels'):
                    continue
                for item in ET.fromstring(book.read(name)):
                    if item.get('TargetMode') == 'External' and item.get('Type', '').endswith('/hyperlink'):
                        count += target(path, item.attrib['Target'])
    except (BadZipFile, ET.ParseError) as error:
        raise ValueError(f'Не удалось прочитать {path.name}.') from error
    if not count:
        raise ValueError(f'В {path.name} нет ссылок на материалы проекта.')
    return count


def verify_links():
    written = 0
    for doc in [ROOT / 'README.md', *sorted((ROOT / 'areas').rglob('*.md'))]:
        for link in re.findall(r'\]\(([^)]+)\)', doc.read_text(encoding='utf-8')):
            written += target(doc, link)
    start = ROOT / 'START.txt'
    index = re.findall(r'^ +([1-9])\. .+? +(areas/\S+)$', start.read_text(encoding='utf-8'), re.M)
    if [role for role, _ in index] != list('123456789') * 4 or len({file for _, file in index}) != 36:
        raise ValueError('В START.txt нужны девять направлений для каждого из четырёх дней.')
    readme = (ROOT / 'README.md').read_text(encoding='utf-8')
    published = re.findall(r'^\| ([1-9]) \| \[[^]]+\]\((areas/[^)]+)\)', readme, re.M)
    if len(published) != len(index) or set(published) != set(index):
        raise ValueError('Сверьте номера направлений и пути к материалам в README.md и START.txt.')
    worksheet = office_links(ROOT / 'semester-1/worksheet.docx')
    backlog = office_links(ROOT / 'back-tracker.xlsx')
    print(f'Проверены ссылки на файлы проекта. В Markdown — {written}, в рабочем листе — {worksheet}, '
          f'в бэклоге — {backlog}.')
    print(f'В START.txt и README.md совпали все {len(index)} ссылок по направлениям.')
