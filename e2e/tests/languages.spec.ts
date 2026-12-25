import { expect, test } from '@playwright/test';

test('visitors can choose English or Arabic', async ({ page }) => {
  await page.goto('./');
  await page.getByRole('link', { name: 'English' }).click();
  await expect(page).toHaveURL(/\/elearning\/en\/$/);
  await expect(page.locator('html')).toHaveAttribute('lang', 'en');

  await page.getByRole('link', { name: 'العربية' }).click();
  await expect(page).toHaveURL(/\/elearning\/ar\/$/);
  await expect(page.locator('html')).toHaveAttribute('lang', 'ar');
});

test('English reads left to right and Arabic right to left', async ({ page }) => {
  const direction = () => page.locator('body').evaluate((el) => getComputedStyle(el).direction);
  await page.goto('en/');
  expect(await direction()).toBe('ltr');
  await page.goto('ar/');
  expect(await direction()).toBe('rtl');
});

test('the Arabic student portal is translated, including its menu', async ({ page }) => {
  await page.goto('ar/');
  await page.getByRole('button', { name: 'التلميذ' }).click();
  await expect(page.locator('#title')).toHaveText('الرئيسية');

  const menu = page.locator('#sideNav');
  await expect(menu.getByRole('button', { name: 'اختباراتي' })).toBeVisible();
  await expect(menu).not.toHaveText(/[A-Za-z]/);
});
