import { expect, test } from '@playwright/test';
import { enter, open } from './helpers';

test('the teacher sees the whole academy', async ({ page }) => {
  await enter(page, 'Teacher');
  const students = page.locator('.stat', { hasText: 'Students' }).locator('b');
  await expect(students).toHaveText('35');

  const list = await open(page, 'Students');
  await expect(list.locator('.profile-card')).toHaveCount(35);
});

test('a parent sees their own child and no teacher pages', async ({ page }) => {
  await enter(page, 'Parent');
  await expect(page.locator('.view.active')).toContainText('Lina · Year 5');

  const menu = page.locator('#sideNav');
  await expect(menu.getByRole('button', { name: 'Child Progress' })).toBeVisible();
  await expect(menu.getByRole('button', { name: 'Students' })).toHaveCount(0);

  const progress = await open(page, 'Child Progress');
  await expect(progress.locator('.card')).toHaveCount(1);
  await expect(progress.locator('.card')).toContainText('Lina');
});

test('a student sees locked and unlocked lessons', async ({ page }) => {
  await enter(page, 'Student');
  const courses = await open(page, 'My Courses');
  await expect(courses.locator('.lesson-row', { hasText: '▶️' }).first()).toBeVisible();

  const locked = courses.locator('.lesson-row', { hasText: '🔒' }).first();
  await expect(locked).toBeVisible();
  await expect(locked.getByRole('link')).toHaveCount(0);
});

test('a reload keeps you signed in and logging out ends the session', async ({ page }) => {
  await enter(page, 'Student');
  await page.reload();
  await expect(page.locator('#whoRole')).toContainText('STUDENT');

  await page.getByRole('button', { name: 'Log out' }).click();
  await expect(page.getByRole('heading', { name: /Choose your portal/ })).toBeVisible();
  expect(await page.evaluate(() => localStorage.getItem('stepToken'))).toBeNull();
});

test('logging out works in Arabic', async ({ page }) => {
  await page.goto('ar/');
  await page.getByRole('button', { name: 'التلميذ' }).click();
  await page.getByRole('button', { name: 'تسجيل الخروج' }).click();
  await expect(page.locator('#portal')).toBeVisible();
});
