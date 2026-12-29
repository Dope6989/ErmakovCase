// Day 4, participant 5 (analytics-as-is).
// Completes anna's quiz and assignment without opening the lecture page or starting video,
// captures student progress and teacher activity-completion report before/after.
const fs = require('fs');
const path = require('path');
const { chromium } = require(process.env.PW_CORE || 'playwright-core');
const baseUrl = process.env.P5_BASE_URL || 'http://localhost:18080';
const root = path.resolve(__dirname, '..');
const evidenceDir = path.join(root, 'evidence', 'day4');
fs.mkdirSync(evidenceDir, { recursive: true });
const csvPath = process.env.P5_USERS_CSV || path.join(root, '.runtime', 'stand', 'moodle_local', 'users.csv');
const csvLines = fs.readFileSync(csvPath, 'utf8').replace(/^\uFEFF/, '').trim().split(/\r?\n/);
const header = csvLines[0].split(',');
const csvUsers = csvLines.slice(1).map((line) => Object.fromEntries(header.map((h, i) => [h, line.split(',')[i]])));
const passwordFor = (username) => (csvUsers.find((u) => u.username === username) || csvUsers[0]).password;
const stamp = () => new Date().toISOString();
const rel = (p) => path.relative(root, p).replace(/\\/g, '/');

async function newPage(browser) {
  const context = await browser.newContext({ viewport: { width: 1440, height: 1000 }, locale: 'en-US' });
  const page = await context.newPage();
  return { context, page };
}
async function login(page, username) {
  await page.goto(baseUrl + '/login/index.php', { waitUntil: 'domcontentloaded', timeout: 60000 });
  await page.waitForSelector('#username', { timeout: 30000 });
  await page.fill('#username', username);
  await page.fill('#password', passwordFor(username));
  await Promise.all([page.waitForLoadState('domcontentloaded'), page.click('#loginbtn')]);
  await page.waitForLoadState('networkidle', { timeout: 60000 }).catch(() => {});
  if (/\/login\/index\.php/.test(page.url()) && (await page.locator('#loginerrormessage').count())) throw new Error('Login failed for ' + username);
}
async function dismissTour(page) {
  const b = page.getByRole('button', { name: 'Got it', exact: true });
  if (await b.count()) { await b.click(); await page.waitForTimeout(400); }
}
async function lines(page) {
  return (await page.locator('body').innerText()).split(/\r?\n/).map((s) => s.trim()).filter(Boolean);
}
async function scale(page, username, prefix) {
  const beforeUrl = page.url();
  await page.goto(baseUrl + '/my/courses.php', { waitUntil: 'domcontentloaded', timeout: 60000 });
  await page.waitForLoadState('networkidle', { timeout: 60000 }).catch(() => {});
  await page.waitForTimeout(600);
  await dismissTour(page);
  const linesHere = await lines(page);
  const shot = path.join(evidenceDir, `${prefix}-mycourses.png`);
  await page.screenshot({ path: shot, fullPage: true });
  return { username, url: page.url(), fromUrl: beforeUrl, observedAt: stamp(), videoElementsOnPage: await page.locator('video').count(), relevant: linesHere.filter((s) => /COURSE1|complete|progress|%/i.test(s)).slice(0, 30), screenshot: rel(shot) };
}
async function captureTeacherReport(browser, label) {
  const { context, page } = await newPage(browser);
  await login(page, 'teacher');
  await page.goto(baseUrl + '/report/progress/index.php?course=3', { waitUntil: 'domcontentloaded', timeout: 60000 });
  await page.waitForLoadState('networkidle', { timeout: 60000 }).catch(() => {});
  await page.waitForTimeout(900);
  await dismissTour(page);
  const all = await lines(page);
  const shot = path.join(evidenceDir, `teacher-activity-report-${label}.png`);
  await page.screenshot({ path: shot, fullPage: true });
  // Capture rendered report table rows with their completion images.
  const rows = await page.evaluate(() => Array.from(document.querySelectorAll('table tbody tr')).map((tr) => ({
    text: (tr.innerText || '').trim().replace(/\s+/g, ' '),
    cells: Array.from(tr.querySelectorAll('td')).map((td) => ({
      text: (td.innerText || '').trim().replace(/\s+/g, ' '),
      images: Array.from(td.querySelectorAll('img')).map((img) => ({ src: img.getAttribute('src'), alt: img.getAttribute('alt'), title: img.getAttribute('title'), cls: img.className })),
    })),
  }))).catch(() => []);
  const result = { label, url: page.url(), title: await page.title(), observedAt: stamp(), screenshot: rel(shot), relevantLines: all.filter((s) => /Activity completion|Anna|Анна|Участник|Борис|boris|test[1-4]|p5_student|Email|Лекция|Тест|Домашн|Include|All activities|Course|Все/i.test(s)).slice(0, 90), rows };
  await context.close();
  return result;
}

async function teacherReports(browser, observations) {
  observations.teacherReports = {};
  observations.teacherReports.before = await captureTeacherReport(browser, 'before');
  observations.teacherReports.after = await captureTeacherReport(browser, 'after');
  console.log('teacher before rows=' + observations.teacherReports.before.rows.length + ' after rows=' + observations.teacherReports.after.rows.length);
}

async function completeAnna(browser, observations) {
  const { context, page } = await newPage(browser);
  const visited = [];
  const notePage = async (label) => {
    const info = { label, url: page.url(), title: await page.title(), observedAt: stamp(), videoElements: await page.locator('video').count() };
    visited.push(info);
  };
  await login(page, 'anna');
  const scales = [];
  scales.push(await scale(page, 'anna', 'anna-step0-before'));
  await notePage('my courses before');

  // QUIZ: complete all five answers correctly. No lecture page is opened.
  await page.goto(baseUrl + '/mod/quiz/view.php?id=6', { waitUntil: 'domcontentloaded', timeout: 60000 });
  await page.waitForLoadState('networkidle', { timeout: 60000 }).catch(() => {});
  await notePage('quiz start page');
  await Promise.all([page.waitForLoadState('domcontentloaded'), page.getByRole('button', { name: 'Attempt quiz', exact: true }).click()]);
  await page.waitForLoadState('networkidle', { timeout: 60000 }).catch(() => {});
  await page.waitForSelector('input[type=radio]', { timeout: 30000 });
  const correctTexts = ['Клавиатура', '1024', 'HTML', 'Операционная система', '101'];
  const questions = page.locator('.que');
  if (await questions.count() !== 5) throw new Error('Expected five quiz questions');
  for (let i = 0; i < 5; i++) {
    const radio = questions.nth(i).getByRole('radio', { name: new RegExp(correctTexts[i]) });
    if (await radio.count() !== 1) throw new Error('Correct option not found for question ' + (i + 1));
    await radio.check();
  }
  await page.screenshot({ path: path.join(evidenceDir, 'anna-quiz-answers.png'), fullPage: true });
  await Promise.all([page.waitForNavigation({ waitUntil: 'domcontentloaded', timeout: 60000 }), page.locator('#mod_quiz-next-nav').click()]);
  await page.waitForLoadState('networkidle', { timeout: 60000 }).catch(() => {});
  await page.waitForTimeout(500);
  const submitButtons = page.locator('button:visible, input[type=submit]:visible').filter({ hasText: /Submit all and finish/i });
  if (!(await submitButtons.count())) throw new Error('Submit all and finish not found');
  await submitButtons.first().click();
  await page.waitForTimeout(700);
  const confirm = page.locator('.moodle-dialogue-base[aria-hidden="false"] button:visible, .modal.show button:visible').filter({ hasText: /Submit all and finish|Yes|Confirm/i });
  if (!(await confirm.count())) throw new Error('Quiz confirmation dialog not found at ' + page.url());
  await Promise.all([page.waitForNavigation({ waitUntil: 'domcontentloaded', timeout: 60000 }), confirm.last().click()]);
  await page.waitForLoadState('networkidle', { timeout: 60000 }).catch(() => {});
  await page.waitForTimeout(700);
  await notePage('quiz result');
  const quizLines = await lines(page);
  await page.screenshot({ path: path.join(evidenceDir, 'anna-quiz-result.png'), fullPage: true });
  const quizResult = { url: page.url(), observedAt: stamp(), relevant: quizLines.filter((s) => /submitted|Finished|Grade|out of|Correct|Incorrect|summary|Attempt/i.test(s)).slice(0, 50) };
  scales.push(await scale(page, 'anna', 'anna-step1-after-quiz'));

  // ASSIGNMENT: attach answer file and confirm submission. Still no lecture page.
  await page.goto(baseUrl + '/mod/assign/view.php?id=7', { waitUntil: 'domcontentloaded', timeout: 60000 });
  await page.waitForLoadState('networkidle', { timeout: 60000 }).catch(() => {});
  await notePage('assignment start page');
  const add = page.getByRole('button', { name: 'Add submission', exact: true });
  if (!(await add.count())) throw new Error('Add submission button not found; assignment may already have submission');
  await Promise.all([page.waitForLoadState('domcontentloaded'), add.click()]);
  await page.waitForLoadState('networkidle', { timeout: 60000 }).catch(() => {});
  await page.waitForSelector('.filemanager .fp-btn-add a', { timeout: 30000 });
  await notePage('assignment edit submission page');
  await page.locator('.filemanager .fp-btn-add a').first().click();
  await page.getByText('Upload a file', { exact: true }).click();
  const fileInput = page.locator('input[type=file][name="repo_upload_file"]');
  await fileInput.waitFor({ state: 'visible', timeout: 20000 });
  await page.waitForTimeout(700);
  const [chooser] = await Promise.all([page.waitForEvent('filechooser'), fileInput.click()]);
  await chooser.setFiles(path.join(evidenceDir, 'anna-answer.txt'));
  await page.waitForFunction(() => { const i = document.querySelector('input[type=file][name="repo_upload_file"]'); return i && i.files && i.files.length === 1; }, undefined, { timeout: 10000 });
  await page.waitForTimeout(600);
  await page.getByRole('button', { name: 'Upload this file', exact: true }).click();
  await page.waitForFunction(() => {
    const masks = Array.from(document.querySelectorAll('.yui3-widget-mask.moodle-dialogue-lightbox'));
    return !masks.some((m) => { const r = m.getBoundingClientRect(); const cs = getComputedStyle(m); return r.width > 0 && r.height > 0 && cs.display !== 'none' && cs.visibility !== 'hidden'; });
  }, undefined, { timeout: 20000 });
  await page.waitForTimeout(400);
  await Promise.all([page.waitForNavigation({ waitUntil: 'domcontentloaded', timeout: 60000 }), page.locator('#id_submitbutton').click()]);
  await page.waitForLoadState('networkidle', { timeout: 60000 }).catch(() => {});
  await page.waitForTimeout(600);
  await notePage('assignment saved draft page');
  const draftLines = await lines(page);
  const draft = { observedAt: stamp(), url: page.url(), relevant: draftLines.filter((s) => /submission|submit|draft|submitted|grading|status|file|anna-answer|Done|To do/i.test(s)).slice(0, 60) };
  await page.screenshot({ path: path.join(evidenceDir, 'anna-assignment-draft.png'), fullPage: true });
  let submit = page.getByRole('button', { name: 'Submit assignment', exact: true });
  if (!(await submit.count())) throw new Error('Submit assignment button not found');
  await Promise.all([page.waitForLoadState('domcontentloaded'), submit.first().click()]);
  await page.waitForLoadState('networkidle', { timeout: 60000 }).catch(() => {});
  await page.waitForTimeout(700);
  const confirmLines = await lines(page);
  if (/Confirm submission|Are you sure/i.test(confirmLines.join(' '))) {
    const continueButton = page.locator('#id_submitbutton:visible');
    if (!(await continueButton.count())) throw new Error('Continue confirmation button not found');
    await Promise.all([page.waitForNavigation({ waitUntil: 'domcontentloaded', timeout: 60000 }), continueButton.first().click()]);
    await page.waitForLoadState('networkidle', { timeout: 60000 }).catch(() => {});
    await page.waitForTimeout(700);
  }
  await notePage('assignment submitted page');
  const submittedLines = await lines(page);
  const submitted = { observedAt: stamp(), url: page.url(), relevant: submittedLines.filter((s) => /submission|submit|draft|submitted|grading|status|file|anna-answer|Done|To do/i.test(s)).slice(0, 80) };
  await page.screenshot({ path: path.join(evidenceDir, 'anna-assignment-submitted.png'), fullPage: true });
  scales.push(await scale(page, 'anna', 'anna-step2-after-quiz-and-assignment'));

  await page.goto(baseUrl + '/course/view.php?id=3', { waitUntil: 'domcontentloaded', timeout: 60000 });
  await page.waitForLoadState('networkidle', { timeout: 60000 }).catch(() => {});
  await page.waitForTimeout(700);
  await dismissTour(page);
  await notePage('course main page after completion');
  const courseLines = await lines(page);
  const courseShot = path.join(evidenceDir, 'anna-100-course.png');
  await page.screenshot({ path: courseShot, fullPage: true });
  observations.anna = {
    observedAt: stamp(),
    quizResult,
    draft,
    submitted,
    courseAfter: { url: page.url(), relevant: courseLines.filter((s) => /Лекция|видео|Тест|Домашн|Done|To do|complete|progress|%/i.test(s)).slice(0, 80), screenshot: rel(courseShot) },
    scales,
    visitedPages: visited,
    videoElementsSeenInDay4Session: visited.reduce((n, v) => n + v.videoElements, 0),
    lecturePageOpenedInDay4Session: visited.some((v) => /mod\/page\/view\.php/.test(v.url)),
    player_time_s_in_day4_session: 0,
  };
  console.log('anna scales: ' + scales.map((s) => s.relevant.join(' ')).join(' -> '));
  await context.close();
}

async function studentScales(browser, observations) {
  observations.studentScales = [];
  for (const username of ['test1', 'test2', 'test3', 'test4']) {
    const { context, page } = await newPage(browser);
    await login(page, username);
    const item = await scale(page, username, `${username}-day4`);
    observations.studentScales.push(item);
    console.log(`${username}: ${item.relevant.join(' ')}`);
    await context.close();
  }
}

(async () => {
  const observations = { startedAt: stamp(), baseUrl };
  const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe', headless: true, args: ['--no-sandbox', '--disable-gpu', '--lang=en-US', '--mute-audio', '--autoplay-policy=no-user-gesture-required'] });
  try {
    observations.teacherReports = {};
    observations.teacherReports.before = await captureTeacherReport(browser, 'before');
    console.log('teacher report before captured');
    await completeAnna(browser, observations);
    observations.teacherReports.after = await captureTeacherReport(browser, 'after');
    console.log('teacher report after captured');
    await studentScales(browser, observations);
  } finally {
    await browser.close();
  }
  observations.finishedAt = stamp();
  fs.writeFileSync(path.join(evidenceDir, 'browser-day4-observations.json'), JSON.stringify(observations, null, 2), 'utf8');
})().catch((e) => { console.error(e.stack || e); process.exit(1); });
