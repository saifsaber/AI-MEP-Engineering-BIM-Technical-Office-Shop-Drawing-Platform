import { expect, test } from '@playwright/test'

test.skip(process.env.MEP_REAL_API_E2E !== '1', 'real API journey runs only in T-010 integration CI')

const projectId = process.env.MEP_E2E_PROJECT_ID || 'project-demo-e2e'

test('real v2 API project -> durable jobs -> draft outputs -> download -> upload/cancel -> RTL', async ({ page }) => {
  await page.goto('/')
  await page.getByLabel('Project ID').fill(projectId)
  await page.getByRole('button', { name: /Open project/i }).click()

  await expect(page.getByText('V2 Browser Demo Office')).toBeVisible()
  await expect(page.getByText('DETAILED_DESIGN')).toBeVisible()

  // Baseline/review API capabilities are intentionally not implemented in T-003 yet.
  // The UI must expose that absence and fail the gate closed, not invent a PASS.
  await expect(page.getByText('Blocked')).toBeVisible()
  await expect(page.getByText(/Review unavailable/)).toBeVisible()

  // The real T-009 package is visible through T-003 ArtifactIndex/FastAPI.
  for (const fileName of ['draft-plan.dxf', 'draft-summary.pdf', 'draft-schedule.xlsx']) {
    await expect(page.getByText(fileName)).toBeVisible()
  }

  // A deliberately failed durable job is retried through the real API using the same ID.
  const retryRow = page.locator('.list-row').filter({ hasText: 'retry-demo' })
  await expect(retryRow).toContainText('FAILED')
  await expect(retryRow).toContainText('DEMO_TRANSIENT_IO')
  await retryRow.getByRole('button', { name: 'Retry' }).click()
  await expect(retryRow).toContainText('QUEUED')

  // Upload uses SHA-256 idempotency and actor/tenant headers in the real client.
  await page.locator('input[type="file"]').setInputFiles({
    name: 'browser-upload.dxf',
    mimeType: 'application/dxf',
    buffer: Buffer.from('0\nEOF\n'),
  })
  await expect(page.getByText(/^Queued job_/)).toBeVisible()

  const uploadRow = page.locator('.list-row').filter({ hasText: 'input-audit' })
  await expect(uploadRow).toContainText('QUEUED')
  await uploadRow.getByRole('button', { name: 'Cancel' }).click()
  await expect(uploadRow).toContainText('CANCELLED')

  // Download travels through the real API and the UI blob/download path.
  const planRow = page.locator('.list-row').filter({ hasText: 'draft-plan.dxf' })
  const downloadPromise = page.waitForEvent('download')
  await planRow.getByRole('button', { name: 'Download' }).click()
  const download = await downloadPromise
  expect(download.suggestedFilename()).toBe('draft-plan.dxf')

  // Arabic mode remains functional on the real journey.
  await page.getByRole('button', { name: 'Interface direction' }).click()
  await expect(page.locator('html')).toHaveAttribute('dir', 'rtl')
  await expect(page.locator('html')).toHaveAttribute('lang', 'ar')
})
