// Day 3, participant 5 (analytics-as-is): browser measurements for independent experiments.
// Usage: node day3_runs.cjs seek|quiz-wrong|quiz-correct|assign-draft|assign-submit
const fs = require('fs');
const path = require('path');
const { chromium } = require(process.env.PW_CORE || 'playwright-core');
const mode = process.argv[2];
if (!mode) throw new Error('Mode is required');
const baseUrl = process.env.P5_BASE_URL || 'http://localhost:18080';
const root = path.resolve(__dirname, '..');
const evidenceDir = path.join(root, 'evidence', 'day3');
fs.mkdirSync(evidenceDir, { recursive: true });
const csvPath = process.env.P5_USERS_CSV || path.join(root, '.runtime', 'stand', 'moodle_local', 'users.csv');
const csvLines = fs.readFileSync(csvPath, 'utf8').replace(/^\uFEFF/, '').trim().split(/\r?\n/);
const header = csvLines[0].split(',');
const csvUsers = csvLines.slice(1).map((line) => Object.fromEntries(header.map((h, i) => [h, line.split(',')[i]])));
const passwordFor = (username) => (csvUsers.find((u) => u.username === username) || csvUsers[0]).password;
const stamp = () => new Date().toISOString();
const rel = (p) => path.relative(root, p).replace(/\\/g, '/');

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
  const b = page.getByRole('button', { name: 'Got it', exact: true });
  if (await b.count()) { await b.click(); await page.waitForTimeout(500); }
}
async function textOf(page) {
  return (await page.locator('body').innerText()).split(/\r?\n/).map((s) => s.trim()).filter(Boolean);
}
async function captureOverview(page, prefix) {
  await page.goto(baseUrl + '/my/courses.php', { waitUntil: 'domcontentloaded', timeout: 60000 });
  await page.waitForLoadState('networkidle', { timeout: 60000 }).catch(() => {});
  await page.waitForTimeout(700);
  await dismissTour(page);
  const lines = await textOf(page);
  const shot = path.join(evidenceDir, `${prefix}-mycourses.png`);
  await page.screenshot({ path: shot, fullPage: true });
  return { url: page.url(), relevant: lines.filter((s) => /complete|progress|%/i.test(s)).slice(0, 30), screenshot: rel(shot) };
}
async function captureCourse(page, prefix) {
  await page.goto(baseUrl + '/course/view.php?id=3', { waitUntil: 'domcontentloaded', timeout: 60000 });
  await page.waitForLoadState('networkidle', { timeout: 60000 }).catch(() => {});
  await page.waitForTimeout(700);
  await dismissTour(page);
  const lines = await textOf(page);
  const shot = path.join(evidenceDir, `${prefix}-course.png`);
  await page.screenshot({ path: shot, fullPage: true });
  return { url: page.url(), relevant: lines.filter((s) => /Лекция|видео|Тест|Домашн|To do|Done|complete|progress|%/i.test(s)).slice(0, 60), screenshot: rel(shot) };
}
async function readVideo(page) {
  return await page.evaluate(() => {
    const v = document.querySelector('video');
    if (!v) return { found: false };
    const ranges = [];
    for (let i = 0; i < v.played.length; i++) ranges.push({ start: v.played.start(i), end: v.played.end(i) });
    const played = ranges.reduce((s, r) => s + (r.end - r.start), 0);
    return { found: true, duration_s: v.duration, currentTime_s: v.currentTime, playedRanges_s: ranges, playedSeconds_s: played, playedPct: v.duration ? played / v.duration * 100 : null, paused: v.paused, ended: v.ended, readyState: v.readyState, playbackRate: v.playbackRate, errorCode: v.error ? v.error.code : null, source: v.currentSrc };
  });
}

async function runSeek(browser) {
  const username = 'test1';
  const context = await browser.newContext({ viewport: { width: 1440, height: 1000 }, locale: 'en-US' });
  const page = await context.newPage();
  await login(page, username);
  await page.goto(baseUrl + '/mod/page/view.php?id=4', { waitUntil: 'domcontentloaded', timeout: 60000 });
  await page.waitForLoadState('networkidle', { timeout: 60000 }).catch(() => {});
  await page.waitForSelector('video', { timeout: 30000 });
  await page.waitForFunction(() => { const v = document.querySelector('video'); return v && Number.isFinite(v.duration) && v.duration > 0 && v.readyState >= 2; }, undefined, { timeout: 30000 });
  const before = await readVideo(page);
  await page.evaluate(async () => { await document.querySelector('video').play(); });
  // Play the opening normally for about two seconds.
  await page.waitForFunction(() => { const v = document.querySelector('video'); return v && v.currentTime >= 2.0; }, undefined, { timeout: 15000, polling: 50 });
  const afterOpening = await readVideo(page);
  // Seek close to the end (last three seconds), then continue normal playback to ended.
  await page.evaluate(() => { const v = document.querySelector('video'); v.currentTime = v.duration - 3.0; });
  await page.waitForTimeout(250);
  const afterSeek = await readVideo(page);
  const shotSeek = path.join(evidenceDir, `${username}-after-seek-playing.png`);
  await page.screenshot({ path: shotSeek, fullPage: true });
  await page.waitForFunction(() => { const v = document.querySelector('video'); return v && v.ended === true; }, undefined, { timeout: 20000, polling: 100 });
  await page.waitForTimeout(300);
  const afterEnd = await readVideo(page);
  const shotEnd = path.join(evidenceDir, `${username}-ended.png`);
  await page.screenshot({ path: shotEnd, fullPage: true });
  const course = await captureCourse(page, `${username}-after-seek`);
  const overview = await captureOverview(page, `${username}-after-seek`);
  const result = { profile: username, experiment: 'play_2s_seek_to_last_3s_play_to_end', observedAt: stamp(), before, afterOpening, afterSeek, afterEnd, courseAfter: course, overviewAfter: overview, screenshots: [rel(shotSeek), rel(shotEnd), course.screenshot, overview.screenshot] };
  fs.writeFileSync(path.join(evidenceDir, `${username}-browser.json`), JSON.stringify(result, null, 2), 'utf8');
  console.log(JSON.stringify({ profile: username, duration: afterEnd.duration_s, afterOpening: afterOpening.playedRanges_s, afterEnd: afterEnd.playedRanges_s, playedSeconds: afterEnd.playedSeconds_s, playedPct: afterEnd.playedPct, ended: afterEnd.ended, overview: overview.relevant }));
  await context.close();
}

async function runQuiz(browser, username, which) {
  const context = await browser.newContext({ viewport: { width: 1440, height: 1000 }, locale: 'en-US' });
  const page = await context.newPage();
  await login(page, username);
  await page.goto(baseUrl + '/mod/quiz/view.php?id=6', { waitUntil: 'domcontentloaded', timeout: 60000 });
  await page.waitForLoadState('networkidle', { timeout: 60000 }).catch(() => {});
  await Promise.all([page.waitForLoadState('domcontentloaded'), page.getByRole('button', { name: 'Attempt quiz', exact: true }).click()]);
  await page.waitForLoadState('networkidle', { timeout: 60000 }).catch(() => {});
  await page.waitForSelector('input[type=radio]', { timeout: 30000 });
  // Answer order is shuffled per attempt. Select by visible option text.
  const correctTexts = ['Клавиатура', '1024', 'HTML', 'Операционная система', '101'];
  const questions = page.locator('.que');
  const qcount = await questions.count();
  if (qcount !== 5) throw new Error('Expected 5 question blocks, got ' + qcount);
  for (let i = 0; i < 5; i++) {
    const radios = questions.nth(i).getByRole('radio');
    const count = await radios.count();
    let chosen = -1;
    for (let j = 0; j < count; j++) {
      const labelText = await radios.nth(j).evaluate((el) => {
        const id = el.getAttribute('aria-labelledby');
        return id ? (document.getElementById(id)?.textContent || '') : '';
      });
      const isCorrect = labelText.includes(correctTexts[i]);
      if ((which === 'correct' && isCorrect) || (which === 'wrong' && !isCorrect)) {
        chosen = j;
        break;
      }
    }
    if (chosen < 0) throw new Error(`Suitable option not found for question ${i + 1}`);
    await radios.nth(chosen).check();
  }
  const shotFilled = path.join(evidenceDir, `${username}-answers-selected.png`);
  await page.screenshot({ path: shotFilled, fullPage: true });
  await Promise.all([page.waitForNavigation({ waitUntil: 'domcontentloaded', timeout: 60000 }), page.locator('#mod_quiz-next-nav').click()]);
  await page.waitForLoadState('networkidle', { timeout: 60000 }).catch(() => {});
  await page.waitForTimeout(700);
  const summaryLines = await textOf(page);
  const shotSummary = path.join(evidenceDir, `${username}-summary-before-submit.png`);
  await page.screenshot({ path: shotSummary, fullPage: true });
  // The confirmation may be a modal dialog. Click the first visible submit button.
  const submitButtons = page.locator('button:visible, input[type=submit]:visible').filter({ hasText: /Submit all and finish/i });
  let count = await submitButtons.count();
  if (!count) {
    const valueButtons = page.locator('input[type=submit]:visible').evaluateAll((els) => els.map((e) => e.value));
    throw new Error('No visible Submit all and finish button; visible inputs=' + JSON.stringify(valueButtons) + '; url=' + page.url());
  }
  await submitButtons.first().click();
  await page.waitForTimeout(800);
  // Moodle opens a YUI confirmation dialogue; confirm it explicitly.
  const confirm = page.locator('.moodle-dialogue-base[aria-hidden="false"] button:visible, .modal.show button:visible').filter({ hasText: /Submit all and finish|Yes|Confirm/i });
  if (await confirm.count()) {
    const shotConfirm = path.join(evidenceDir, `${username}-confirm-dialog.png`);
    await page.screenshot({ path: shotConfirm, fullPage: true });
    await Promise.all([page.waitForNavigation({ waitUntil: 'domcontentloaded', timeout: 60000 }), confirm.last().click()]);
    await page.waitForLoadState('networkidle', { timeout: 60000 }).catch(() => {});
    await page.waitForTimeout(1000);
  } else if (/summary\.php/.test(page.url())) {
    const visibleDialogText = await page.locator('.moodle-dialogue-base[aria-hidden="false"], .modal.show').allInnerTexts().catch(() => []);
    throw new Error('Confirmation dialogue not found; url=' + page.url() + '; text=' + JSON.stringify(visibleDialogText).slice(0, 1000));
  }
  const resultLines = await textOf(page);
  const shotResult = path.join(evidenceDir, `${username}-result.png`);
  await page.screenshot({ path: shotResult, fullPage: true });
  console.log(JSON.stringify({ username, which, filled: rel(shotFilled), summary: rel(shotSummary), result: rel(shotResult), summaryRelevant: summaryLines.filter((s) => /answer|submit|attempt|question|not yet|finish/i.test(s)).slice(0, 40), resultUrl: page.url(), resultRelevant: resultLines.filter((s) => /grade|mark|score|out of|correct|incorrect|submitted|summary|attempt|answer|finish|complete/i.test(s)).slice(0, 80) }));
  fs.writeFileSync(path.join(evidenceDir, `${username}-quiz-browser.json`), JSON.stringify({ username, which, observedAt: stamp(), summaryUrl: page.url(), summaryRelevant: summaryLines.slice(0, 120), resultRelevant: resultLines.slice(0, 160), screenshots: [rel(shotFilled), rel(shotSummary), rel(shotResult)] }, null, 2), 'utf8');
  await context.close();
}

async function runAssignment(browser, stage) {
  const username = 'test4';
  const context = await browser.newContext({ viewport: { width: 1440, height: 1000 }, locale: 'en-US' });
  const page = await context.newPage();
  await login(page, username);
  await page.goto(baseUrl + '/mod/assign/view.php?id=7', { waitUntil: 'domcontentloaded', timeout: 60000 });
  await page.waitForLoadState('networkidle', { timeout: 60000 }).catch(() => {});
  if (stage === 'draft') {
    const add = page.getByRole('button', { name: 'Add submission', exact: true });
    if (await add.count()) {
      await Promise.all([page.waitForLoadState('domcontentloaded'), add.click()]);
      await page.waitForLoadState('networkidle', { timeout: 60000 }).catch(() => {});
    }
    await page.waitForSelector('.filemanager .fp-btn-add a', { timeout: 30000 });
    await page.locator('.filemanager .fp-btn-add a').first().click();
    await page.getByText('Upload a file', { exact: true }).click();
    const fileInput = page.locator('input[type=file][name="repo_upload_file"]');
    await fileInput.waitFor({ state: 'visible', timeout: 20000 });
    await page.waitForTimeout(800);
    const [fileChooser] = await Promise.all([page.waitForEvent('filechooser'), fileInput.click()]);
    await fileChooser.setFiles(path.join(evidenceDir, 'test4-answer.txt'));
    await page.waitForFunction(() => {
      const i = document.querySelector('input[type=file][name="repo_upload_file"]');
      return i && i.files && i.files.length === 1;
    }, undefined, { timeout: 10000 });
    await page.waitForTimeout(800);
    const shotChosen = path.join(evidenceDir, `${username}-file-chosen.png`);
    await page.screenshot({ path: shotChosen, fullPage: true });
    await page.getByRole('button', { name: 'Upload this file', exact: true }).click();
    // Wait until the file picker dialogue and its modal mask close.
    await page.waitForFunction(() => {
      const masks = Array.from(document.querySelectorAll('.yui3-widget-mask.moodle-dialogue-lightbox'));
      return !masks.some((m) => {
        const r = m.getBoundingClientRect();
        const cs = getComputedStyle(m);
        return r.width > 0 && r.height > 0 && cs.display !== 'none' && cs.visibility !== 'hidden';
      });
    }, undefined, { timeout: 20000 }).catch(async (e) => {
      const shotErr = path.join(evidenceDir, `${username}-upload-dialog-stuck.png`);
      await page.screenshot({ path: shotErr, fullPage: true });
      const dialogs = await page.locator('.moodle-dialogue-base[aria-hidden="false"], .file-picker:visible').allInnerTexts().catch(() => []);
      throw new Error('Upload dialog did not close: ' + JSON.stringify(dialogs).slice(0, 1500));
    });
    await page.waitForTimeout(500);
    // Save the filemanager draft changes in the assignment form without submitting.
    await Promise.all([page.waitForNavigation({ waitUntil: 'domcontentloaded', timeout: 60000 }), page.locator('#id_submitbutton').click()]);
    await page.waitForLoadState('networkidle', { timeout: 60000 }).catch(() => {});
    await page.waitForTimeout(700);
    const lines = await textOf(page);
    const shotDraft = path.join(evidenceDir, `${username}-draft-saved.png`);
    await page.screenshot({ path: shotDraft, fullPage: true });
    const buttons = await page.locator('button:visible, input[type=submit]:visible').evaluateAll((els) => els.map((e) => ({ tag: e.tagName, id: e.id, name: e.name, value: e.value, text: (e.innerText || '').trim().replace(/\s+/g, ' ').slice(0, 80) })).filter((x) => x.text || x.value));
    fs.writeFileSync(path.join(evidenceDir, `${username}-draft-browser.json`), JSON.stringify({ username, stage: 'draft_saved', observedAt: stamp(), url: page.url(), relevantText: lines.filter((s) => /submission|submit|draft|submitted|grading|status|required|file|worktest-answer|completion|not been|saved|marked/i.test(s)).slice(0, 100), visibleButtons: buttons, screenshots: [rel(shotChosen), rel(shotDraft)] }, null, 2), 'utf8');
    console.log(JSON.stringify({ username, stage: 'draft_saved', url: page.url(), relevant: lines.filter((s) => /submission|submit|draft|submitted|grading|status|file|worktest-answer|saved/i.test(s)).slice(0, 40), buttons }));
  } else if (stage === 'submit') {
    const linesBefore = await textOf(page);
    const shotDraft = path.join(evidenceDir, `${username}-before-submit.png`);
    await page.screenshot({ path: shotDraft, fullPage: true });
    let submit = page.getByRole('button', { name: 'Submit assignment', exact: true });
    if (await submit.count() === 0) {
      // The button may be an input with value instead of a <button>.
      submit = page.locator('button:visible, input[type=submit]:visible').filter({ hasText: /Submit assignment/i });
    }
    let clickedVia = 'role';
    if (await submit.count() === 0) {
      const btn = page.locator('input[type=submit][value*="Submit"], button[type=submit]').filter({ has: page.locator('text=/Submit assignment/i') });
      if (await btn.count()) { submit = btn; clickedVia = 'css'; } else { throw new Error('Submit assignment button not found. Visible text tail: ' + JSON.stringify(linesBefore.slice(-40))); }
    }
    await Promise.all([page.waitForLoadState('domcontentloaded'), submit.first().click()]);
    await page.waitForLoadState('networkidle', { timeout: 60000 }).catch(() => {});
    await page.waitForTimeout(1000);
    // Confirmation screen has an input#id_submitbutton with value "Continue".
    const afterFirst = await textOf(page);
    if (/Confirm submission|Are you sure/i.test(afterFirst.join(' '))) {
      const shotConfirm = path.join(evidenceDir, `${username}-confirm-submit.png`);
      await page.screenshot({ path: shotConfirm, fullPage: true });
      const continueButton = page.locator('#id_submitbutton:visible');
      if (await continueButton.count()) {
        await Promise.all([page.waitForNavigation({ waitUntil: 'domcontentloaded', timeout: 60000 }), continueButton.first().click()]);
        await page.waitForLoadState('networkidle', { timeout: 60000 }).catch(() => {});
        await page.waitForTimeout(1000);
      } else {
        const visible = await page.locator('button:visible, input[type=submit]:visible').evaluateAll((els) => els.map((e) => ({ text: (e.innerText || '').trim(), value: e.value, id: e.id })));
        throw new Error('Confirmation button not found: ' + JSON.stringify(visible));
      }
    }
    const lines = await textOf(page);
    const shotSubmitted = path.join(evidenceDir, `${username}-submitted.png`);
    await page.screenshot({ path: shotSubmitted, fullPage: true });
    fs.writeFileSync(path.join(evidenceDir, `${username}-submitted-browser.json`), JSON.stringify({ username, stage: 'submitted', observedAt: stamp(), url: page.url(), relevantText: lines.filter((s) => /submission|submit|draft|submitted|grading|status|required|file|test4-answer|completion|marked|submitted for grading/i.test(s)).slice(0, 120), screenshots: [rel(shotDraft), rel(shotSubmitted)] }, null, 2), 'utf8');
    console.log(JSON.stringify({ username, stage: 'submitted', url: page.url(), relevant: lines.filter((s) => /submission|submit|draft|submitted|grading|status|file|worktest-answer|marked/i.test(s)).slice(0, 50) }));
  }
  await context.close();
}

(async () => {
  const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe', headless: true, args: ['--no-sandbox', '--disable-gpu', '--lang=en-US', '--mute-audio', '--autoplay-policy=no-user-gesture-required', '--disable-background-timer-throttling', '--disable-renderer-backgrounding', '--disable-backgrounding-occluded-windows'] });
  try {
    if (mode === 'seek') await runSeek(browser);
    else if (mode === 'quiz-wrong') await runQuiz(browser, 'test2', 'wrong');
    else if (mode === 'quiz-correct') await runQuiz(browser, 'test3', 'correct');
    else if (mode === 'assign-draft') await runAssignment(browser, 'draft');
    else if (mode === 'assign-submit') await runAssignment(browser, 'submit');
    else throw new Error('Unknown mode ' + mode);
  } finally {
    await browser.close();
  }
})().catch((e) => { console.error(e.stack || e); process.exit(1); });
