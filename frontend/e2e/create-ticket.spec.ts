import { expect, test } from '@playwright/test';
import { createTestUser, deleteTicketViaApi, loginViaUi, uniqueId } from './helpers';

test.describe('Ticket creation flow', () => {
  test('creates a ticket through the UI and shows it in the ticket list', async ({ page, request }) => {
    const user = await createTestUser(request, 'create-ticket');
    const title = `Printer offline ${uniqueId('ticket')}`;
    const description = 'The office printer on floor 2 shows an offline error and cannot print.';

    await loginViaUi(page, user.email, user.password);

    // Ensure the form is ready and submit a new ticket.
    await page.getByLabel('Title').fill(title);
    await page.getByLabel('Description').fill(description);
    await page.getByLabel('Category').selectOption('Hardware');
    await page.getByLabel('Priority').selectOption('High');
    await page.getByRole('button', { name: 'Create ticket' }).click();

    await expect(page.getByText('Ticket created successfully.')).toBeVisible();

    // The created ticket appears in the list (via refreshed list from API).
    const ticketCard = page.getByRole('article').filter({ has: page.getByRole('heading', { name: title }) });
    await expect(ticketCard).toBeVisible();
    await expect(ticketCard).toContainText(description);
    await expect(ticketCard).toContainText('Open');
    await expect(ticketCard).toContainText('High');

    // Cleanup: remove the created ticket via API (best-effort) so test data doesn't accumulate.
    const listResponse = await request.get('http://127.0.0.1:8001/tickets', {
      headers: {
        Authorization: `Bearer ${await (async () => {
          const login = await request.post('http://127.0.0.1:8001/token', {
            form: { username: user.email, password: user.password },
          });
          const body = (await login.json()) as { access_token: string };
          return body.access_token;
        })()}`,
      },
    });
    if (listResponse.ok()) {
      const tickets = (await listResponse.json()) as Array<{ id: number; title: string }>;
      const created = tickets.find((t) => t.title === title);
      if (created) {
        await deleteTicketViaApi(request, created.id, user.email, user.password);
      }
    }
  });
});
