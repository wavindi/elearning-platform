import { expect, test } from '@playwright/test';
import { enter, open, toast, unique } from './helpers';

test('a teacher sets a test, the student takes it and the score is saved', async ({ page }) => {
  const title = unique('Times tables');

  await enter(page, 'Teacher');
  let tests = await open(page, 'Weekly Tests');
  await tests.getByRole('button', { name: 'Create weekly test' }).click();
  const form = page.locator('#modal form');
  await form.locator('[name=title]').fill(title);
  await form.locator('[name=qtext]').fill('7 × 8 = ?');
  await form.locator('[name=qchoices]').fill('54 | 56 | 64');
  await form.locator('[name=qanswer]').fill('56');
  await form.locator('[name=qpoints]').fill('5');
  await form.getByRole('button', { name: 'Create test' }).click();
  await expect(toast(page)).toHaveText('Test created');

  await tests.locator('.item', { hasText: title }).getByRole('button', { name: 'Assign' }).click();
  await form.locator('[name=target_id]').selectOption({ label: 'Lina · Demo Student · Year 5' });
  await form.getByRole('button', { name: 'Assign test' }).click();
  await expect(toast(page)).toHaveText('Test assigned');

  await enter(page, 'Student');
  tests = await open(page, 'My Tests');
  const item = tests.locator('.item', { hasText: title });
  await item.getByRole('button', { name: 'Start' }).click();
  await page.getByLabel('56').check();

  let message = '';
  page.once('dialog', (dialog) => {
    message = dialog.message();
    return dialog.accept();
  });
  await page.getByRole('button', { name: 'Submit answers' }).click();
  await expect(item).toContainText('5/5');
  await expect(item).toContainText('Completed');
  expect(message).toBe('Submitted: 5/5');
});

test('a student can submit a test in Arabic', async ({ page, request }) => {
  const title = unique('Quiz');
  const { token } = await (await request.post('api/auth/dev-login/teacher')).json();
  const headers = { Authorization: `Bearer ${token}` };
  const questions = [{ text: '9 - 4 = ?', type: 'mcq', choices: ['5', '6'], answer: '5', points: 2 }];
  const { id } = await (await request.post('api/tests', { headers, data: { title, questions } })).json();
  const assigned = await request.post(`api/tests/${id}/assign`, { headers, data: { target_kind: 'all', target_id: 0 } });
  expect(assigned.ok()).toBe(true);

  await page.goto('ar/');
  await page.getByRole('button', { name: 'التلميذ' }).click();
  await page.locator('#sideNav [data-page=tests]').click();
  const item = page.locator('#v-tests .item', { hasText: title });
  await item.locator('button').click();
  await page.getByLabel('6').check(); // the wrong answer
  page.once('dialog', (dialog) => dialog.accept());
  await page.locator('#modal form button').click();
  await expect(item).toContainText('0/2');
});

test('a student books an open lesson', async ({ page }) => {
  await enter(page, 'Student');
  const calendar = await open(page, 'My Lessons');
  const openSlots = calendar.getByRole('button', { name: 'Book', exact: true });
  await expect(openSlots.first()).toBeVisible();
  const before = await openSlots.count();

  await openSlots.first().click();
  await expect(toast(page)).toHaveText('Lesson booked');
  await expect(openSlots).toHaveCount(before - 1);
});

test('a parent message reaches the teacher', async ({ page }) => {
  const text = unique('Can we move the lesson?');

  await enter(page, 'Parent');
  let messages = await open(page, 'Messages');
  await messages.getByRole('button', { name: 'Message teacher' }).click();
  await page.locator('#modal textarea').fill(text);
  await page.getByRole('button', { name: 'Send', exact: true }).click();
  await expect(toast(page)).toHaveText('Message sent');

  await enter(page, 'Teacher');
  messages = await open(page, 'Messages');
  await expect(messages.locator('.item', { hasText: text })).toContainText('Demo Parent');
});

test('HTML in a message is shown as text and never runs', async ({ page }) => {
  const attack = `${unique('hello')} <img src=x onerror="window.hacked = true">`;

  await enter(page, 'Parent');
  let messages = await open(page, 'Messages');
  await messages.getByRole('button', { name: 'Message teacher' }).click();
  await page.locator('#modal textarea').fill(attack);
  await page.getByRole('button', { name: 'Send', exact: true }).click();
  await expect(toast(page)).toHaveText('Message sent');

  await enter(page, 'Teacher');
  messages = await open(page, 'Messages');
  await expect(messages.locator('.item', { hasText: attack })).toBeVisible();
  await expect(messages.locator('img')).toHaveCount(0);
  expect(await page.evaluate(() => 'hacked' in window)).toBe(false);
});
