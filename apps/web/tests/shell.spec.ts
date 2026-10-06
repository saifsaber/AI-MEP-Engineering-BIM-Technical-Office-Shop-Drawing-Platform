import { expect, test, type Page } from '@playwright/test'

const HASH = 'sha256:' + 'a'.repeat(64)

const projectView = {
  project: {
    project_id: 'demo',
    tenant_id: 'tenant-demo',
    name: 'Demo Office',
    stage: 'DETAILED_DESIGN',
    jurisdiction_profile_id: null,
    baseline_set_id: 'baseline-1',
    created_at: '2026-10-06T08:00:00Z',
  },
  head_revision: {
    revision_id: 'rev-1',
    project_id: 'demo',
    number: 1,
    parent_revision_id: null,
    status: 'DRAFT',
    snapshot_hash: null,
    approval_refs: [],
    created_at: '2026-10-06T08:00:00Z',
  },
}

const approvedBaseline = {
  baseline_set_id: 'baseline-1',
  project_id: 'demo',
  code_snapshot_id: 'code-1',
  authority_profile_id: 'authority-1',
  template_set_id: 'template-1',
  bim_standard_id: 'bim-1',
  workflow_version: 'workflow-1',
  hashes: {
    code_snapshot: HASH,
    authority_profile: HASH,
    template_set: HASH,
    bim_standard: HASH,
    workflow_version: HASH,
  },
  status: 'APPROVED',
  approved_by: 'reviewer-1',
  approved_at: '2026-10-06T08:00:00Z',
  supersedes: null,
  non_regulatory_demo: false,
}

function jobView(
  jobId: string,
  status: 'QUEUED' | 'RUNNING' | 'SUCCEEDED' | 'FAILED' | 'CANCELLED' | 'OUTCOME_UNKNOWN',
  options: { attempt?: number; retryable?: boolean; lastError?: string | null } = {},
) {
  const running = status === 'RUNNING'
  return {
    job: {
      job_id: jobId,
      project_id: 'demo',
      tenant_id: 'tenant-demo',
      kind: 'input-audit',
      status,
      idempotency_key: `idem-${jobId}`,
      input_hash: HASH,
      engine_version: 'input-audit/0.1.0-spec',
      attempt: options.attempt ?? 1,
      actor_id: 'actor-demo',
      lease_owner: running ? 'worker-a' : null,
      lease_expires_at: running ? '2026-10-06T09:00:00Z' : null,
      artifact_ids: [],
    },
    max_attempts: 3,
    retryable: options.retryable ?? status === 'FAILED',
    last_error: options.lastError ?? null,
  }
}

async function routeProjectAndEmptyCapabilities(page: Page) {
  await page.route('**/projects/demo', async (route) => {
    await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(projectView) })
  })
  await page.route('**/projects/demo/jobs', async (route) => {
    await route.fulfill({ status: 200, contentType: 'application/json', body: '[]' })
  })
  await page.route('**/projects/demo/artifacts', async (route) => {
    await route.fulfill({ status: 200, contentType: 'application/json', body: '[]' })
  })
}

test('empty shell is usable before an API project is selected', async ({ page }) => {
  await page.goto('/')
  await expect(page.getByRole('heading', { name: /MEP Engineering Platform/i })).toBeVisible()
  await expect(page.getByLabel('Project ID')).toBeVisible()
  await expect(page.getByRole('button', { name: /Open project/i })).toBeDisabled()
  await expect(page.getByText('No project selected')).toBeVisible()
})

test('language control switches document direction to RTL while identifiers stay readable', async ({ page }) => {
  await page.goto('/')
  await page.getByRole('button', { name: 'Interface direction' }).click()
  await expect(page.locator('html')).toHaveAttribute('dir', 'rtl')
  await expect(page.locator('html')).toHaveAttribute('lang', 'ar')
  await expect(page.getByText('Project ID', { exact: true })).toBeVisible()
})

test('loading state is explicit while the real project API call is pending', async ({ page }) => {
  await page.route('**/projects/demo', async (route) => {
    await new Promise((resolve) => setTimeout(resolve, 350))
    await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(projectView) })
  })
  await page.route('**/projects/demo/baseline', async (route) => {
    await route.fulfill({ status: 404, contentType: 'application/json', body: JSON.stringify({ code: 'BASELINE_NOT_READY', message: 'not configured' }) })
  })
  await page.route('**/projects/demo/review', async (route) => {
    await route.fulfill({ status: 404, contentType: 'application/json', body: JSON.stringify({ code: 'REVIEW_NOT_READY', message: 'not configured' }) })
  })
  await page.route('**/projects/demo/jobs', async (route) => route.fulfill({ status: 200, contentType: 'application/json', body: '[]' }))
  await page.route('**/projects/demo/artifacts', async (route) => route.fulfill({ status: 200, contentType: 'application/json', body: '[]' }))

  await page.goto('/')
  await page.getByLabel('Project ID').fill('demo')
  await page.getByRole('button', { name: /Open project/i }).click()
  await expect(page.getByText('Loading project state…')).toBeVisible()
  await expect(page.getByText('Demo Office')).toBeVisible()
})

test('API failure renders an explicit failed/recovery state rather than fake project data', async ({ page }) => {
  await page.route('**/projects/demo', async (route) => {
    await route.fulfill({
      status: 503,
      contentType: 'application/json',
      body: JSON.stringify({ code: 'API_OFFLINE', message: 'offline' }),
    })
  })

  await page.goto('/')
  await page.getByLabel('Project ID').fill('demo')
  await page.getByRole('button', { name: /Open project/i }).click()

  await expect(page.getByRole('alert')).toContainText('API_OFFLINE')
  await expect(page.getByText('Demo Office')).toHaveCount(0)
})

test('unimplemented baseline/review capabilities keep project visible but gate blocked', async ({ page }) => {
  await routeProjectAndEmptyCapabilities(page)
  await page.route('**/projects/demo/baseline', async (route) => {
    await route.fulfill({
      status: 404,
      contentType: 'application/json',
      body: JSON.stringify({ code: 'BASELINE_NOT_READY', message: 'not configured' }),
    })
  })
  await page.route('**/projects/demo/review', async (route) => {
    await route.fulfill({
      status: 404,
      contentType: 'application/json',
      body: JSON.stringify({ code: 'REVIEW_NOT_READY', message: 'not configured' }),
    })
  })

  await page.goto('/')
  await page.getByLabel('Project ID').fill('demo')
  await page.getByRole('button', { name: /Open project/i }).click()

  await expect(page.getByText('Demo Office')).toBeVisible()
  await expect(page.getByText('DETAILED_DESIGN')).toBeVisible()
  await expect(page.getByText('Review unavailable · REVIEW_NOT_READY')).toBeVisible()
  await expect(page.getByText('Blocked', { exact: true })).toBeVisible()
})

test('a stale canonical Check blocks the review gate even when outcome was PASS', async ({ page }) => {
  await routeProjectAndEmptyCapabilities(page)
  await page.route('**/projects/demo/baseline', async (route) => {
    await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(approvedBaseline) })
  })
  await page.route('**/projects/demo/review', async (route) => {
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify([
        {
          check_id: 'check-stale-1',
          object_ids: ['obj-1'],
          outcome: 'PASS',
          verification: 'VERIFIED',
          freshness: 'STALE',
          conflict: 'NONE',
          required_for_issue: true,
          gate: 'ENGINEERING_COMPLIANCE',
          reason_code: null,
          baseline_set_id: 'baseline-1',
          input_revision: 'rev-1',
          evidence_refs: ['calc:run-1'],
        },
      ]),
    })
  })

  await page.goto('/')
  await page.getByLabel('Project ID').fill('demo')
  await page.getByRole('button', { name: /Open project/i }).click()

  await expect(page.getByText('PASS · VERIFIED · STALE · NONE')).toBeVisible()
  await expect(page.getByText('1 blocking checks')).toBeVisible()
  await expect(page.getByText('Blocked', { exact: true })).toBeVisible()
})

test('failed and running canonical jobs retry/cancel the same durable identities with actor header', async ({ page }) => {
  await routeProjectAndEmptyCapabilities(page)
  await page.route('**/projects/demo/baseline', async (route) => {
    await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(approvedBaseline) })
  })
  await page.route('**/projects/demo/review', async (route) => {
    await route.fulfill({ status: 200, contentType: 'application/json', body: '[]' })
  })
  await page.unroute('**/projects/demo/jobs')
  await page.route('**/projects/demo/jobs', async (route) => {
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify([
        jobView('job-failed', 'FAILED', { retryable: true, lastError: 'TRANSIENT_IO' }),
        jobView('job-running', 'RUNNING'),
        jobView('job-unknown', 'OUTCOME_UNKNOWN', { lastError: 'RECONCILIATION_REQUIRED' }),
      ]),
    })
  })

  await page.route('**/projects/demo/jobs/job-failed/retry', async (route) => {
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify(jobView('job-failed', 'QUEUED', { attempt: 2 })),
    })
  })
  await page.route('**/projects/demo/jobs/job-running/cancel', async (route) => {
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify(jobView('job-running', 'CANCELLED')),
    })
  })

  await page.goto('/')
  await page.getByLabel('Project ID').fill('demo')
  await page.getByRole('button', { name: /Open project/i }).click()

  await expect(page.getByText('OUTCOME_UNKNOWN')).toBeVisible()
  await expect(page.getByText('RECONCILIATION_REQUIRED')).toBeVisible()

  const retryRequest = page.waitForRequest((request) =>
    request.url().endsWith('/projects/demo/jobs/job-failed/retry') && request.method() === 'POST',
  )
  await page.getByRole('button', { name: 'Retry' }).click()
  const retry = await retryRequest
  expect(retry.headers()['x-actor-id']).toBe('actor-demo')
  expect(retry.headers()['x-tenant-id']).toBe('tenant-demo')

  const cancelRequest = page.waitForRequest((request) =>
    request.url().endsWith('/projects/demo/jobs/job-running/cancel') && request.method() === 'POST',
  )
  await page.getByRole('button', { name: 'Cancel' }).click()
  const cancel = await cancelRequest
  expect(cancel.headers()['x-actor-id']).toBe('actor-demo')
  expect(cancel.headers()['x-tenant-id']).toBe('tenant-demo')
})
