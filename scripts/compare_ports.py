"""Сверка отчётов Moodle после смены порта."""
import json


def read_audit(path):
    try:
        # Windows PowerShell может сохранить перенаправленный вывод в UTF-16.
        data = json.loads(path.read_bytes())
    except (OSError, ValueError) as error:
        raise SystemExit(f'Не удалось прочитать {path}: {error}') from error
    if not isinstance(data, dict):
        raise SystemExit(f'В {path} нужен снимок lab.py audit.')
    return data


def compare(before_path, after_path):
    before = read_audit(before_path)
    after = read_audit(after_path)
    if (before.get('url'), after.get('url')) != ('http://localhost:8080', 'http://localhost:8090'):
        raise SystemExit('Ожидался переход с 8080 на 8090.')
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
    print('8080 → 8090. Все поля снимка, кроме URL, совпадают. Участников:', len(users))
