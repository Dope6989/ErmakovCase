// Captures zero-state evidence for three student profiles and the teacher report.
// Run with Node.js; set PW_CORE to an installed playwright-core module if it is not resolvable.
const fs = require('fs');
const path = require('path');
const { chromium } = require(process.env.PW_CORE || 'playwright-core');

const baseUrl = process.env.P5_BASE_URL || 'http://localhost:18080';
const root = path.resolve(__dirname, '..');
const evidenceDir = path.join(root, 'evidence', 'baseline');
fs.mkdirSync(evidenceDir, { recursive: true });

function readTrainingUsers() {
  const csvPath = process.env.P5_USERS_CSV || path.join(root, '.runtime', 'stand', 'moodle_local', 'users.csv');
  const csv = fs.readFileSync(csvPath, 'utf8').replace(/^\uFEFF/, '').trim();
  const lines = csv.split(/\r?\n/);
  const header = lines[0].split(',');
  return lines.slice(1).map((line) => {
    const values = line.split(',');
    return Object.fromEntries(header.map((key, i) => [key, values[i]]));
  });
}

const csvUsers = readTrainingUsers();
const trainingPassword = csvUsers[0].password;
const profiles = [
  { username: 'anna', password: csvUsers.find((u) => u.username === 'anna').password, role: 'student' },
  { username: 'boris', password: csvUsers.find((u) => u.username === 'boris').password, role: 'student' },
  { username: 'p5_student_03', password: trainingPassword, role: 'student' },
];

function stamp() {
  return new Date().toISOString();
}

async function login(page, username, password) {
  await page.goto(baseUrl + '/login/index.php', { waitUntil: 'domcontentloaded', timeout: 60000 });
  await page.waitForSelector('#username', { timeout: 30000 });
  await page.fill('#username', username);
  await page.fill('#password', password);
  await Promise.all([
    page.waitForLoadState('domcontentloaded'),
    page.click('#loginbtn'),
  ]);
  await page.waitForLoadState('networkidle', { timeout: 60000 }).catch(() => {});
  const url = page.url();
  if (/\/login\/index\.php/.test(url) && (await page.locator('#loginerrormessage').count())) {
    throw new Error('Login failed for ' + username + ': ' + (await page.locator('#loginerrormessage').innerText()));
  }
}

async function snapshotStudent(browser, profile, observations) {
  const context = await browser.newContext({
    viewport: { width: 1440, height: 1000 },
    locale: 'en-US',
    deviceScaleFactor: 1,
  });
  const page = await context.newPage();
  await login(page, profile.username, profile.password);
  const afterLoginUrl = page.url();

  // Open only the course main page. Do not open the Page resource, quiz or assignment.
  await page.goto(baseUrl + '/course/view.php?id=3', { waitUntil: 'domcontentloaded', timeout: 60000 });
  await page.waitForLoadState('networkidle', { timeout: 60000 }).catch(() => {});
  await page.waitForTimeout(1500);
  // Dismiss the first-visit product tour; it is not part of the course and opens no activity.
  const gotit = page.getByRole('button', { name: 'Got it', exact: true });
  if (await gotit.count()) {
    await gotit.click();
    await page.waitForTimeout(700);
  }

  const title = await page.title();
  const bodyText = await page.locator('body').innerText();
  const progressCandidates = bodyText.split(/\r?\n/).map((s) => s.trim()).filter((s) => /%|progress|completed|complete|Лекция|Тест|Домашн|видео|%/.test(s));
  const progressEls = await page.evaluate(() => Array.from(document.querySelectorAll('*'))
    .filter((el) => {
      const cls = el.className && el.className.baseVal !== undefined ? el.className.baseVal : el.className;
      return typeof cls === 'string' && /progress|completion/i.test(cls);
    })
    .map((el) => ({
      tag: el.tagName,
      className: el.className && el.className.baseVal !== undefined ? el.className.baseVal : el.className,
      text: (el.innerText || el.textContent || '').trim().replace(/\s+/g, ' ').slice(0, 300),
      ariaValueNow: el.getAttribute('aria-valuenow'),
      ariaValueText: el.getAttribute('aria-valuetext'),
      ariaLabel: el.getAttribute('aria-label'),
    })).filter((el) => el.text || el.ariaValueNow || el.ariaValueText || el.ariaLabel).slice(0, 30));
  const videoCount = await page.locator('video').count();
  const screenshotPath = path.join(evidenceDir, `${profile.username}-before.png`);
  await page.screenshot({ path: screenshotPath, fullPage: true });

  // The My courses overview shows the course-level progress card.
  await page.goto(baseUrl + '/my/courses.php', { waitUntil: 'domcontentloaded', timeout: 60000 });
  await page.waitForLoadState('networkidle', { timeout: 60000 }).catch(() => {});
  await page.waitForTimeout(1000);
  const overviewGotit = page.getByRole('button', { name: 'Got it', exact: true });
  if (await overviewGotit.count()) {
    await overviewGotit.click();
    await page.waitForTimeout(700);
  }
  const overviewText = await page.locator('body').innerText();
  const overviewLines = overviewText.split(/\r?\n/).map((s) => s.trim()).filter((s) => s && /%|progress|COURSE1/i.test(s));
  const overviewProgressEls = await page.evaluate(() => Array.from(document.querySelectorAll('*'))
    .filter((el) => {
      const cls = el.className && el.className.baseVal !== undefined ? el.className.baseVal : el.className;
      return typeof cls === 'string' && /progress|completion/i.test(cls);
    })
    .map((el) => ({
      tag: el.tagName,
      className: el.className && el.className.baseVal !== undefined ? el.className.baseVal : el.className,
      text: (el.innerText || el.textContent || '').trim().replace(/\s+/g, ' ').slice(0, 300),
      ariaValueNow: el.getAttribute('aria-valuenow'),
      ariaValueText: el.getAttribute('aria-valuetext'),
    })).filter((el) => el.text || el.ariaValueNow || el.ariaValueText).slice(0, 30));
  const overviewScreenshot = path.join(evidenceDir, `${profile.username}-mycourses.png`);
  await page.screenshot({ path: overviewScreenshot, fullPage: true });
  observations.push({
    profile: profile.username,
    role: profile.role,
    observedAt: stamp(),
    afterLoginUrl,
    courseUrl: page.url(),
    title,
    videoElementsOnCoursePage: videoCount,
    progressElements: progressEls,
    relevantTextLines: progressCandidates.slice(0, 40),
    screenshot: path.relative(root, screenshotPath).replace(/\\/g, '/'),
    overviewUrl: page.url(),
    overviewRelevantTextLines: overviewLines.slice(0, 40),
    overviewProgressElements: overviewProgressEls,
    overviewScreenshot: path.relative(root, overviewScreenshot).replace(/\\/g, '/'),
  });
  await context.close();
}

async function snapshotTeacher(browser, username, password, observations) {
  const context = await browser.newContext({
    viewport: { width: 1440, height: 1000 },
    locale: 'en-US',
    deviceScaleFactor: 1,
  });
  const page = await context.newPage();
  await login(page, username, password);

  await page.goto(baseUrl + '/course/view.php?id=3', { waitUntil: 'domcontentloaded', timeout: 60000 });
  await page.waitForLoadState('networkidle', { timeout: 60000 }).catch(() => {});
  await page.waitForTimeout(1000);
  await page.screenshot({ path: path.join(evidenceDir, 'teacher-course.png'), fullPage: true });
  const teacherText = await page.locator('body').innerText();

  // Activity completion report for COURSE1.
  await page.goto(baseUrl + '/report/progress/index.php?course=3', { waitUntil: 'domcontentloaded', timeout: 60000 });
  await page.waitForLoadState('networkidle', { timeout: 60000 }).catch(() => {});
  await page.waitForTimeout(1000);
  const reportUrl = page.url();
  const reportText = await page.locator('body').innerText();
  await page.screenshot({ path: path.join(evidenceDir, 'teacher-completion-report.png'), fullPage: true });
  observations.push({
    profile: username,
    role: 'editingteacher',
    observedAt: stamp(),
    courseUrl: baseUrl + '/course/view.php?id=3',
    teacherCourseRelevantText: teacherText.split(/\r?\n/).map((s) => s.trim()).filter(Boolean).slice(0, 80),
    reportUrl,
    reportTitle: await page.title(),
    reportRelevantText: reportText.split(/\r?\n/).map((s) => s.trim()).filter((s) => s && (/anna|boris|p5_student_03|complete|completion|Лекция|Тест|Домашн|progress|%/i.test(s))).slice(0, 80),
    screenshots: ['evidence/baseline/teacher-course.png', 'evidence/baseline/teacher-completion-report.png'],
  });
  await context.close();
}

(async () => {
  const observations = [];
  const browser = await chromium.launch({
    executablePath: process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe',
    headless: true,
    args: ['--no-sandbox', '--disable-gpu', '--lang=en-US'],
  });
  try {
    for (const profile of profiles) {
      await snapshotStudent(browser, profile, observations);
    }
    const teacher = csvUsers.find((u) => u.username === 'teacher');
    await snapshotTeacher(browser, teacher.username, teacher.password, observations);
  } finally {
    await browser.close();
  }
  fs.writeFileSync(path.join(evidenceDir, 'browser-observations.json'), JSON.stringify(observations, null, 2), 'utf8');
  for (const item of observations) {
    if (item.role === 'student') {
      console.log(`${item.profile}: title=${item.title}; videos=${item.videoElementsOnCoursePage}`);
      console.log('  progressElements=' + JSON.stringify(item.progressElements));
      console.log('  relevant=' + JSON.stringify(item.relevantTextLines.slice(0, 16)));
    } else {
      console.log(`${item.profile}: report=${item.reportUrl}; title=${item.reportTitle}`);
      console.log('  reportRelevant=' + JSON.stringify(item.reportRelevantText.slice(0, 30)));
    }
  }
})().catch((error) => {
  console.error(error && error.stack ? error.stack : String(error));
  process.exit(1);
});
