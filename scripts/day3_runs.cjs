// Четыре изолированных опыта на локальном COURSE1. Прежние попытки не удаляются.
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const { execFileSync } = require('node:child_process');
const { chromium } = require(process.env.PW_CORE || 'playwright-core');

const root = path.resolve(__dirname, '..');
const read = file => fs.readFileSync(path.join(root, file), 'utf8');
const settings = read('settings.env');
const project = settings.match(/^COMPOSE_PROJECT_NAME=(moodle-case(?:-[a-z0-9]+)*)\s*$/m)?.[1];
const port = settings.match(/^PORT=(\d{4,5})\s*$/m)?.[1];
assert(project && port, 'Проверьте settings.env командой lab.py check.');
const base = 'http://localhost:' + port;
const secrets = JSON.parse(read('.local/' + project + '-probes.json'));
const names = ['seektest', 'quiztest', 'fulltest', 'worktest'];
const bank = JSON.parse(read('setup/questions.json'));
const answerFile = 'test4-answer.txt';
const fixture = path.join(root, 'evidence/day3', answerFile);
const windows = process.platform === 'win32';

function audit() {
  const cmd = windows ? 'py' : 'python3';
  const args = [...(windows ? ['-3'] : []), '-B', 'lab.py', 'audit'];
  const result = JSON.parse(execFileSync(cmd, args, { cwd: root, encoding: 'utf8' }));
  assert(result.url === base && result.course === 'COURSE1' && result.language === 'ru');
  const users = Object.fromEntries(names.map(name => [name, result.users[name]]));
  return { utc: new Date().toISOString(), release: result.release, url: result.url,
    course: result.course, courseid: result.courseid, activities: result.activities, users };
}

const start = audit();
const items = Object.fromEntries(start.activities.map(item => [item.type, item]));
assert.equal(start.activities.length, 3);
assert(items.page.view && items.quiz.grade && items.quiz.maximum === 5 && items.assign.submit);
assert(fs.statSync(fixture).size > 0 && bank.length === 5);
for (const name of names) {
  const u = start.users[name];
  assert(secrets[name] && u && u.percent === 0 && u.attempts === 0 && u.score === null &&
    !u.files && (!u.submission || u.submission === 'new') && u.assignment_grade === null,
    'Нужны четыре новых профиля без попыток. В отдельной копии выполните lab.py probes.');
}
const out = fs.mkdtempSync(path.join(root, '.local', 'day3-'));
const save = (key, value) => fs.writeFileSync(path.join(out, key + '.json'), JSON.stringify(value, null, 2) + '\n');
const shot = (page, key) => page.screenshot({path: path.join(out, key + '.png'), fullPage: true});
save('before', start);
console.log('Замеры в ' + path.relative(root, out));

async function open(page, url) {
  const response = await page.goto(base + url, {waitUntil: 'domcontentloaded'});
  assert(response?.ok() && new URL(page.url()).origin === base, 'Не удалось открыть ' + url);
  const tour = page.getByRole('button', {name: /^(Понятно!?|Пропустить тур|Got it)$/i}).first();
  if (await tour.isVisible()) await tour.click();
}

async function session(browser, name, type, run) {
  const ctx = await browser.newContext({locale: 'ru-RU', viewport: {width: 1440, height: 980}});
  try {
    const page = await ctx.newPage();
    page.setDefaultTimeout(20000);
    await open(page, '/login/index.php');
    await page.fill('#username', name);
    await page.fill('#password', secrets[name]);
    await page.click('#loginbtn');
    await page.waitForURL(u => u.origin === base && !u.pathname.includes('/login/'));
    const url = '/mod/' + type + '/view.php?id=' + items[type].cm;
    await open(page, url);
    await run(page, url);
    console.log(name + ' — опыт завершён');
  } finally {
    await ctx.close();
  }
}

async function seek(page) {
  const video = page.locator('video').first();
  await video.waitFor({state: 'attached'});
  await page.waitForFunction(() => document.querySelector('video')?.duration > 5);
  await video.evaluate(v => { v.muted = true; return v.play(); });
  await page.waitForFunction(() => document.querySelector('video').currentTime >= 2);
  await video.evaluate(v => { v.currentTime = v.duration - 3; });
  await page.waitForFunction(() => document.querySelector('video').ended);
  const player = await video.evaluate(v => ({
    duration: v.duration, ended: v.ended, rate: v.playbackRate,
    played: Array.from({length: v.played.length}, (_, i) => [v.played.start(i), v.played.end(i)]),
  }));
  player.seconds = player.played.reduce((sum, [a,b]) => sum + b - a, 0);
  assert(player.ended && player.played.length === 2 && player.seconds < player.duration);
  await shot(page, 'seek');
  save('player', player);
  return player;
}

const {activityActions} = require('./course_actions.cjs');
const {quiz, submit} = activityActions({base, bank, fixture, open, shot});

function checkDraft() {
  const draft = audit();
  save('draft', draft);
  const u = draft.users.worktest;
  assert(u.submission === 'draft' && u.files === 1 && u.assign === 0 && u.percent === 0);
  return u;
}

async function main() {
  const browser = await chromium.launch({headless:true, args:['--mute-audio']});
  let player, draft;
  try {
    await session(browser, 'seektest', 'page', async page => { player = await seek(page); });
    await session(browser, 'quiztest', 'quiz', (page, url) => quiz(page, url, 0));
    await session(browser, 'fulltest', 'quiz', (page, url) => quiz(page, url, 5));
    await session(browser, 'worktest', 'assign', async page => { draft = await submit(page, checkDraft); });
    const after = audit();
    save('submitted', after);
    for (const [name, type, grade] of [['seektest','page',null], ['quiztest','quiz',0],
        ['fulltest','quiz',5], ['worktest','assign',null]]) {
      const row = after.users[name];
      assert(row[type] === 1 && row.percent === 33.33 && row.score === grade);
      assert.equal(row.attempts, type === 'quiz' ? 1 : 0);
    }
    const work = after.users.worktest;
    assert(work.submission === 'submitted' && work.files === 1 && work.assignment_grade === null);
    save('recheck', {before:start, player, draft, after, download_matches:true});
    console.log('Перемотка, обе оценки, черновик, отправка и содержимое файла проверены.');
  } finally {
    await browser.close();
  }
}

main().catch(error => { console.error(error.message); process.exitCode = 1; });
