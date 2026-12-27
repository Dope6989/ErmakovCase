// Проверка E1 и E2 в отдельной копии COURSE1. Меняет прогресс двух учебных записей.
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const { execFileSync } = require('node:child_process');
const { chromium } = require(process.env.PW_CORE || 'playwright-core');

const root = path.resolve(__dirname, '..');
const settings = fs.readFileSync(path.join(root, 'settings.env'), 'utf8');
const project = settings.match(/^COMPOSE_PROJECT_NAME=(moodle-case(?:-[a-z0-9]+)*)\s*$/m)?.[1];
const port = settings.match(/^PORT=(\d{4,5})\s*$/m)?.[1];
assert(project && port, 'Проверьте settings.env командой python3 lab.py check');
const baseUrl = 'http://localhost:' + port;
const fullUser = process.env.P5_FULL_USER || 'boris';
assert(['boris', 'p5_student_03'].includes(fullUser), 'Выберите boris или p5_student_03.');
const csvPath = process.env.P5_USERS_CSV || path.join(root, '.local', project, 'moodle_local', 'users.csv');

// В демофайле первые два столбца содержат логин и пароль без кавычек.
const [header, ...lines] = fs.readFileSync(csvPath, 'utf8').replace(/^\uFEFF/, '').trim().split(/\r?\n/);
assert(header.startsWith('username,password,'), 'Нужен учебный CSV с колонками username,password.');
const passwords = new Map();
for (const name of ['anna', fullUser]) {
  const rows = lines.filter(line => line.startsWith(name + ','));
  assert(rows.length === 1, 'Нужна ровно одна строка в учебном CSV для ' + name);
  const password = rows[0].split(',')[1];
  assert(password && !password.includes('"'), 'Проверьте формат учебного пароля для ' + name);
  passwords.set(name, password);
}

function snapshot() {
  const json = execFileSync('docker', [
    'compose', '-f', 'docker-compose.yml', '-p', project, '--env-file', 'settings.env',
    'exec', '-T', 'moodle', 'php', '-d', 'max_input_vars=10000',
  ], { cwd: root, input: fs.readFileSync(path.join(__dirname, 'record_day2_state.php')), encoding: 'utf8' });
  return JSON.parse(json);
}

const before = snapshot();
for (const name of passwords.keys()) {
  const user = before.profiles.find(p => p.username === name);
  assert(user && user.tracked_items_completed === 0 && user.quiz_attempts === 0 &&
    user.quiz_grade === null && user.assignment_submissions === 0,
    'Для опыта нужен зачисленный студент без предыдущих результатов — ' + name);
}
const pageId = before.profiles.find(p => p.username === 'anna').activity_states.find(a => a.modname === 'page').cmid;
const coursePath = '/course/view.php?id=' + before.course.id;
const pagePath = '/mod/page/view.php?id=' + pageId;
const local = path.join(root, '.local');
fs.mkdirSync(local, { recursive: true, mode: 0o700 });
const evidenceDir = fs.mkdtempSync(path.join(local, 'day2-'));
const save = (name, data) => fs.writeFileSync(path.join(evidenceDir, name), JSON.stringify(data, null, 2) + '\n');
save('moodle-before.json', before);
console.log('Новые замеры в ' + path.relative(root, evidenceDir));

async function navigate(page, url) {
  const response = await page.goto(baseUrl + url, { waitUntil: 'domcontentloaded', timeout: 60000 });
  assert(response?.ok() && new URL(page.url()).origin === baseUrl, 'Не удалось открыть ' + url);
  await page.waitForLoadState('networkidle', { timeout: 15000 }).catch(() => {});
  const tour = page.getByRole('button', { name: /^(Got it|Понятно)$/i });
  if (await tour.first().isVisible()) await tour.first().click();
}

async function login(page, name) {
  await navigate(page, '/login/index.php');
  await page.fill('#username', name);
  await page.fill('#password', passwords.get(name));
  await page.click('#loginbtn');
  await page.waitForURL(url => url.origin === baseUrl && !url.pathname.includes('/login/'), { timeout: 20000 });
  await navigate(page, coursePath);
  await navigate(page, pagePath);
  await page.waitForFunction(() => {
    const v = document.querySelector('video');
    return v && (v.error || (Number.isFinite(v.duration) && v.duration > 0 && v.readyState >= 1));
  }, undefined, { timeout: 30000 });
}

async function readVideoState(page) {
  return await page.evaluate(() => {
    const v = document.querySelector('video');
    if (!v) return { found: false };
    const ranges = [];
    for (let i = 0; i < v.played.length; i++) {
      ranges.push({ start: v.played.start(i), end: v.played.end(i) });
    }
    const playedSeconds = ranges.reduce((sum, r) => sum + (r.end - r.start), 0);
    return {
      found: true,
      duration_s: v.duration,
      currentTime_s: v.currentTime,
      playedRanges_s: ranges,
      playedSeconds_s: playedSeconds,
      playedPct: v.duration > 0 ? (playedSeconds / v.duration) * 100 : null,
      paused: v.paused,
      ended: v.ended,
      readyState: v.readyState,
      networkState: v.networkState,
      autoplay: v.autoplay,
      loop: v.loop,
      muted: v.muted,
      playbackRate: v.playbackRate,
      errorCode: v.error ? v.error.code : null,
      source: v.currentSrc,
    };
  });
}

async function readPageState(page) {
  const text = await page.locator('body').innerText();
  const lines = text.split(/\r?\n/).map((s) => s.trim()).filter(Boolean);
  return {
    url: page.url(),
    title: await page.title(),
    relevantText: lines.filter((s) => /Лекция|видео|Тест|Домашн|Выполн|Прогресс|To do|Done|complete|progress|%/i.test(s)).slice(0, 60),
    progressElements: await page.evaluate(() => Array.from(document.querySelectorAll('.activity-completion, .progress, [role="progressbar"], .course-progress, [data-region="completion"]'))
      .map((el) => ({
        className: el.className && el.className.baseVal !== undefined ? el.className.baseVal : el.className,
        text: (el.innerText || el.textContent || '').trim().replace(/\s+/g, ' ').slice(0, 200),
        ariaValueNow: el.getAttribute('aria-valuenow'),
        ariaValueText: el.getAttribute('aria-valuetext'),
      })).filter((x) => x.text || x.ariaValueText || x.ariaValueNow).slice(0, 30)),
  };
}

async function observe(browser, username, play) {
  const context = await browser.newContext({ viewport: { width: 1440, height: 1000 }, locale: 'ru-RU' });
  const page = await context.newPage();
  const screenshots = [];
  const capture = async suffix => {
    const file = path.join(evidenceDir, username + '-' + suffix + '.png');
    await page.screenshot({ path: file, fullPage: true });
    screenshots.push(path.relative(root, file).split(path.sep).join('/'));
  };
  const result = {
    profile: username,
    experiment: play ? 'full_playback_from_start_to_end' : 'open_without_playback',
    action: play ? 'Воспроизвести ролик от начала до конца' : 'Открыть страницу без запуска видео',
    screenshots,
  };
  try {
    await login(page, username);
    const start = await readVideoState(page);
    assert(start.found && !start.errorCode && start.paused && start.currentTime_s === 0 &&
      start.playedRanges_s.length === 0 && start.playbackRate === 1, 'Проверьте плеер до запуска.');
    if (play) {
      result.playerBeforePlay = start;
      result.playStartedAt = new Date().toISOString();
      await page.locator('video').first().evaluate(v => v.play());
      await page.waitForFunction(() => document.querySelector('video').currentTime > 0.5);
      result.playerWhilePlaying = await readVideoState(page);
      await capture('full-playing');
      await page.waitForFunction(() => document.querySelector('video').ended, undefined,
        { timeout: Math.ceil(start.duration_s * 1000) + 60000, polling: 500 });
      result.playEndedAt = new Date().toISOString();
      result.playerAfterEnd = await readVideoState(page);
      const end = result.playerAfterEnd;
      assert(end.ended && !end.errorCode && Math.abs(end.playedSeconds_s - start.duration_s) < 0.05,
        'Плеер не подтвердил полный просмотр.');
      await capture('full-ended');
    } else {
      result.playerAfterOpen = start;
      result.pageAfterOpen = await readPageState(page);
      await capture('open-without-play');
    }
    const label = play ? 'after-full' : 'after-open';
    await navigate(page, coursePath);
    result.courseAfter = await readPageState(page);
    await capture(label + '-course');
    await navigate(page, '/my/courses.php');
    await page.locator('a[href*="' + coursePath + '"]:visible').first().waitFor({ timeout: 20000 });
    result.overviewAfter = await readPageState(page);
    await capture(label + '-mycourses');
    result.observedAt = new Date().toISOString();
    return result;
  } finally {
    await context.close();
  }
}

function showResults(observations, after) {
  assert.deepEqual(after.course, before.course, 'Во время опыта изменился курс.');
  for (const row of observations) {
    const start = before.profiles.find(p => p.username === row.profile);
    const end = after.profiles.find(p => p.username === row.profile);
    assert(end && end.userid === start.userid, 'Проверьте профиль ' + row.profile);
    const page = end.activity_states.find(a => a.modname === 'page');
    assert(page && end.quiz_attempts === 0 && end.quiz_grade === null && end.assignment_submissions === 0,
      'Сравнение требует отдельной страницы и отсутствия попыток теста и отправок работ.');
    const video = row.playerAfterOpen || row.playerAfterEnd;
    const progress = end.computed_course_progress_pct.toLocaleString('ru-RU', { maximumFractionDigits: 2 });
    console.log(row.profile + ' — видео ' + video.playedSeconds_s + ' с из ' + video.duration_s +
      ' с, отметка страницы ' + page.completion_state + ', выполнено ' + end.tracked_items_completed +
      ' из ' + end.tracked_items_total + ' (' + progress + '% курса).');
  }
}

async function main() {
  const browser = await chromium.launch({
    executablePath: process.env.CHROME_PATH || undefined,
    headless: true,
    args: ['--mute-audio', '--autoplay-policy=no-user-gesture-required'],
  });
  const observations = [];
  let after;
  try {
    for (const name of ['anna', fullUser]) {
      const row = await observe(browser, name, name === fullUser);
      observations.push(row);
      save('browser-day2-observations.json', observations);
    }
  } finally {
    await browser.close();
    after = snapshot();
    save('moodle-day2-state.json', after);
  }
  showResults(observations, after);
}
main().catch(error => {
  console.error(error.message);
  process.exitCode = 1;
});
