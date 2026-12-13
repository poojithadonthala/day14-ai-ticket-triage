import { expect, test } from '@playwright/test';
import { createTestUser, loginViaUi } from './helpers';

test.describe('Login flow', () => {
  test('logs in a valid user and shows the ticket dashboard', async ({ page, request }) => {
    const user = await createTestUser(request, 'login');

    await page.goto('/');
    await expect(page.getByRole('heading', { name: 'Welcome Back' })).toBeVisible();
    await expect(page.getByLabel('Email')).toBeVisible();
    await expect(page.getByLabel('Password')).toBeVisible();

    await page.getByLabel('Email').fill(user.email);
    await page.getByLabel('Password').fill(user.password);
    await page.getByRole('button', { name: 'Sign In' }).click();

    // Successful authentication lands on the dashboard (protected view).
    await expect(page.getByRole('heading', { name: 'Ticket management' })).toBeVisible();
    await expect(page.getByRole('heading', { name: 'Tickets' })).toBeVisible();
    await expect(page.getByRole('button', { name: 'Sign Out' })).toBeVisible();
    await expect(page.getByRole('button', { name: 'Create ticket' })).toBeVisible();

    // Sanity: the login form is no longer shown.
    await expect(page.getByRole('heading', { name: 'Welcome Back' })).toHaveCount(0);

    // Cleanup of UI session state (token) for isolation.
    await page.getByRole('button', { name: 'Sign Out' }).click();
    await expect(page.getByRole('heading', { name: 'Welcome Back' })).toBeVisible();
  });
});
