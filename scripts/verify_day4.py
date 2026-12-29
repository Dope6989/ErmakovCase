"""Сверка данных четвёртого дня без подключения к Moodle и видеопорталу."""
import json
from datetime import datetime
from pathlib import Path

from scripts.status import control_letter
from scripts.verify_day3 import check, rows
from scripts.verify_submission import verify_links

ROOT = Path(__file__).resolve().parents[1]
DAY = ROOT / 'evidence/day4'
ITEMS = ('page', 'quiz', 'assign')


def read(name):
    return json.loads((DAY / (name + '.json')).read_bytes())


def stamp(value):
    return datetime.fromisoformat(value.replace('Z', '+00:00'))


def fresh_start():
    data = read('docker/fresh-start')
    name = data['project']
    check(data['before'] == {'containers': [], 'networks': [], 'volumes': []}
          and sorted(data['volumes']) == [name + suffix for suffix in ('_data', '_db', '_html')]
          and stamp(data['started_utc']) < stamp(data['ready_utc']) <= stamp(data['checked_utc']),
          'отдельный проект и тома при чистом запуске')
    services = data['services']
    check(set(services) == {'moodle', 'mailpit', 'postgres'} and data['config_valid']
          and all(s['state'] == 'running' and s['health'] == 'healthy' for s in services.values())
          and data['postgres'].endswith('accepting connections'), 'готовность новой копии')
    audit = data['audit']
    for service, path in [('moodle', '/login/index.php'), ('mailpit', '/')]:
        origin = 'http://localhost:' + data['ports'][service].rsplit(':', 1)[1]
        check(data['http'].get(origin + path) == 200 and (service != 'moodle' or origin == audit['url']),
              'порт и ответ HTTP для ' + service)
    check(data['settings_passed'] == 15 and audit['course'] == 'COURSE1'
          and audit['users']['teacher']['roles'] == ['editingteacher']
          and all(u['roles'] == ['student'] and u['percent'] == 0 and u['score'] is None
                  and not u['submission'] for u in (audit['users']['anna'], audit['users']['boris'])),
          'начальное состояние COURSE1')
    items = {a['type']: a for a in audit['activities']}
    check(int(items['page']['mp4bytes']) == (ROOT / 'fixtures/demo.mp4').stat().st_size
          and items['quiz']['questions'] == items['quiz']['maximum'] == 5 and items['assign']['submit'],
          'видео, тест и задание в новой копии')


def settings():
    record = read('settings/restart')
    before, stopped, after = (record[k] for k in ('before', 'stopped', 'after'))
    for part in (before, after):
        services = part['services']
        check(set(services) == {'mailpit', 'moodle', 'postgres'}
              and all(s['state'] == 'running' and s['health'] == 'healthy' for s in services.values())
              and part['http'] == {'Moodle': 200, 'Mailpit': 200}, 'сервисы при перезапуске')
    check(set(stopped['services']) == set(before['services']), 'список остановленных сервисов')
    for name in before['services']:
        off = stopped['services'][name]
        check(off['state'] == 'exited' and before['services'][name]['started_utc'] == off['started_utc']
              < off['stopped_utc'] < after['services'][name]['started_utc'], 'перезапуск ' + name)
    check(before['settings'][1:] == after['settings'][1:]
          and sum(s.startswith('[OK]') for s in after['settings']) == 15
          and before['audit'] == after['audit'] and after['audit']['language'] == 'ru'
          and after['audit']['completion'] and after['audit']['mailpit'], 'сохранность настроек и курса')
    profiles = record['browser']['profiles']
    check(set(profiles) == {'admin', 'teacher', 'anna', 'boris'}
          and record['browser']['accept_language'].startswith('en')
          and all(p['http'] == 200 and p['login_lang'] == p['dashboard_lang'] == 'ru'
                  and p['menu'] == 'Личный кабинет' for p in profiles.values()), 'язык четырёх профилей')
    mail = record['mailpit']
    previous = read('../day2/settings-mailpit')['mailpit']['id']
    received = stamp(mail['created_utc'])
    check(mail['messages_before'] == 0 and mail['messages_after'] == mail['matching_new'] == 1
          and mail['id'] and mail['id'] != previous == mail['id_day2'] and not mail['cc'] and not mail['bcc']
          and control_letter(mail['subject'], mail['to'], mail['text'])
          and stamp(after['observed_utc']) <= stamp(mail['started_utc']) <= received <= stamp(mail['finished_utc'])
          and received == stamp(mail['created_local']), 'новое письмо после перезапуска')


def marks(report, name):
    row, = [r for r in report['rows'] if name + '@example.com' in r['text'].split()]
    icons = [im['src'].rsplit('/', 1)[-1] for cell in row['cells'] for im in cell['images']]
    check(len(icons) == 3 and set(icons) <= {'completion-auto-y', 'completion-auto-n'},
          'значки выполнения в отчёте преподавателя для ' + name)
    return [int(icon.endswith('-y')) for icon in icons]


def compare(stage, flags, score, status):
    user = stage['moodle']
    check(stage['teacher'] == flags == [user[k] for k in ITEMS]
          and stage['student'] == 100 * sum(flags) // 3 and user['percent'] == round(100 * sum(flags) / 3, 2)
          and user['score'] == score and user['submission'] == status, 'отчёт, карточку и контрольный замер')


def course_reports():
    data = read('course/comparison')
    start, player = data['initial'], data['lecture']
    check(data['course'] == 'COURSE1' and [start[k] for k in ITEMS] == [0, 0, 0]
          and start['percent'] == 0 and start['score'] is start['submission'] is None
          and player['paused'] and player['play_events'] == player['played'] == player['time'] == 0,
          'начальное состояние курса и плеера')
    finished = stamp(data['five']['record']['finished_at'])
    previous = finished
    for key, maximum, grade, sent in [('five', 5, 4, 0), ('ten', 10, 8, 0), ('sent', 10, 8, 1)]:
        stage = data[key]
        record, user = stage['record'], stage['moodle']
        observed = stamp(stage['observed_utc'])
        check(previous < observed and stage['course'] == data['course']
              and stage['courseid'] == data['five']['courseid'] and stage['student'] == 'anna'
              and stage['teacher'] == 'teacher' and stage['teacher_role'] == 'editingteacher',
              'курс, роли и порядок замеров ' + key)
        previous = observed
        check(record['attempt'] == 1 and stamp(record['finished_at']) == finished
              and record['raw_score'] == 4 and record['raw_maximum'] == 5
              and record['scale'] == maximum and record['quiz_grade'] == user['score'] == grade
              and record['assignment_grade'] is None and stage['grader'] == [f'{grade},00', '-', f'{grade},00'],
              'одну попытку теста и оценки в журнале ' + key)
        check(stage['teacher_marks'] == [user[k] for k in ITEMS] == [1, 1, sent]
              and record['submitted'] == sent and user['submission'] == ('submitted' if sent else None)
              and user['percent'] == round(100 * (2 + sent) / 3, 2)
              and stage['student_percent'] == int(user['percent']), 'карточку и отметки выполнения ' + key)
    check(data['draft'] == dict(data['ten']['moodle'], submission='draft'), 'статус черновика')
    restored = data['restored']
    check(restored['maximum'] == restored['gradebook_max'] == 5
          and restored['anna'] == dict(data['sent']['moodle'], score=4), 'возврат шкалы теста к 5 баллам')


def observations():
    evidence = read('browser-day4-observations')
    anna = evidence['anna']
    initial = read('../day2/moodle-day2-state')
    source = read('moodle-day4-state')
    people = {user['username']: user for user in source['profiles']}
    original = next(row for row in initial['profiles'] if row['username'] == 'anna')
    prior = read('../day3/moodle-after-submit')
    check(initial['course'] == source['course'] == prior['course'] and source['course']['shortname'] == 'COURSE1'
          and source['tracked_items_total'] == 3 and set(people) == {'anna', 'test1', 'test2', 'test3', 'test4'}
          and original['userid'] == people['anna']['userid']
          and original['activity_states'][0] == people['anna']['activity_states'][0]
          and all(people[p['username']]['activity_states'] == p['activity_states'] for p in prior['profiles']),
          'связь отметок с опытами E1 и E3–E6')
    player = next(r['playerAfterOpen'] for r in read('../day2/browser-day2-observations') if r['profile'] == 'anna')
    check(not player['playedRanges_s'] and player['playedSeconds_s'] == 0 and player['paused']
          and not anna['lecturePageOpenedInDay4Session'] and len(anna['visitedPages']) == 8
          and anna['videoElementsSeenInDay4Session'] == anna['player_time_s_in_day4_session'] == 0
          and all(not p['videoElements'] and '/mod/page/' not in p['url'] for p in anna['visitedPages']),
          'отсутствие повторного открытия лекции и воспроизведения')
    # В первом опыте на этапе 66% есть карточка, но нет снимка отчёта. Сверяем время с Moodle.
    before, middle, after = [stamp(s['observedAt']) for s in anna['scales']]
    completed = {a['modname']: stamp(a['timemodified_utc']) for a in people['anna']['activity_states']}
    attempt, = people['anna']['quiz_attempts']
    check(completed['page'] < before < completed['quiz'] <= middle < stamp(anna['draft']['observedAt'])
          < completed['assign'] <= after and attempt['state'] == 'finished' and attempt['sumgrades'] == 5,
          'порядок зачёта страницы, теста и отправки работы в E7')
    work, = people['anna']['assignment_submissions']
    attachment, = work['files']
    check(work['status'] == 'submitted' and attachment['filename'] == 'anna-answer.txt'
          and attachment['filesize'] == (DAY / 'anna-answer.txt').stat().st_size
          and any('Draft (not submitted)' in x for x in anna['draft']['relevant']), 'черновик и файл Анны')

    brief, = [r for r in rows('areas/analytics-as-is/observations.csv') if r['Опыт'] == 'E7']
    check(brief['Профиль'] == 'anna' and float(brief['Курс до (%)']) == original['computed_course_progress_pct']
          and float(brief['Воспроизведено (с)']) == float(brief['Доля ролика (%)']) == 0
          and int(brief['Отметка элемента']) == 1 and float(brief['Курс после (%)']) == 100, 'строку E7')
    records = rows('areas/analytics-as-is/day4-observations.csv')
    cards = anna['scales'] + evidence['studentScales']
    check(len(records) == len(cards) == 7, 'семь наблюдений за четвёртый день')
    control = read('recheck')
    stages = control['stages']
    check([s['name'] for s in stages] == ['initial', 'page', 'quiz', 'draft', 'submitted']
          and control['lecture_visits'] == 1 and control['play_events'] == 0 and control['download_matches']
          and control['player'] == {'duration': 120, 'time': 0, 'paused': True, 'played': [], 'error': None}
          and control['initial'] == stages[0]['moodle'] and control['course'] == source['course']['shortname']
          and stamp(control['started']) < stamp(control['finished']), 'непрерывный проход E7 с нуля')
    compare(stages[0], [0, 0, 0], None, None)
    compare(stages[3], [1, 1, 0], 5, 'draft')

    reports = evidence['teacherReports']
    controls = control['controls']
    cases = [
        ('D4-0', 'anna', stages[1], [1, 0, 0], None, None),
        ('D4-1', 'anna', stages[2], [1, 1, 0], 5, None),
        ('D4-2', 'anna', stages[4], [1, 1, 1], 5, 'submitted'),
        ('D4-T1', 'test1', controls['seektest'], [1, 0, 0], None, None),
        ('D4-T2', 'test2', controls['quiztest'], [0, 1, 0], 0, None),
        ('D4-T3', 'test3', controls['fulltest'], [0, 1, 0], 5, None),
        ('D4-T4', 'test4', controls['worktest'], [0, 0, 1], None, 'submitted'),
    ]
    for row, card, (key, name, measured, flags, score, status) in zip(records, cards, cases):
        compare(measured, flags, score, status)
        total = sum(flags)
        pct = round(100 * total / 3, 4)
        display = f'{100 * total // 3}% complete'
        check(key == row['exp_id'] and name == row['profile'] == card['username']
              and [int(row[k + '_completion']) for k in ('page', 'quiz', 'assignment')] == flags
              and (float(row['quiz_grade']) if row['quiz_grade'] else None) == score
              and (row['assignment_status'] or None) == status
              and int(row['items_completed']) == total and int(row['items_total']) == 3
              and float(row['moodle_course_progress_pct']) == pct
              and row['mycourses_display'] == display and display in card['relevant']
              and (ROOT / card['screenshot']).is_file(), 'таблицу и карточку ' + key)
        if name == 'anna':
            check(row['player_time_day4_s'] == row['video_elements_seen'] == '0', 'плеер в ' + key)
        if key == 'D4-1':
            check(row['teacher_report_matches'] == 'not_captured', 'источник промежуточного отчёта')
            continue
        if key != 'D4-2':
            check(marks(reports['before'], name) == flags, 'первый отчёт для ' + name)
        if key != 'D4-0':
            check(marks(reports['after'], name) == flags, 'второй отчёт для ' + name)
        user = original if key == 'D4-0' else people[name]
        states = {a['modname']: a['completion_state'] for a in user['activity_states']}
        check(row['teacher_report_matches'] == 'yes' and [states[k] for k in ITEMS] == flags
              and user['tracked_items_completed'] == total and user['tracked_items_total'] == 3
              and user['computed_course_progress_pct'] == pct and user['quiz_grade'] == score,
              'выгрузку Moodle для ' + key)


def markdown_rows(path):
    return [[s.strip() for s in line.strip('|').split('|')]
            for line in (ROOT / path).read_text(encoding='utf-8').splitlines() if line.startswith('|')]


def estimates(hours):
    table = markdown_rows('areas/analytics-estimation/Day4.md')
    for key in ('W1–W8', 'W1–W9', 'W9'):
        values, = [tuple(map(int, row[2:])) for row in table if len(row) == 5 and row[1] == key]
        check(values == hours[key], 'оценку ' + key)
    codes = []
    for row in table:
        if len(row) == 3 and row[0].startswith('W'):
            group = row[0].split(' и ')
            codes.extend(group)
            check(int(row[2]) == sum(hours[k][1] for k in group), 'смету для ' + row[0])
    check(codes == [f'W{k}' for k in range(1, 10)], 'состав работ по схеме интеграции')


def gap(hours):
    register = rows('areas/analytics-to-be/requirements.csv')
    requirements = [r['ID'] for r in register]
    acceptance = [row for row in markdown_rows('areas/analytics-to-be/Day4.md') if row[0].startswith('R')]
    check([row[0] for row in acceptance] == requirements
          and all(len(row) == 4 and all(row) for row in acceptance)
          and all(r['Источник'] and r['Критерий приёмки'] for r in register),
          'источники и критерии приёмки R1–R7')
    works = {r['ID']: r['Требования'].split() for r in rows('areas/analytics-estimation/estimate.csv')}
    matrix = rows('areas/analytics-gap/gap.csv')
    table = markdown_rows('areas/analytics-gap/day-04-gap-analysis.md')
    check([r['ID'] for r in matrix] == requirements == [f'R{i}' for i in range(1, 8)],
          'перечень требований R1–R7')
    for row in matrix:
        key = row['ID']
        expected = [code for code, ids in works.items() if key in ids]
        summary, = [r for r in table if r[0].startswith(key + '.')]
        check(row['Работы W'].split() == summary[-1].split() == expected, 'работы для ' + key)
        for ref in row['Доказательство'].split(' | '):
            check((ROOT / ref.partition('#')[0]).is_file(), 'ссылку в матрице для ' + key)
    for key, effort in hours.items():
        line, = [r for r in table if r[0] == key]
        check(tuple(map(int, line[3:])) == effort, 'часы в матрице для ' + key)
        if key in works:
            check(line[2].split() == works[key] and set(works[key]) <= set(requirements),
                  'требования в смете для ' + key)


def verify_day_four(hours):
    fresh_start()
    settings()
    course_reports()
    observations()
    estimates(hours)
    gap(hours)
    verify_links()
    print('Одна попытка дала 4 из 5 и 8 из 10. После отправки задания прогресс вырос с 66% до 100%.')
    print('Сверены чистый запуск, перезапуск, язык, письмо, опыт E7, матрица R1–R7 и смета W1–W9.')
    print('При 0 с воспроизведения зачтены 3 из 3 элементов.')
