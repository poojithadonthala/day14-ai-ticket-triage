import { expect, test, type APIRequestContext, type Page } from '@playwright/test';

const API_BASE = 'http://127.0.0.1:8001';
const PASSWORD = 'StrongPass123!';

export function uniqueId(prefix: string) {
  return `${prefix}-${Date.now()}-${Math.random().toString(16).slice(2, 8)}`;
}

export async function createTestUser(
  request: APIRequestContext,
  prefix = 'e2e-user',
) {
  const id = uniqueId(prefix);
  const email = `${id}@example.test`;
  const name = `E2E ${id}`;

  const registerResponse = await request.post(`${API_BASE}/register`, {
    data: { name, email, password: PASSWORD },
  });
  expect(registerResponse.ok(), `register failed: ${registerResponse.status()}`).toBeTruthy();

  return { id, name, email, password: PASSWORD };
}

export async function loginViaUi(page: Page, email: string, password = PASSWORD) {
  await page.goto('/');
  await expect(page.getByRole('heading', { name: 'Welcome Back' })).toBeVisible();
  await page.getByLabel('Email').fill(email);
  await page.getByLabel('Password').fill(password);
  await page.getByRole('button', { name: 'Sign In' }).click();
  await expect(page.getByRole('heading', { name: 'Ticket management' })).toBeVisible();
}

export async function deleteTicketViaApi(
  request: APIRequestContext,
  ticketId: number,
  email: string,
  password = PASSWORD,
) {
  const loginResponse = await request.post(`${API_BASE}/token`, {
    form: { username: email, password },
  });
  if (!loginResponse.ok()) return;
  const { access_token } = (await loginResponse.json()) as { access_token: string };

  await request.delete(`${API_BASE}/tickets/${ticketId}`, {
    headers: { Authorization: `Bearer ${access_token}` },
  });
}
