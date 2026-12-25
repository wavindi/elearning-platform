import { expect, type Locator, type Page } from '@playwright/test';

export type Portal = 'Student' | 'Parent' | 'Teacher';

/** Opens a portal, signing out whoever was there before. */
export async function enter(page: Page, portal: Portal) {
  await page.goto('en/');
  await page.evaluate(() => localStorage.clear());
  await page.reload();
  await page.getByRole('button', { name: portal }).click();
  await expect(page.locator('#whoRole')).toContainText(portal.toUpperCase());
}

/** Opens a page from the sidebar and returns its content area. */
export async function open(page: Page, name: string): Promise<Locator> {
  await page.locator('#sideNav').getByRole('button', { name }).click();
  await expect(page.locator('#title')).toHaveText(name);
  return page.locator('.view.active');
}

export const toast = (page: Page) => page.locator('#toast.show');
export const unique = (label: string) => `${label} ${Date.now()}`;
