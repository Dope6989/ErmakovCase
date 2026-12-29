"""Сверка сохранённых замеров третьего дня. К работающему Moodle не обращается."""
import csv
import json
from math import isclose
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DAY = ROOT / 'evidence/day3'


def read(name):
    return json.loads((DAY / (name + '.json')).read_bytes())


def rows(path):
    with (ROOT / path).open(encoding='utf-8-sig', newline='') as stream:
        return list(csv.DictReader(stream, strict=True))


def check(ok, label):
    if not ok:
        raise ValueError('Проверьте ' + label + '.')


def ports():
    from scripts.compare_ports import compare
    compare(DAY / 'docker/before.json', DAY / 'docker/after.json', expected=(8080, 8090))
    initial = read('docker/initial-check')
    raw = initial['before']
    check(raw == initial['after'] and len(raw['users']) == 5 and not raw['grades']
          and any(row[1] == 'lecture.mp4' for row in raw['files']), 'выгрузки PostgreSQL')
    report = read('docker/port-check')
    first, last = report['before'], report['after']
    states = report['stopped']['states']
    check(len(states) == 3 and set(states.values()) == {'exited'}, 'остановку сервисов')
    check(len(first['volumes']) == 3 and len(first['users']) == 5
          and all(first[k] == last[k] for k in ('volumes', 'users', 'quiz', 'assignment'))
          and first['services']['moodle']['id'] != last['services']['moodle']['id'],
          'сохранность томов, пользователей, попытки и работы')
    check(dict(first['audit'], url=last['audit']['url']) == last['audit'], 'снимки курса')
    for key, port in [('before', 8080), ('after', 8090)]:
        record = report[key]
        services, audit = record['services'], record['audit']
        check(set(services) == {'moodle', 'postgres', 'mailpit'}
              and all(s['health'] == 'healthy' and s['state'] == 'running' for s in services.values())
              and record['ports']['moodle'] == [port] and audit['url'] == f'http://localhost:{port}'
              and record['http'] == {'Moodle': 200, 'Mailpit': 200}, 'сервисы на порту ' + str(port))
        quiz, work, download = record['quiz'], record['assignment'], report['downloads'][key]
        check(quiz['state'] == 'finished' and quiz['gradebook_max'] == 5
              and quiz['score'] == quiz['gradebook_score'] == audit['users']['anna']['score'] == 4,
              'оценку Анны')
        check(work['status'] == audit['users']['boris']['submission'] == 'submitted'
              and download['download_matches'] is True and work['bytes'] > 0
              and all(download[k] == work[k] for k in ('student', 'file', 'bytes')), 'вложение Бориса')


def permissions():
    roles = read('settings/roles')
    check(roles['audit']['before'] == roles['audit']['after'], 'отметки до и после проверки прав')
    for name in ('teacher', 'anna', 'boris'):
        teacher = name == 'teacher'
        record = roles['browser_test']['sessions'][name]
        rights = roles['course_permissions']['profiles'][name]['permissions']
        expected = ['anna', 'boris'] if teacher else [name]
        check(record['grades_http'] == 200 and sorted(record['shown_students']) == expected
              and record['editing_control'] is teacher and rights['moodle/grade:edit'] is teacher
              and rights['gradereport/grader:view'] is teacher, 'доступ к оценкам у ' + name)
        if not teacher:
            check(record['group_http'] == 404 and record['group_denied'] is True,
                  'отказ в доступе к общему журналу у ' + name)


def course_restore():
    report = read('course/restore-check')
    result = report['restore']
    original = report['before']['COURSE1']
    restored = report['after']['COURSE1-COPY']
    audit = report['source_audit']
    check(result['source'] == 'COURSE1' and result['restored'] == 'COURSE1-COPY'
          and 'COURSE1-COPY' not in report['before'] and original['id'] != restored['id']
          and restored['visible'] is result['visible'] is False, 'отдельную скрытую копию курса')
    check(original == report['after']['COURSE1'] and audit['unchanged'] is True
          and audit['users_before'] == audit['users_after']
          and audit['users_before']['anna']['score'] == 4
          and audit['users_before']['boris']['submission'] == 'submitted', 'исходный курс')
    counts = ('enrolled', 'roles', 'attempts', 'quiz_results', 'grades', 'completion_records',
              'submissions', 'submission_files')
    check(all(original[k] > 0 and restored[k] == 0 for k in counts)
          and all(result[k] == 0 for k in ('enrolled', 'attempts', 'submissions')),
          'отсутствие зачислений, попыток, оценок, прогресса и работ в копии')
    items = result['contents']
    check(original['tracked'] == restored['tracked'] == ['assign', 'page', 'quiz']
          and original['quiz_maximum'] == restored['quiz_maximum'] == 5
          and original['quiz_questions'] == restored['quiz_questions'] == items['quiz']['questions'] == 5
          and items['completion'] and items['page']['view'] and items['quiz']['grade'] and items['assign']['submit']
          and result['samefile'] is True and items['page']['bytes'] == (ROOT / 'fixtures/demo.mp4').stat().st_size,
          'видео, вопросы теста и условия выполнения в копии')
    first, last = (report['downloads'][k] for k in ('before', 'after'))
    check(first['download_matches'] is last['download_matches'] is True and first['bytes'] > 0
          and all(first[k] == last[k] for k in ('student', 'file', 'bytes'))
          and report['repeated_check']['same_copy_result'] and report['repeated_check']['same_counts_and_course_ids'],
          'вложение исходного курса и повторную проверку копии')
    print('COURSE1-COPY. Материалы сохранены, участников, попыток и отправленных работ нет.')


def player(seconds, ranges, duration):
    check(len(ranges) == 2 and 0 <= ranges[0][0] < ranges[0][1] < ranges[1][0] < ranges[1][1]
          and ranges[1][1] == duration == 120 and isclose(seconds, sum(b - a for a, b in ranges)),
          'воспроизведённые отрезки после перемотки')


def observations():
    end = read('test1-browser')['afterEnd']
    seconds = end['playedSeconds_s']
    player(seconds, [(r['start'], r['end']) for r in end['playedRanges_s']], end['duration_s'])
    check(end['ended'] and isclose(end['playedPct'], 100 * seconds / end['duration_s']), 'долю видео')
    area = 'areas/analytics-as-is/'
    brief = {r['Опыт']: r for r in rows(area + 'observations.csv')}
    details = rows(area + 'day3-observations.csv')
    check(len(details) == 5 and isclose(float(brief['E3']['Воспроизведено (с)']), seconds)
          and isclose(float(details[0]['played_seconds']), seconds)
          and isclose(float(details[0]['played_pct']), end['playedPct'])
          and isclose(float(brief['E3']['Доля ролика (%)']), end['playedPct']), 'время и долю в E3')
    draft, sent = read('moodle-after-draft'), read('moodle-after-submit')
    check(draft['course'] == sent['course'] and draft['course']['shortname'] == 'COURSE1', 'курс')
    control = read('recheck')
    video = control['player']
    player(video['seconds'], video['played'], video['duration'])
    check(video['ended'] and control['download_matches'] is True, 'контрольное воспроизведение и файл')
    cases = [
        ('E3', 'test1', 'seektest', 'page', None, None),
        ('E4', 'test2', 'quiztest', 'quiz', 0, None),
        ('E4b', 'test3', 'fulltest', 'quiz', 5, None),
        ('E5', 'test4', 'worktest', 'assign', None, 'draft'),
        ('E6', 'test4', 'worktest', 'assign', None, 'submitted'),
    ]
    for i, (key, name, probe, item, grade, status) in enumerate(cases, 1):
        source = draft if status == 'draft' else sent
        user = next(r for r in source['profiles'] if r['username'] == name)
        compare = control['draft'] if status == 'draft' else control['after']['users'][probe]
        detail, summary = details[i - 1], brief[key]
        done = int(status != 'draft')
        pct = round(100 * done / 3, 4)
        check(detail['exp_id'] == f'D3-{i}' and detail['profile'] == summary['Профиль'] == name
              and int(detail['items_total']) == user['tracked_items_total'] == 3
              and int(detail['items_completed']) == int(summary['Отметка элемента']) == done
              and done == user['tracked_items_completed'] and control['before']['users'][probe]['percent'] == 0
              and float(summary['Курс после (%)']) == float(detail['moodle_course_progress_pct']) == pct
              and user['computed_course_progress_pct'] == pct and compare['percent'] == round(pct, 2),
              key + ' в таблицах и двух установках Moodle')
        actual = {r['modname']: r['completion_state'] for r in user['activity_states']}
        for activity in ('page', 'quiz', 'assign'):
            flag = done if activity == item else 0
            column = 'assignment' if activity == 'assign' else activity
            check(actual[activity] == compare[activity] == int(detail[column + '_completion']) == flag,
                  key + ' — отметка ' + activity)
        attempts = user['quiz_attempts']
        check(user['quiz_grade'] == compare['score'] == grade
              and (float(detail['quiz_grade']) if detail['quiz_grade'] else None) == grade
              and len(attempts) == compare['attempts'] == int(detail['quiz_attempts']) == int(grade is not None)
              and all(a['state'] == 'finished' and a['sumgrades'] == grade for a in attempts),
              key + ' — попытка и баллы')
        if status:
            work, = user['assignment_submissions']
            check(work['status'] == detail['assignment_status'] == compare['submission'] == status
                  and sum(f['numfiles'] for f in work['files']) == compare['files'] == int(detail['assignment_files']) == 1
                  and compare['assignment_grade'] is None, key + ' — статус и файл')


def estimates(hours):
    path = ROOT / 'areas/analytics-estimation/Day3.md'
    table = [[s.strip() for s in line.strip('|').split('|')]
             for line in path.read_text(encoding='utf-8').splitlines() if line.startswith('|')]
    for label, key in [('W1–W8', 'W1–W8'), ('W1–W8 и W9', 'W1–W9'), ('Только W9', 'W9')]:
        values, = [tuple(map(int, row[2:])) for row in table if row[1] == label]
        check(values == hours[key], 'суммы для ' + label)
    for i in range(1, 9):
        key = 'W' + str(i)
        low, base, high = hours[key]
        row, = [r for r in table if r[0].startswith(key + '.')]
        check(int(row[1]) == high - low
              and float(row[2].rstrip('×').replace(',', '.')) == round(high / low, 2)
              and float(row[3].rstrip('%').replace(',', '.')) == 100 * base / hours['W1–W8'][1],
              'размах и долю для ' + key)


def verify_day_three(hours):
    ports()
    permissions()
    course_restore()
    cases = rows('semester-1/cases.csv')
    check(len(cases) == 8 and all(c['expected'] and c['expected'] == c['actual'] for c in cases),
          'восемь результатов программы в cases.csv')
    observations()
    estimates(hours)
    print('Сверены смена порта, права, восемь строк CSV, опыты E3–E6 и оба варианта шкалы.')
