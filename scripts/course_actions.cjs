// Общие шаги двух опытов на учебном стенде COURSE1 с русским интерфейсом.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

function activityActions({base, bank, fixture, open, shot}) {
  const answerFile = path.basename(fixture);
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

  async function submit(page, onDraft) {
    await button(page, /^Добавить ответ на задание$/).click();
    await page.locator('.fp-btn-add a:visible').first().click();
    await page.locator('.fp-repo:visible').filter({hasText:'Загрузить файл'}).first().click();
    await page.locator('.fp-upload-form input[type=file],.file-picker input[type=file]').first().setInputFiles(fixture);
    await button(page, /^Загрузить этот файл$/).click();
    await page.locator('.fp-content .fp-filename').filter({hasText:answerFile}).first().waitFor();
    await page.locator('#id_submitbutton').click();
    const send = button(page, /^Отправить ответ на задание|^Отправить на проверку/);
    await send.waitFor();
    const draft = await onDraft();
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
    return draft;
  }

  return {quiz, submit};
}

module.exports = {activityActions};
