import { expect, test } from '@playwright/test'

test.use({ extraHTTPHeaders: { 'X-Tenant-Id': 'tenant-demo' } })

test('empty shell is usable before an API project is selected', async ({ page }) => {
  await page.goto('/')
  await expect(page.getByRole('heading', { name: /MEP Engineering Platform/i })).toBeVisible()
  await expect(page.getByLabel('Project ID')).toBeVisible()
  await expect(page.getByRole('button', { name: /Open project/i })).toBeDisabled()
})

test('language control switches document direction to RTL', async ({ page }) => {
  await page.goto('/')
  await page.getByRole('button', { name: 'Interface direction' }).click()
  await expect(page.locator('html')).toHaveAttribute('dir', 'rtl')
  await expect(page.locator('html')).toHaveAttribute('lang', 'ar')
})

test('API failure renders an explicit recovery state rather than fake project data', async ({ page }) => {
  await page.route('**/projects/demo', async (route) => {
    await route.fulfill({ status: 503, contentType: 'application/json', body: JSON.stringify({ code: 'API_OFFLINE', message: 'offline' }) })
  })
  await page.route('**/projects/demo/**', async (route) => {
    await route.fulfill({ status: 503, contentType: 'application/json', body: JSON.stringify({ code: 'API_OFFLINE', message: 'offline' }) })
  })
  await page.goto('/')
  await page.getByLabel('Project ID').fill('demo')
  await page.getByRole('button', { name: /Open project/i }).click()
  await expect(page.getByRole('alert')).toContainText('API_OFFLINE')
  await expect(page.getByText('Demo Project')).toHaveCount(0)
})

test('optional capability failure keeps project visible and review gate blocked', async ({ page }) => {
  await page.route('**/projects/demo', async (route) => {
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({ project_id: 'demo', name: 'Demo Office', stage: 'DESIGN', revision_id: 'rev-1' }),
    })
  })
  await page.route('**/projects/demo/jobs', async (route) => {
    await route.fulfill({ status: 200, contentType: 'application/json', body: '[]' })
  })
  await page.route('**/projects/demo/baseline', async (route) => {
    await route.fulfill({
      status: 404,
      contentType: 'application/json',
      body: JSON.stringify({ detail: { code: 'BASELINE_NOT_READY', message: 'not configured' } }),
    })
  })
  await page.route('**/projects/demo/review', async (route) => {
    await route.fulfill({
      status: 404,
      contentType: 'application/json',
      body: JSON.stringify({ detail: { code: 'REVIEW_NOT_READY', message: 'not configured' } }),
    })
  })

  await page.goto('/')
  await page.getByLabel('Project ID').fill('demo')
  await page.getByRole('button', { name: /Open project/i }).click()

  await expect(page.getByText('Demo Office')).toBeVisible()
  await expect(page.getByText('Review unavailable · REVIEW_NOT_READY')).toBeVisible()
  await expect(page.getByText('Blocked')).toBeVisible()
})

test('failed and running jobs call retry/cancel on the same durable job identities', async ({ page }) => {
  await page.route('**/projects/demo', async (route) => {
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({ project_id: 'demo', name: 'Demo Office', stage: 'DESIGN', revision_id: 'rev-1' }),
    })
  })
  await page.route('**/projects/demo/baseline', async (route) => {
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({ baseline_set_id: 'demo-base', status: 'DRAFT', non_regulatory_demo: true }),
    })
  })
  await page.route('**/projects/demo/review', async (route) => {
    await route.fulfill({ status: 200, contentType: 'application/json', body: '[]' })
  })
  await page.route('**/projects/demo/artifacts', async (route) => {
    await route.fulfill({ status: 200, contentType: 'application/json', body: '[]' })
  })
  await page.route('**/projects/demo/jobs', async (route) => {
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify([
        {
          job_id: 'job-failed',
          kind: 'input-audit',
          status: 'FAILED',
          progress_percent: null,
          attempt_count: 1,
          max_attempts: 3,
          last_error: 'TRANSIENT_IO',
        },
        {
          job_id: 'job-running',
          kind: 'draft-package',
          status: 'RUNNING',
          progress_percent: 40,
          attempt_count: 1,
          max_attempts: 3,
          last_error: null,
        },
      ]),
    })
  })

  await page.goto('/')
  await page.getByLabel('Project ID').fill('demo')
  await page.getByRole('button', { name: /Open project/i }).click()

  const retryRequest = page.waitForRequest((request) =>
    request.url().endsWith('/projects/demo/jobs/job-failed/retry') && request.method() === 'POST',
  )
  await page.route('**/projects/demo/jobs/job-failed/retry', async (route) => {
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        job_id: 'job-failed',
        kind: 'input-audit',
        status: 'QUEUED',
        progress_percent: 0,
        attempt_count: 1,
        max_attempts: 3,
        last_error: 'TRANSIENT_IO',
      }),
    })
  })
  await page.getByRole('button', { name: 'Retry' }).click()
  expect((await retryRequest).url()).toContain('job-failed/retry')

  const cancelRequest = page.waitForRequest((request) =>
    request.url().endsWith('/projects/demo/jobs/job-running/cancel') && request.method() === 'POST',
  )
  await page.route('**/projects/demo/jobs/job-running/cancel', async (route) => {
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        job_id: 'job-running',
        kind: 'draft-package',
        status: 'CANCELLED',
        progress_percent: null,
        attempt_count: 1,
        max_attempts: 3,
        last_error: null,
      }),
    })
  })
  await page.getByRole('button', { name: 'Cancel' }).click()
  expect((await cancelRequest).url()).toContain('job-running/cancel')
})
