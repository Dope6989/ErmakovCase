// Day 2, participant 5 (analytics-as-is).
// anna: opens the Page resource without starting playback.
// p5_student_03: opens the same Page resource and plays the whole local video.
// boris is not used here: the interrupted first attempt is documented separately in Day2.md.
// Requires playwright-core (PW_CORE) and installed Google Chrome.
const fs = require('fs');
const path = require('path');
const { chromium } = require(process.env.PW_CORE || 'playwright-core');

const baseUrl = process.env.P5_BASE_URL || 'http://localhost:18080';
const root = path.resolve(__dirname, '..');
const evidenceDir = path.join(root, 'evidence', 'day2');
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
const passwordFor = (username) => (username === 'p5_student_03'
  ? csvUsers[0].password
  : csvUsers.find((u) => u.username === username).password);

async function login(page, username) {
  await page.goto(baseUrl + '/login/index.php', { waitUntil: 'domcontentloaded', timeout: 60000 });
  await page.waitForSelector('#username', { timeout: 30000 });
  await page.fill('#username', username);
  await page.fill('#password', passwordFor(username));
  await Promise.all([page.waitForLoadState('domcontentloaded'), page.click('#loginbtn')]);
  await page.waitForLoadState('networkidle', { timeout: 60000 }).catch(() => {});
  if (/\/login\/index\.php/.test(page.url()) && (await page.locator('#loginerrormessage').count())) {
    throw new Error('Login failed for ' + username);
  }
}

async function dismissTour(page) {
  const gotit = page.getByRole('button', { name: 'Got it', exact: true });
  if (await gotit.count()) {
    await gotit.click();
    await page.waitForTimeout(500);
  }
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
    relevantText: lines.filter((s) => /Лекция|видео|Тест|Домашн|To do|Done|complete|progress|%/i.test(s)).slice(0, 60),
    progressElements: await page.evaluate(() => Array.from(document.querySelectorAll('.activity-completion, .progress, [role="progressbar"], .course-progress, [data-region="completion"]'))
      .map((el) => ({
        className: el.className && el.className.baseVal !== undefined ? el.className.baseVal : el.className,
        text: (el.innerText || el.textContent || '').trim().replace(/\s+/g, ' ').slice(0, 200),
        ariaValueNow: el.getAttribute('aria-valuenow'),
        ariaValueText: el.getAttribute('aria-valuetext'),
      })).filter((x) => x.text || x.ariaValueText || x.ariaValueNow).slice(0, 30)),
  };
}

async function openLectureWithoutPlayback(browser, observations) {
  const username = 'anna';
  const context = await browser.newContext({ viewport: { width: 1440, height: 1000 }, locale: 'en-US', deviceScaleFactor: 1 });
  const page = await context.newPage();
  await login(page, username);
  await page.goto(baseUrl + '/course/view.php?id=3', { waitUntil: 'domcontentloaded', timeout: 60000 });
  await page.waitForLoadState('networkidle', { timeout: 60000 }).catch(() => {});
  await page.waitForTimeout(1000);
  await dismissTour(page);

  // Normal navigation to the Page resource. No play() or user click on the player.
  await page.goto(baseUrl + '/mod/page/view.php?id=4', { waitUntil: 'domcontentloaded', timeout: 60000 });
  await page.waitForLoadState('networkidle', { timeout: 60000 }).catch(() => {});
  await page.waitForSelector('video', { timeout: 30000 });
  await page.waitForTimeout(1500);
  const playerAfterOpen = await readVideoState(page);
  const pageAfterOpen = await readPageState(page);
  const screenshotPlayer = path.join(evidenceDir, 'anna-open-without-play.png');
  await page.screenshot({ path: screenshotPlayer, fullPage: true });

  // Return to general pages and capture the completion result.
  await page.goto(baseUrl + '/course/view.php?id=3', { waitUntil: 'domcontentloaded', timeout: 60000 });
  await page.waitForLoadState('networkidle', { timeout: 60000 }).catch(() => {});
  await page.waitForTimeout(1000);
  await dismissTour(page);
  const courseAfter = await readPageState(page);
  const screenshotCourse = path.join(evidenceDir, 'anna-after-open-course.png');
  await page.screenshot({ path: screenshotCourse, fullPage: true });

  await page.goto(baseUrl + '/my/courses.php', { waitUntil: 'domcontentloaded', timeout: 60000 });
  await page.waitForLoadState('networkidle', { timeout: 60000 }).catch(() => {});
  await page.waitForTimeout(1000);
  await dismissTour(page);
  const overviewAfter = await readPageState(page);
  const screenshotOverview = path.join(evidenceDir, 'anna-after-open-mycourses.png');
  await page.screenshot({ path: screenshotOverview, fullPage: true });

  observations.push({
    profile: username,
    experiment: 'open_without_playback',
    action: 'Opened /mod/page/view.php?id=4 and did not call play() or click the player.',
    observedAt: new Date().toISOString(),
    playerAfterOpen,
    pageAfterOpen,
    courseAfter,
    overviewAfter,
    screenshots: [screenshotPlayer, screenshotCourse, screenshotOverview].map((p) => path.relative(root, p).replace(/\\/g, '/')),
  });
  await context.close();
}

async function openLectureAndWatchFully(browser, observations) {
  const username = 'p5_student_03';
  const context = await browser.newContext({ viewport: { width: 1440, height: 1000 }, locale: 'en-US', deviceScaleFactor: 1 });
  const page = await context.newPage();
  await login(page, username);
  await page.goto(baseUrl + '/course/view.php?id=3', { waitUntil: 'domcontentloaded', timeout: 60000 });
  await page.waitForLoadState('networkidle', { timeout: 60000 }).catch(() => {});
  await page.waitForTimeout(1000);
  await dismissTour(page);

  await page.goto(baseUrl + '/mod/page/view.php?id=4', { waitUntil: 'domcontentloaded', timeout: 60000 });
  await page.waitForLoadState('networkidle', { timeout: 60000 }).catch(() => {});
  await page.waitForSelector('video', { timeout: 30000 });
  await page.waitForFunction(() => {
    const v = document.querySelector('video');
    return v && Number.isFinite(v.duration) && v.duration > 0 && v.readyState >= 2;
  }, undefined, { timeout: 30000 });
  const playerBeforePlay = await readVideoState(page);

  // Start normal real-time playback from the beginning, rate 1, no seeking.
  const playStartedAt = new Date().toISOString();
  await page.evaluate(async () => {
    const v = document.querySelector('video');
    v.muted = false;
    await v.play();
  });
  await page.waitForFunction(() => {
    const v = document.querySelector('video');
    return v && !v.paused && v.currentTime > 0.5;
  }, undefined, { timeout: 15000 });
  const playerWhilePlaying = await readVideoState(page);
  const screenshotPlaying = path.join(evidenceDir, `${username}-full-playing.png`);
  await page.screenshot({ path: screenshotPlaying, fullPage: true });
  console.error(`[${username}] playback started: duration=${playerBeforePlay.duration_s}s current=${playerWhilePlaying.currentTime_s}s`);

  // Real-time full playback; wait for the ended event. No seek operations are performed.
  await page.waitForFunction(() => {
    const v = document.querySelector('video');
    return v && v.ended === true;
  }, undefined, { timeout: 200000, polling: 500 });
  const playEndedAt = new Date().toISOString();
  await page.waitForTimeout(500);
  const playerAfterEnd = await readVideoState(page);
  const screenshotEnd = path.join(evidenceDir, `${username}-full-ended.png`);
  await page.screenshot({ path: screenshotEnd, fullPage: true });
  console.error(`[${username}] playback ended: playedSeconds=${playerAfterEnd.playedSeconds_s}s pct=${playerAfterEnd.playedPct}`);

  // Capture the completion result on general pages.
  await page.goto(baseUrl + '/course/view.php?id=3', { waitUntil: 'domcontentloaded', timeout: 60000 });
  await page.waitForLoadState('networkidle', { timeout: 60000 }).catch(() => {});
  await page.waitForTimeout(1000);
  await dismissTour(page);
  const courseAfter = await readPageState(page);
  const screenshotCourse = path.join(evidenceDir, `${username}-after-full-course.png`);
  await page.screenshot({ path: screenshotCourse, fullPage: true });

  await page.goto(baseUrl + '/my/courses.php', { waitUntil: 'domcontentloaded', timeout: 60000 });
  await page.waitForLoadState('networkidle', { timeout: 60000 }).catch(() => {});
  await page.waitForTimeout(1000);
  await dismissTour(page);
  const overviewAfter = await readPageState(page);
  const screenshotOverview = path.join(evidenceDir, `${username}-after-full-mycourses.png`);
  await page.screenshot({ path: screenshotOverview, fullPage: true });

  observations.push({
    profile: username,
    experiment: 'full_playback_from_start_to_end',
    action: 'Opened /mod/page/view.php?id=4, pressed play, waited for ended in real time. No seeking.',
    observedAt: new Date().toISOString(),
    playStartedAt,
    playEndedAt,
    playerBeforePlay,
    playerWhilePlaying,
    playerAfterEnd,
    courseAfter,
    overviewAfter,
    screenshots: [screenshotPlaying, screenshotEnd, screenshotCourse, screenshotOverview].map((p) => path.relative(root, p).replace(/\\/g, '/')),
  });
  await context.close();
}

(async () => {
  const observations = [];
  const browser = await chromium.launch({
    executablePath: process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe',
    headless: true,
    args: [
      '--no-sandbox', '--disable-gpu', '--lang=en-US', '--mute-audio',
      '--autoplay-policy=no-user-gesture-required',
      '--disable-background-timer-throttling', '--disable-renderer-backgrounding',
      '--disable-backgrounding-occluded-windows',
    ],
  });
  try {
    await openLectureWithoutPlayback(browser, observations);
    console.error('[anna] open-only snapshot complete');
    fs.writeFileSync(path.join(evidenceDir, 'browser-day2-observations.json'), JSON.stringify(observations, null, 2), 'utf8');
    await openLectureAndWatchFully(browser, observations);
  } finally {
    await browser.close();
  }
  fs.writeFileSync(path.join(evidenceDir, 'browser-day2-observations.json'), JSON.stringify(observations, null, 2), 'utf8');
  for (const o of observations) {
    const p = o.playerAfterOpen || o.playerAfterEnd;
    console.log(JSON.stringify({
      profile: o.profile,
      experiment: o.experiment,
      duration_s: p.duration_s,
      playedSeconds_s: p.playedSeconds_s,
      playedPct: p.playedPct,
      playedRanges_s: p.playedRanges_s,
      paused: p.paused,
      ended: p.ended,
      currentTime_s: p.currentTime_s,
      overviewRelevant: o.overviewAfter.relevantText.slice(0, 12),
    }));
  }
})().catch((error) => {
  console.error(error && error.stack ? error.stack : String(error));
  process.exit(1);
});
