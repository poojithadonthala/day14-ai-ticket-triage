import { expect, test } from '@playwright/test';
import { createTestUser, deleteTicketViaApi, loginViaUi, uniqueId } from './helpers';

test.describe('AI triage flow', () => {
  test('shows AI suggestion, allows override, and submits the ticket with the overridden values', async ({ page, request }) => {
    const user = await createTestUser(request, 'triage');
    const title = `Cannot access VPN ${uniqueId('triage')}`;
    const description = 'VPN fails after password reset. User cannot connect to internal systems.';

    // Deterministic AI response: mock the backend triage endpoint (no external LLM).
    const mockedSuggestion = {
      category: 'Network',
      priority: 'High',
      suggested_reply: 'Please confirm VPN client version and try reconnecting after restarting the client.',
      manual_triage: false,
      latency_ms: 42,
      prompt_tokens: 10,
      completion_tokens: 20,
      pii_masked: false,
    };

    let triageRequestBody: unknown = null;
    await page.route('**/ai/triage', async (route) => {
      triageRequestBody = route.request().postDataJSON();
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify(mockedSuggestion),
      });
    });

    // Also absorb the optional external logging call from the frontend (node ai-service may not be running).
    await page.route('http://localhost:3001/api/suggestions/log', async (route) => {
      await route.fulfill({ status: 200, contentType: 'application/json', body: '{}' });
    });

    await loginViaUi(page, user.email, user.password);

    await page.getByLabel('Title').fill(title);
    await page.getByLabel('Description').fill(description);

    await page.getByRole('button', { name: /Suggest category & priority with AI/ }).click();

    // Verify the AI suggestion is shown and applied to the form.
    await expect(page.getByText('AI suggestion applied. Review or edit the fields before submitting.')).toBeVisible();
    await expect(page.getByText('AI suggested Network / High. Review or override the selections below.')).toBeVisible();
    await expect(page.getByLabel('Category')).toHaveValue('Network');
    await expect(page.getByLabel('Priority')).toHaveValue('High');
    await expect(page.getByLabel('Suggested reply (editable draft)')).toHaveValue(mockedSuggestion.suggested_reply);
    await expect(page.getByText(/Response time: 42 ms/)).toBeVisible();
    await expect(page.getByText(/Tokens: 30/)).toBeVisible();

    // Confirm the frontend sent the expected ticket text to triage.
    expect(triageRequestBody).toMatchObject({ title, description });

    // Override the AI suggestion before submitting.
    await page.getByLabel('Category').selectOption('Software');
    await page.getByLabel('Priority').selectOption('Medium');

    await page.getByRole('button', { name: 'Create ticket' }).click();
    await expect(page.getByText('Ticket created successfully.')).toBeVisible();

    // Verify the ticket was created using the overridden (user-chosen) values, not the AI's.
    const ticketCard = page.getByRole('article').filter({ has: page.getByRole('heading', { name: title }) });
    await expect(ticketCard).toBeVisible();
    await expect(ticketCard).toContainText('Medium');
    await expect(ticketCard).toContainText('Open');
    // The AI suggested "High" (priority) and "Network" (category) were overridden.
    await expect(ticketCard).not.toContainText('High');

    // Cleanup: delete the created ticket via API.
    const login = await request.post('http://127.0.0.1:8001/token', {
      form: { username: user.email, password: user.password },
    });
    const { access_token } = (await login.json()) as { access_token: string };
    const listResponse = await request.get('http://127.0.0.1:8001/tickets', {
      headers: { Authorization: `Bearer ${access_token}` },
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
