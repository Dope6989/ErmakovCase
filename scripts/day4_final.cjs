// Опыт E7 на отдельном демостенде. Работает только с новой учётной записью anna.
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const {execFileSync} = require('node:child_process');
const {chromium} = require(process.env.PW_CORE || 'playwright-core');
const {activityActions} = require('./course_actions.cjs');

const root = path.resolve(__dirname, '..');
const read = file => fs.readFileSync(path.join(root, file), 'utf8');
const env = read('settings.env');
const project = env.match(/^COMPOSE_PROJECT_NAME=(moodle-case(?:-[a-z0-9]+)*)\s*$/m)?.[1];
const port = env.match(/^PORT=(\d{4,5})\s*$/m)?.[1];
assert(project && port && read('.local/' + project + '-mode').trim() === 'demo',
  'Используйте отдельный стенд lab.py start --demo.');
const base = 'http://localhost:' + port;
const userFile = '.local/' + project + '/moodle_local/users.csv';
const passwords = new Map(read(userFile).trim().split(/\r?\n/).slice(1).map(row => row.split(',').slice(0, 2)));
const bank = JSON.parse(read('setup/questions.json'));
const fixture = path.join(root, 'evidence/day4/anna-answer.txt');
assert(passwords.get('teacher') && passwords.get('anna') && bank.length === 5 && fs.statSync(fixture).size);

function audit() {
  const win = process.platform === 'win32';
  const raw = execFileSync(win ? 'py' : 'python3', [...(win ? ['-3'] : []), '-B', 'lab.py', 'audit'],
    {cwd: root, encoding: 'utf8'});
  const data = JSON.parse(raw);
  assert(data.url === base && data.course === 'COURSE1' && data.language === 'ru' && data.completion);
  return data;
}

const start = audit();
const items = Object.fromEntries(start.activities.map(x => [x.type, x]));
assert(start.activities.length === 3 && items.page.view && items.quiz.grade &&
  items.quiz.maximum === 5 && items.assign.submit);
const first = start.users.anna;
const state = JSON.parse(execFileSync('docker', [
  'compose', '-f', 'docker-compose.yml', '-p', project, '--env-file', 'settings.env',
  'exec', '-T', 'moodle', 'php', '-d', 'max_input_vars=10000',
], {cwd: root, input: read('scripts/record_day2_state.php'), encoding: 'utf8'}));
const prior = state.profiles.find(p => p.username === 'anna');
assert(prior && prior.quiz_attempts === 0 && prior.tracked_items_completed === 0 &&
  first.percent === 0 && first.score === null && !first.submission,
  'У Анны уже есть результаты. Используйте отдельную копию с нулевым прогрессом.');
const out = fs.mkdtempSync(path.join(root, '.local', 'day4-'));
console.log('Новые замеры в ' + path.relative(root, out));
const save = (key, value) => fs.writeFileSync(path.join(out, key + '.json'), JSON.stringify(value, null, 2) + '\n');
const shot = (page, key) => page.screenshot({path: path.join(out, key + '.png'), fullPage:true, animations:'disabled'});
const activity = type => '/mod/' + type + '/view.php?id=' + items[type].cm;
const stamp = () => new Date().toISOString();
const result = {course:start.course, courseid:start.courseid, release:start.release, started:stamp(),
  initial:first, play_events:0, lecture_visits:0, stages:[]};

async function open(page, url) {
  const response = await page.goto(base + url, {waitUntil:'domcontentloaded'});
  assert(response?.ok() && new URL(page.url()).origin === base, 'Не удалось открыть ' + url);
  await page.waitForLoadState('networkidle', {timeout: 5000}).catch(() => {});
  const tour = page.getByRole('button', {name:/^(Пропустить тур|Понятно!?|Got it)$/i}).first();
  if (await tour.isVisible()) await tour.click();
}

async function login(browser, username) {
  const ctx = await browser.newContext({locale:'ru-RU', viewport:{width:1600,height:1000}});
  const page = await ctx.newPage();
  page.setDefaultTimeout(20000);
  if (username === 'anna') {
    await page.exposeFunction('recordVideoPlay', () => { result.play_events++; });
    await page.addInitScript(() => document.addEventListener('play', e => {
      if (e.target.tagName === 'VIDEO') window.recordVideoPlay();
    }, true));
    page.on('framenavigated', frame => {
      if (frame === page.mainFrame() && new URL(frame.url()).pathname === '/mod/page/view.php') result.lecture_visits++;
    });
  }
  await open(page, '/login/index.php');
  await page.fill('#username', username);
  await page.fill('#password', passwords.get(username));
  await page.click('#loginbtn');
  await page.waitForURL(u => u.origin === base && !u.pathname.includes('/login/'));
  return page;
}

async function dashboard(page, name) {
  await open(page, '/my/');
  const card = page.locator('[data-region="course-content"], [data-region="course-card"], .dashboard-card')
    .filter({hasText:'Основы защиты учётной записи'}).first();
  await card.waitFor();
  const match = (await card.innerText()).match(/(\d+)\s*%/);
  assert(match, 'Не найден процент в карточке курса.');
  await shot(page, name + '-student');
  return Number(match[1]);
}

async function teacherReport(page, name) {
  await open(page, '/report/progress/index.php?course=' + start.courseid);
  const rows = page.locator('table tbody tr');
  await rows.filter({hasText:'anna@example.com'}).first().waitFor();
  const marks = await rows.evaluateAll(trs => {
    const data = {};
    for (const tr of trs) {
      const match = tr.innerText.match(/(\w+)@example\.com/);
      if (!match) continue;
      const icons = Array.from(tr.querySelectorAll('td img')).map(i => i.getAttribute('src'))
        .filter(src => /completion-auto-[ny](?:[.?]|$)/.test(src));
      data[match[1]] = icons.map(src => Number(src.includes('completion-auto-y')));
    }
    return data;
  });
  await shot(page, name + '-teacher');
  return marks;
}

const {quiz, submit} = activityActions({base, bank, fixture, open, shot});

function compare(user, marks, percent) {
  const values = [user.page, user.quiz, user.assign];
  const fraction = values.reduce((a, b) => a + b) * 100 / 3;
  assert.deepEqual(marks, values, 'Отметки преподавателя не совпали с Moodle.');
  assert.equal(percent, Math.floor(fraction), 'В кабинете показан другой процент.');
  assert.equal(user.percent, Number(fraction.toFixed(2)));
}

async function main() {
  const browser = await chromium.launch({headless:true});
  try {
    const teacher = await login(browser, 'teacher');
    const student = await login(browser, 'anna');
    const card = await student.context().newPage();
    async function check(name, flags, score, submission) {
      const percent = await dashboard(card, name);
      const report = await teacherReport(teacher, name);
      const measured = audit().users.anna;
      assert.deepEqual(report.anna, flags);
      assert.equal(measured.score, score);
      assert.equal(measured.submission, submission);
      compare(measured, report.anna, percent);
      assert.equal(result.play_events, 0);
      result.stages.push({name, utc:stamp(), student:percent, teacher:report.anna, moodle:measured});
      save('recheck', result);
      console.log(name + ' — ' + percent + '%');
      return report;
    }
    await check('initial', [0,0,0], null, null);
    await open(student, activity('page'));
    const video = student.locator('video').first();
    await student.waitForFunction(() => {
      const v = document.querySelector('video');
      return v && (v.error || (v.readyState >= 1 && Number.isFinite(v.duration)));
    });
    await shot(student, 'lecture');
    result.player = await video.evaluate(v => ({
      duration:v.duration, paused:v.paused, time:v.currentTime, error:v.error?.code || null,
      played:Array.from({length:v.played.length}, (_, i) => [v.played.start(i), v.played.end(i)]),
    }));
    const v = result.player;
    assert(v.paused && v.duration > 0 && !v.error && v.time === 0 && !v.played.length);
    await check('page', [1,0,0], null, null);
    await open(student, activity('quiz'));
    await quiz(student, activity('quiz'), 5);
    await check('quiz', [1,1,0], 5, null);
    await open(student, activity('assign'));
    await submit(student, () => check('draft', [1,1,0], 5, 'draft'));
    result.download_matches = true;
    const final = await check('submitted', [1,1,1], 5, 'submitted');
    assert.equal(result.lecture_visits, 1);

    // Если опыты E3–E6 уже проведены, дополнительно сверяем их кабинеты с тем же отчётом.
    const probes = '.local/' + project + '-probes.json';
    if (fs.existsSync(path.join(root, probes))) {
      const credentials = JSON.parse(read(probes));
      const users = audit().users;
      result.controls = {};
      for (const name of ['seektest', 'quiztest', 'fulltest', 'worktest']) {
        if (!users[name] || !credentials[name]) continue;
        passwords.set(name, credentials[name]);
        const page = await login(browser, name);
        const percent = await dashboard(page, name);
        compare(users[name], final[name], percent);
        result.controls[name] = {student:percent, teacher:final[name], moodle:users[name]};
        await page.context().close();
      }
    }
    result.finished = stamp();
    save('recheck', result);
    console.log('E7 — отметки совпали. Курс 100%, воспроизведение 0 с.');
  } finally {
    await browser.close();
  }
}

main().catch(e => { console.error(e.message); process.exitCode = 1; });
