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
  const tour = page.getByRole('button', {name: /^(Понятно|Got it)$/i}).first();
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

const button = (page, name) => page.getByRole('button', {name}).first();

async function quiz(page, url, target) {
  await button(page, /^(Начать тестирование|Начать тест|Пройти тест|Начать попытку|Начать прохождение теста|Пройти тестирование|Приступить к тесту)\s*$/).click();
  const confirm = page.locator('#id_submitbutton');
  const questions = page.locator('.que.multichoice');
  await confirm.or(questions.first()).first().waitFor();
  if (await confirm.isVisible()) await confirm.click();
  await questions.nth(4).waitFor();
  assert.equal(await questions.count(), 5);
  const seen = new Set();
  for (let i = 0; i < 5; i++) {
    const q = questions.nth(i);
    const text = (await q.locator('.qtext').innerText()).trim();
    const item = bank.find(row => row.text === text);
    assert(item && !seen.has(text), 'Банк вопросов отличается от setup/questions.json.');
    seen.add(text);
    const index = target === 5 ? item.correct : (item.correct + 1) % item.answers.length;
    const row = q.locator('.answer > div').filter({hasText: item.answers[index]});
    await row.locator('input[type=radio]').check();
  }
  await shot(page, 'answers-' + target);
  await page.locator('input[name=next],button[name=next]').first().click();
  await page.waitForURL(u => u.pathname === '/mod/quiz/summary.php');
  assert.equal(((await page.locator('body').innerText()).match(/Ответ сохран[её]н/g) || []).length, 5);
  const finish = /Отправить вс[её] и завершить|Завершить тестирование|Завершить попытку|Завершить тест/;
  await button(page, finish).click();
  const dialog = page.locator('.modal.show:visible, [role=dialog]:visible, .moodle-dialogue:visible').first();
  await button(dialog, finish).click();
  await page.waitForURL(u => u.pathname !== '/mod/quiz/summary.php');
  await open(page, url);
  await shot(page, 'result-' + target);
}

async function submit(page) {
  await button(page, /^Добавить ответ на задание$/).click();
  await page.locator('.fp-btn-add a:visible').first().click();
  await page.locator('.fp-repo:visible').filter({hasText:'Загрузить файл'}).first().click();
  await page.locator('.fp-upload-form input[type=file],.file-picker input[type=file]').first().setInputFiles(fixture);
  await button(page, /^Загрузить этот файл$/).click();
  await page.locator('.fp-content .fp-filename').filter({hasText:answerFile}).first().waitFor();
  await page.locator('#id_submitbutton').click();
  const send = button(page, /^Отправить ответ на задание|^Отправить на проверку/);
  await send.waitFor();
  const draft = audit();
  save('draft', draft);
  const u = draft.users.worktest;
  assert(u.submission === 'draft' && u.files === 1 && u.assign === 0 && u.percent === 0);
  await shot(page, 'draft');
  await send.click();
  const confirm = button(page, /^(Продолжить|Подтвердить|Отправить)$/);
  const done = page.locator('.submissionstatussubmitted').first();
  await confirm.or(done).first().waitFor();
  if (await confirm.isVisible()) await confirm.click();
  await done.waitFor();
  await shot(page, 'submitted');
  const href = await page.getByRole('link',{name:answerFile}).first().getAttribute('href');
  assert.equal(new URL(href).origin, base);
  const file = await page.request.get(href);
  assert(file.ok());
  assert.deepEqual(await file.body(), fs.readFileSync(fixture));
  return draft.users.worktest;
}

async function main() {
  const browser = await chromium.launch({headless:true, args:['--mute-audio']});
  let player, draft;
  try {
    await session(browser, 'seektest', 'page', async page => { player = await seek(page); });
    await session(browser, 'quiztest', 'quiz', (page, url) => quiz(page, url, 0));
    await session(browser, 'fulltest', 'quiz', (page, url) => quiz(page, url, 5));
    await session(browser, 'worktest', 'assign', async page => { draft = await submit(page); });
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
