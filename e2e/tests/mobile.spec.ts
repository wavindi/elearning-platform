import { expect, test } from '@playwright/test';

for (const [lang, student, logOut] of [
  ['en', 'Student', 'Log out'],
  ['ar', 'التلميذ', 'تسجيل الخروج'],
]) {
  test(`the ${lang} student portal fits a phone`, async ({ page }) => {
    await page.goto(`${lang}/`);
    await page.getByRole('button', { name: student }).tap();

    const nav = page.locator('#mobileNav');
    await expect(nav).toBeVisible();
    await expect(page.locator('#sideNav')).toBeHidden();

    for (const id of ['dashboard', 'calendar', 'courses', 'tests']) {
      await nav.locator(`[data-page=${id}]`).tap();
      await expect(page.locator(`#v-${id} .card, #v-${id} .item`).first()).toBeVisible();
      const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
      expect(overflow, `${id} is wider than the screen`).toBeLessThanOrEqual(0);
    }

    await page.getByRole('button', { name: logOut }).tap();
    await expect(page.locator('#portal')).toBeVisible();
  });
}
