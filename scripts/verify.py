"""Проверка предварительных снимков Moodle и текущих настроек. Вызываются через lab.py."""
import csv
import json
from datetime import datetime
from math import isclose
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / 'evidence' / 'baseline'


def load(name):
    return json.loads((EVIDENCE/(name+'.json')).read_text(encoding='utf-8'))
def require(condition,message):
    if not condition:
        raise ValueError(message)
def verify_snapshot(file,user,flags,score=None,state=None):
    raw=load(file)
    require(raw['course']=='COURSE1' and raw['completion'],file+' — курс')
    row=raw['users'][user]
    actual=tuple(row[x] for x in ('page','quiz','assign'))
    require(actual==flags,file+' — отметки '+user)
    require(isclose(row['percent'],100*sum(flags)/3,abs_tol=0.005),file+' — прогресс')
    require(row['score']==score and row['submission']==state,file+' — результат '+user)
    return row['percent']
def video(action,user):
    player=load(action+'-player')
    end=player['end']
    require(player['who']==user and player['action']==action,action+' — неверный профиль')
    require(player['start']['time']==0 and player['start']['paused'] and not player['start']['played'],action+' — начало')
    duration=end['duration']
    require(duration>0 and not end['error'] and end['rate']==1,action+' — плеер')
    events=[e[0] for e in end['events']]
    length=0
    last=0
    for start,stop in end['played']:
        require(last<=start<stop<=duration+0.01,action+' — отрезки')
        length+=stop-start
        last=stop
    if action=='open':
        require(length==0 and end['paused'] and end['time']==0 and 'play' not in events,action)
    elif action=='full':
        require(isclose(length,duration,abs_tol=.05) and 'seeking' not in events and end['ended'],action)
    elif action=='seek':
        require('seeked' in events and end['ended'] and len(end['played'])==2 and length<duration,action)
    pct=verify_snapshot(action,user,(1,0,0))
    print(f'{action}: {length:.3f} с из {duration:.3f} с, {100*length/duration:.2f}% ролика, {pct:.2f}% курса')

def experiments():
    for name in ('anna','boris'):
        verify_snapshot('baseline',name,(0,0,0))
    for name in ('seektest','worktest','quiztest'):
        verify_snapshot('full',name,(0,0,0),state='new' if name=='worktest' else None)
    for action,name in [('open','anna'),('full','boris'),('seek','seektest')]:
        video(action,name)
    verify_snapshot('draft','worktest',(0,0,0),state='draft')
    verify_snapshot('submitted','worktest',(0,0,1),state='submitted')
    verify_snapshot('saved','quiztest',(0,0,0))
    verify_snapshot('zero','quiztest',(0,1,0),score=0)
    verify_snapshot('correct','anna',(1,1,0),score=5)
    verify_snapshot('anna-draft','anna',(1,1,0),score=5,state='draft')
    verify_snapshot('anna-sent','anna',(1,1,1),score=5,state='submitted')
    print('Отметки, баллы, статусы отправки и доли курса согласованы.')


def validate(data, expected_url=None):
    errors=[]
    if expected_url is not None and data.get('url') != expected_url:
        errors.append(f'Адрес Moodle не совпадает с {expected_url}. Проверьте PORT и выполните python3 lab.py up.')
    if not data['mailpit'] or data['course']!='COURSE1' or not data['completion'] or data['language']!='ru':
        errors.append('Проверьте курс, отслеживание, язык и SMTP.')
    users=data['users']
    for name,role in [('anna','student'),('boris','student'),('teacher','editingteacher')]:
        u=users.get(name,{})
        if u.get('roles')!=[role] or u.get('lang')!='ru':
            errors.append('Проверьте язык и роль '+name)
    items={item['type']:item for item in data['activities']}
    if len(data['activities'])!=3 or set(items)!={'page','quiz','assign'}:
        errors.append('Нужны страница, тест и задание с отслеживанием.')
    else:
        if not items['page']['view'] or int(items['page']['mp4bytes'])<=0:
            errors.append('Проверьте прикреплённое видео и условие просмотра.')
        quiz = items['quiz']
        if not quiz['grade'] or quiz['questions'] != 5:
            errors.append('Проверьте число вопросов и зачёт теста.')
        # В снимках первого дня сохранено только число вопросов.
        if 'points' in quiz:
            points, total = quiz['points'], quiz['raw_total']
            maximum, journal = quiz['maximum'], quiz['gradebook_max']
            print(f'Тест. Сумма за вопросы — {total:g}, максимум за тест — {maximum:g}, в журнале — {journal:g}.')
            if len(points) != quiz['questions'] or total <= 0 or not isclose(sum(points), total, abs_tol=0.00001):
                errors.append('Проверьте баллы за отдельные вопросы и их сумму.')
            if maximum <= 0 or not isclose(maximum, journal, abs_tol=0.00001):
                errors.append('Проверьте шкалу итоговой оценки в тесте и журнале.')
            if points != [1] * 5 or maximum != 5:
                print('Шкала отличается от примера в репозитории. В нём пять вопросов по баллу, максимум за тест — 5.')
        if not items['assign']['submit']:
            errors.append('Отправка задания должна влиять на выполнение.')
    if errors:
        raise SystemExit('\n'.join(errors))
    print('COURSE1: язык, роли, выполнение, видео, 5 вопросов и задание проверены.')

def verify_day_one():
    day = ROOT / 'evidence' / 'day1'
    course = json.loads((day / 'course.json').read_text(encoding='utf-8'))
    validate(course)
    roster = ROOT / 'areas' / 'devops-course' / 'enrolments.csv'
    with roster.open(encoding='utf-8-sig', newline='') as stream:
        rows = list(csv.reader(stream, strict=True))[1:]
    require(len(rows) == 3 and all(len(row) == 6 for row in rows)
            and {row[0] for row in rows} == {'teacher', 'anna', 'boris'},
            'Нужны три разных участника из CSV.')
    for login, source, shortname, expected, actual, active in rows:
        require(source == shortname == course['course'] and active == 'Да'
                and [actual] == [expected] == course['users'][login]['roles'],
                'Расхождение в зачислении ' + login)

    zero = day / 'zero-progress'
    report = json.loads((zero / 'moodle-baseline.json').read_text(encoding='utf-8-sig'))
    browser = json.loads((zero / 'browser-observations.json').read_text(encoding='utf-8'))
    students = {p['profile']: p for p in browser if p['role'] == 'student'}
    profiles = report['profiles']
    require(report['course']['shortname'] == 'COURSE1' and len(profiles) == 3
            and {u['username'] for u in profiles} == set(students) == {'anna', 'boris', 'p5_student_03'}
            and len({u['userid'] for u in profiles}) == 3, 'Проверьте три независимых профиля.')
    log = ROOT / 'areas' / 'analytics-as-is' / 'observations.csv'
    with log.open(encoding='utf-8-sig', newline='') as stream:
        entries = [r for r in csv.reader(stream, strict=True) if r and r[0] in ('Z1', 'Z2', 'Z3')]
    require(len(entries) == 3 and all(len(r) == 9 for r in entries)
            and {r[0] for r in entries} == {'Z1', 'Z2', 'Z3'}
            and {r[2] for r in entries} == set(students), 'Проверьте строки Z1–Z3.')
    for entry in entries:
        require(entry[3:8] == ['0', '', '', '0', '0']
                and entry[8] == students[entry[2]]['overviewScreenshot'],
                'Расхождение в журнале ' + entry[0])
    for user in profiles:
        name = user['username']
        page = students[name]
        states = user['activity_states']
        require(user['tracked_items_total'] == len(states) == 3
                and {item['modname'] for item in states} == {'page', 'quiz', 'assign'}
                and all(item['completion_state'] == 0 for item in states)
                and user['course_progress_pct'] == user['tracked_items_completed'] == 0
                and user['quiz_attempts'] == 0 and user['quiz_grade'] is None
                and user['assignment_file_submitted'] is False,
                'Есть начальная активность у ' + name)
        require(any(item['text'] == 'Course progress: 0% complete'
                    for item in page['overviewProgressElements'])
                and (ROOT / page['overviewScreenshot']).is_file()
                and (ROOT / page['screenshot']).is_file(),
                'Нет подтверждения из кабинета ' + name)
    print('День 1. Зачисления совпадают с таблицей. Три независимых профиля начинают с 0%.')


def verify_day_two():
    day = ROOT / 'evidence' / 'day2'
    area = ROOT / 'areas' / 'analytics-as-is'
    before = json.loads((day.parent / 'day1/zero-progress/moodle-baseline.json').read_text(encoding='utf-8-sig'))
    after = json.loads((day / 'moodle-day2-state.json').read_text(encoding='utf-8-sig'))
    browser = json.loads((day / 'browser-day2-observations.json').read_text(encoding='utf-8-sig'))
    require(after['course']['shortname'] == 'COURSE1' and after['course']['id'] == before['course']['id']
            and after['moodle_release'] == before['moodle_release'], 'Проверьте курс и версию стенда.')
    require(len(browser) == 2 and {p['profile'] for p in browser} == {'anna', 'p5_student_03'},
            'Для сравнения нужны два законченных опыта без прерванной попытки.')
    with (area / 'observations.csv').open(encoding='utf-8-sig', newline='') as stream:
        rows = [r for r in csv.reader(stream, strict=True) if r and r[0] in ('E1', 'E2')]
    with (area / 'day2-observations.csv').open(encoding='utf-8-sig', newline='') as stream:
        details = list(csv.DictReader(stream, strict=True))
    require(len(rows) == len(details) == 2, 'Проверьте строки E1 и E2 в двух журналах.')
    for code, name, key, seconds in [('E1', 'anna', 'playerAfterOpen', 0),
                                     ('E2', 'p5_student_03', 'playerAfterEnd', 120)]:
        log = next(r for r in rows if r[0] == code)
        detail = next(r for r in details if r['exp_id'] == code)
        session = next(p for p in browser if p['profile'] == name)
        player = session[key]
        ranges = [{'start': 0, 'end': seconds}] if seconds else []
        pct = 100 if seconds else 0
        require(player['found'] and player['errorCode'] is None and player['duration_s'] == 120
                and player['playedRanges_s'] == ranges and player['playedPct'] == pct
                and player['currentTime_s'] == player['playedSeconds_s'] == seconds
                and player['paused'] and player['ended'] == bool(seconds), code + ' — проверьте плеер.')
        start = next(p for p in before['profiles'] if p['username'] == name)
        end = next(p for p in after['profiles'] if p['username'] == name)
        states = {a['modname']: a['completion_state'] for a in end['activity_states']}
        progress = round(100 / 3, 4)
        require(start['userid'] == end['userid'] and start['course_progress_pct'] == 0
                and {a['cmid'] for a in start['activity_states']} == {a['cmid'] for a in end['activity_states']}
                and states == {'page': 1, 'quiz': 0, 'assign': 0}
                and end['tracked_items_completed'] == 1 and end['tracked_items_total'] == 3
                and end['quiz_attempts'] == end['assignment_submissions'] == 0 and end['quiz_grade'] is None
                and end['computed_course_progress_pct'] == progress
                and '33% complete' in session['overviewAfter']['relevantText'], code + ' — проверьте данные Moodle.')
        if code == 'E2':
            stamp = next(a['timemodified_utc'] for a in end['activity_states'] if a['modname'] == 'page')
            play = datetime.fromisoformat(session['playStartedAt'].replace('Z', '+00:00'))
            require(datetime.fromisoformat(stamp) < play, 'E2 — проверьте время зачёта страницы и запуска.')
        require(len(log) == 9 and log[2:8] == [name, '0', str(seconds), str(pct), '1', str(progress)]
                and detail['profile'] == name and detail['experiment'] == session['experiment']
                and float(detail['player_duration_s']) == player['duration_s']
                and float(detail['played_seconds']) == float(detail['current_time_after_s']) == seconds
                and float(detail['played_pct']) == pct and detail['played_ranges_s'] == ('[0,120]' if seconds else '[]')
                and detail['paused_after'] == 'true' and detail['ended_after'] == str(bool(seconds)).lower()
                and detail['quiz_attempts'] == detail['assignment_submissions'] == '0' and detail['quiz_grade'] == ''
                and detail['items_total'] == '3' and detail['items_completed'] == detail['page_completion'] == '1'
                and float(detail['computed_course_progress_pct']) == progress and detail['evidence_dir'] == 'evidence/day2'
                and detail['mycourses_display'] == '33% complete', code + ' — расхождение в CSV.')
        shots = session['screenshots']
        require(len(shots) == (4 if seconds else 3) and set(log[8].split('; ')) <= set(shots)
                and all(Path(p).parent == Path('evidence/day2') and Path(p).name.startswith(name + '-')
                        and (ROOT / p).is_file() for p in shots), code + ' — проверьте ссылки на снимки.')
        print(f'{code}. {name} — {seconds} с из 120 с, {pct}% ролика, 1 из 3 элементов, в кабинете 33%.')

    demo = json.loads((day / 'demo-check.json').read_text(encoding='utf-8'))
    source = json.loads((day / 'source-check.json').read_text(encoding='utf-8'))
    first = json.loads((day.parent / 'day1/course.json').read_text(encoding='utf-8'))
    page = next(a for a in first['activities'] if a['type'] == 'page')
    require(demo['course']['shortname'] == source['course'] == first['course'] == 'COURSE1'
            and source['release'] == first['release'] and source['mp4bytes'] == int(page['mp4bytes'])
            and source['source'] == 'lab.py start --source' and demo['source'] == 'lab.py start --demo',
            'Проверьте курс, режим запуска и размер исходной видеолекции.')
    verify_playback(demo)
    verify_playback(source['playback'])
    print('В режимах --demo и --source при 0 и 120 секундах зачтена одна страница, в отчёте 33,33%.')
    return source


def verify_playback(run):
    require(len(run['observations']) == 2, 'Для сравнения нужны два опыта в COURSE1.')
    for row, name, seconds in zip(run['observations'], ('anna', 'boris'), (0, 120)):
        stamp = datetime.fromisoformat(row['page_completed_utc'])
        observed = datetime.fromisoformat(row['browser_observed_utc'].replace('Z', '+00:00'))
        play = row['play_started_utc']
        if seconds:
            require(isinstance(play, str) and stamp < datetime.fromisoformat(play.replace('Z', '+00:00')) < observed,
                    'Проверьте время начала воспроизведения у ' + name)
        else:
            require(play is None, 'В опыте без запуска указано время воспроизведения.')
        require(datetime.fromisoformat(run['before_utc']) <= stamp <= observed
                and observed.replace(microsecond=0) <= datetime.fromisoformat(run['after_utc']),
                'Проверьте время отметки страницы у ' + name)
        require(row['profile'] == name and row['items_completed_before'] == 0 and row['items_completed_after'] == 1
                and row['activities'] == {'page': 1, 'quiz': 0, 'assign': 0}
                and row['duration_s'] == 120 and row['played_seconds'] == seconds
                and row['played_ranges_s'] == ([{'start': 0, 'end': seconds}] if seconds else [])
                and row['video_pct'] == 100 * seconds / row['duration_s']
                and row['course_progress_pct'] == 33.33 and row['dashboard'] == '33% выполнено',
                'Расхождение на чистом стенде у ' + name)


def verify_course_restart(source):
    day = ROOT / 'evidence' / 'day2'
    initial = json.loads((day / 'docker/initial-check.json').read_text(encoding='utf-8'))
    record = json.loads((day / 'docker/restart.json').read_text(encoding='utf-8'))
    checks = json.loads((day / 'course/check.json').read_text(encoding='utf-8'))

    # На первом стенде сравнивали курс до появления попыток и вложений.
    first = initial['before']
    db = first['postgres']
    require(first == initial['after'] and db['quiz_attempts'] == db['assignment_rows'] == 0
            and set(db['users']) == set(first['audit']['users']) | {'admin', 'guest'}
            and any(c['shortname'] == first['audit']['course'] == 'COURSE1' for c in db['courses'])
            and {m['name'] for m in db['modules']} == {'forum', 'page', 'quiz', 'assign'},
            'Расхождение в выгрузках Moodle и PostgreSQL до начала обучения.')

    before, down, after = record['before'], record['down'], record['after']
    project = record['project']
    times = [datetime.fromisoformat(value.replace('Z', '+00:00')) for value in (
        checks['file_before']['capturedAt'], before['utc'], down['utc'], after['utc'], checks['file_after']['capturedAt']
    )]
    require(project == checks['project'] and project != initial['project']
            and all(a < b for a, b in zip(times, times[1:]))
            and down['services'] == {} and before['volumes'] == down['volumes'] == after['volumes']
            and set(down['volumes']) == {project + '_' + key for key in ('data', 'db', 'html')},
            'Проверьте последовательность остановки и сохранность томов.')
    old, new = before['services'], after['services']
    require(set(old) == set(new) == {'moodle', 'postgres', 'mailpit'}
            and all(old[key]['id'] != new[key]['id'] for key in old)
            and all(s['state'] == 'running' and s['health'] == 'healthy' for group in (old, new) for s in group.values())
            and before['http'] == after['http'] == {'Moodle': 200, 'Mailpit': 200},
            'Проверьте пересоздание контейнеров и доступность сервисов.')
    for key in ('audit', 'quiz', 'assignment'):
        require(before[key] == after[key], 'После перезапуска изменились данные ' + key)

    def activities(audit):
        # Номера элементов в двух установках Moodle могут отличаться.
        return {item['type']: {k: v for k, v in item.items() if k != 'cm'} for item in audit['activities']}

    users = after['audit']['users']
    require(activities(after['audit']) == activities(first['audit'])
            and all(users[name]['roles'] == profile['roles'] for name, profile in first['audit']['users'].items()),
            'Проверьте состав курса и роли участников на двух стендах.')
    lecture = checks['lecture']
    player = lecture['end']
    require(lecture['student'] == 'anna' and lecture['start']['time_s'] == 0
            and player['ended'] and player['error'] is None and player['ranges_s'] == [[0, 120]]
            and player['time_s'] == player['duration_s'] == 120 and users['anna']['page'] == 1,
            'Проверьте воспроизведение лекции в демоверсии.')
    quiz = after['quiz']
    require(checks['quiz']['course'] == after['audit']['course'] == 'COURSE1'
            and checks['quiz']['student'] == quiz['student'] == 'anna' and quiz['state'] == 'finished'
            and quiz['points'] == [1] * 5 and checks['quiz']['checked_questions'] == 5
            and quiz['raw_total'] == quiz['maximum'] == quiz['gradebook_max'] == 5
            and quiz['score'] == quiz['gradebook_score'] == users['anna']['score'] == 4
            and users['anna']['quiz'] == 1 and users['anna']['assign'] == 0 and users['anna']['percent'] == 66.67,
            'Проверьте пять вопросов, шкалу теста и оценку Анны в журнале.')
    task = after['assignment']
    require(task['student'] == 'boris' and task['status'] == users['boris']['submission'] == 'submitted'
            and users['boris']['page'] == users['boris']['quiz'] == 0 and users['boris']['assign'] == 1
            and users['boris']['percent'] == 33.33 and task['bytes'] > 0,
            'Проверьте отправку файла Бориса.')
    for download in (checks['file_before'], checks['file_after']):
        require(download['download_matches'] is True
                and all(download[key] == task[key] for key in ('student', 'file', 'bytes')),
                'Скачанное вложение расходится с отправленным файлом.')
    check = source['course_check']
    started, stopped, restarted = (datetime.fromisoformat(check[k]) for k in ('before_utc', 'down_utc', 'after_utc'))
    require(check['project'] not in (project, source['playback']['project']) and started < stopped < restarted
            and check['quiz'] == quiz and check['assignment'] == task
            and check['downloads_match'] == {'before': True, 'after': True}
            and check['progress_pct'] == {name: users[name]['percent'] for name in ('anna', 'boris')},
            'Проверьте оценку, вложение и прогресс в копии курса, созданной с --source.')
    print('Перезапуск Docker. В обоих вариантах запуска оценка 4 из 5 и вложение сохранились.')


def verify_mail():
    from scripts.status import LETTER_SUBJECT, LETTER_TEXT, control_letter

    day = ROOT / 'evidence' / 'day2'
    report = json.loads((day / 'settings-mailpit.json').read_text(encoding='utf-8-sig'))
    mail = report['mailpit']
    letter = (ROOT / 'setup' / 'letter.php').read_text(encoding='utf-8')
    require(report['course'] == 'COURSE1' and report['smtp'] == 'mailpit:1025'
            and report['messages_before'] == 0 and report['messages_after'] == 1
            and mail['id'] and (day / 'settings-mailpit.png').stat().st_size > 0,
            'Проверьте стенд, количество писем и снимок Mailpit.')
    require(report['subject_in_letter_php'] == LETTER_SUBJECT and LETTER_SUBJECT in letter
            and LETTER_TEXT in letter and mail['subject'] == report['subject_prefix'] + LETTER_SUBJECT
            and control_letter(mail['subject'], mail['to'], mail['text']),
            'Получатель, тема или текст расходятся с контрольным письмом.')

    def timestamp(value):
        return datetime.fromisoformat(value.replace('Z', '+00:00'))

    received = timestamp(mail['created'])
    require(timestamp(report['started_utc']) <= received <= timestamp(report['finished_utc'])
            and received == timestamp(mail['created_local'])
            and received.replace(microsecond=0) == timestamp(mail['date_header_utc'])
            and report['checks']['received_in_command_interval'] is True
            and report['checks']['body_matches_after_whitespace_normalization'] is True,
            'Время или результат проверки Mailpit расходятся с протоколом.')
    print('Mailpit. В протоколе одно письмо для anna@example.com. Тема, текст и время приёма совпадают.')


def verify_estimates():
    area = ROOT / 'areas' / 'analytics-estimation'
    with (area / 'estimate.csv').open(encoding='utf-8-sig', newline='') as stream:
        rows = list(csv.DictReader(stream, strict=True))
    codes = {f'W{i}' for i in range(1, 10)}
    require(len(rows) == 9 and {r['ID'] for r in rows} == codes, 'Нужны девять работ W1–W9 без повторов.')
    hours = {}
    for row in rows:
        code = row['ID']
        low, base, high = (int(row[key]) for key in ('Мин. ч', 'База ч', 'Макс. ч'))
        require(0 < low <= base <= high and (row['Допущения'] or '').strip()
                and row['Вариант'] == ('optional' if code == 'W9' else 'base'),
                'Проверьте диапазон, вариант и допущения для ' + code)
        hours[code] = (low, base, high)
    for label, group in [('W1–W8', codes - {'W9'}), ('W1–W9', codes)]:
        hours[label] = tuple(sum(hours[key][i] for key in group) for i in range(3))

    # Сверяем строки и суммы отчёта с CSV, чтобы правка одной оценки не осталась незамеченной.
    seen = set()
    for line in (area / 'Day2.md').read_text(encoding='utf-8').splitlines():
        cells = [part.strip().strip('*') for part in line.strip('|').split('|')]
        if cells[0] in hours:
            require(cells[0] not in seen and tuple(map(int, cells[2:5])) == hours[cells[0]],
                    'Оценка в отчёте расходится с таблицей для ' + cells[0])
            seen.add(cells[0])
    require(seen == set(hours), 'В отчёте не хватает строк с оценками.')
    print('Трудозатраты. Сверены девять работ и оба итога. Базовая оценка W1–W8 —',
          hours['W1–W8'][1], 'чел.-ч, дополнительно W9 —', hours['W9'][1], 'чел.-ч.')
    return hours


def verify():
    print('Сверка сохранённых данных без подключения к стенду.')
    try:
        verify_day_one()
    except ValueError as error:
        raise SystemExit('День 1. ' + str(error)) from error
    print('День 2. Просмотр, курс, перезапуск, почта и оценка трудозатрат.')
    try:
        source = verify_day_two()
        verify_course_restart(source)
        verify_mail()
        hours = verify_estimates()
    except (ValueError, KeyError, TypeError, OSError, StopIteration, csv.Error) as error:
        raise SystemExit('День 2. ' + (str(error) or 'Нет нужной строки в журнале.')) from error
    print('День 3. Смена порта, доступ к оценкам, результаты программы и прогресс.')
    from scripts.verify_day3 import verify_day_three
    try:
        verify_day_three(hours)
    except (ValueError, KeyError, TypeError, IndexError, OSError, StopIteration, csv.Error) as error:
        raise SystemExit('День 3. ' + (str(error) or 'Нет нужной строки в журнале.')) from error
    print('День 4. Настройки после запуска, отчёт преподавателя, шкала студента и трудозатраты.')
    from scripts.verify_day4 import verify_day_four
    try:
        verify_day_four(hours)
    except (ValueError, KeyError, TypeError, IndexError, OSError, StopIteration, csv.Error) as error:
        raise SystemExit('День 4. ' + (str(error) or 'Нет нужной строки в журнале.')) from error
    print('Предварительные данные из evidence/baseline/.')
    validate(load('baseline'))
    experiments()
