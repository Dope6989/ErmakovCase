"""Сверка отчётов Moodle после смены порта."""
import json
import re


def read_audit(path):
    try:
        # Windows PowerShell может сохранить перенаправленный вывод в UTF-16.
        data = json.loads(path.read_bytes())
    except (OSError, ValueError) as error:
        raise SystemExit(f'Не удалось прочитать {path}: {error}') from error
    if not isinstance(data, dict):
        raise SystemExit(f'В {path} нужен снимок lab.py audit.')
    return data


def local_port(snapshot):
    match = re.fullmatch(r'http://localhost:([1-9][0-9]{3,4})', str(snapshot.get('url', '')))
    if not match or not 1024 <= int(match[1]) <= 65535:
        raise SystemExit('В отчёте нужен адрес http://localhost с портом от 1024 до 65535.')
    return int(match[1])


def compare(before_path, after_path, expected=None):
    before = read_audit(before_path)
    after = read_audit(after_path)
    ports = local_port(before), local_port(after)
    if expected is not None and ports != expected:
        raise SystemExit(f'Ожидался переход с {expected[0]} на {expected[1]}.')
    if ports[0] == ports[1]:
        raise SystemExit('В двух отчётах один и тот же порт. Сохраните второй снимок после смены порта.')
    keys = (before.keys() | after.keys()) - {'url'}
    diff = sorted(k for k in keys if k not in before or k not in after or before[k] != after[k])
    if diff:
        raise SystemExit('Различия в полях: ' + ', '.join(diff))
    activities = before.get('activities')
    if not before.get('mailpit') or before.get('course') != 'COURSE1' or not isinstance(activities, list):
        raise SystemExit('Нужны настроенная почта и COURSE1 с тремя элементами.')
    if len(activities) != 3 or {a.get('type') for a in activities if isinstance(a, dict)} != {'page', 'quiz', 'assign'}:
        raise SystemExit('Нужны страница, тест и задание.')
    users = before.get('users')
    if not isinstance(users, dict) or not {'anna', 'boris', 'teacher'} <= users.keys():
        raise SystemExit('Не все участники присутствуют.')
    print(f'{ports[0]} → {ports[1]}. Все поля снимка, кроме URL, совпадают. Участников:', len(users))
