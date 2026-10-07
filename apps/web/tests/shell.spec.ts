import { expect, test, type Page } from '@playwright/test'

const projectView = {
  project: {
    project_id: 'demo',
    tenant_id: 'tenant-demo',
    name: 'Demo Office',
    stage: 'DETAILED_DESIGN',
    jurisdiction_profile_id: null,
    baseline_set_id: null,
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

const demoBaseline = {
  baseline_set_id: 'baseline-demo',
  project_id: 'demo',
  code_snapshot_id: 'DEMO_NON_REGULATORY@1',
  authority_profile_id: 'DEMO-LAB-01',
  template_set_id: 'template-demo-1',
  bim_standard_id: 'bim-demo-1',
  workflow_version: 'workflow-demo-1',
  hashes: {},
  status: 'DRAFT',
  approved_by: null,
  approved_at: null,
  supersedes: null,
  non_regulatory_demo: true,
}

function jobView(
  id: string,
  status: 'QUEUED' | 'RUNNING' | 'SUCCEEDED' | 'FAILED' | 'CANCELLED' | 'OUTCOME_UNKNOWN',
  options: { attempt?: number; retryable?: boolean; lastError?: string | null } = {},
) {
  return {
    job: {
      job_id: id,
      project_id: 'demo',
      tenant_id: 'tenant-demo',
      kind: 'input-audit',
      status,
      idempotency_key: `idem-${id}`,
      input_hash: 'sha256:' + 'a'.repeat(64),
      engine_version: 'input-audit/0.1.0-spec',
      attempt: options.attempt ?? 1,
      actor_id: 'actor-demo',
      lease_owner: status === 'RUNNING' ? 'worker-a' : null,
      lease_expires_at: status === 'RUNNING' ? '2026-10-06T09:00:00Z' : null,
      artifact_ids: [],
    },
    max_attempts: 3,
    retryable: options.retryable ?? false,
    last_error: options.lastError ?? null,
  }
}

function check(
  id: string,
  overrides: Record<string, unknown> = {},
) {
  return {
    check_id: id,
    object_ids: ['obj-demo'],
    outcome: 'PASS',
    verification: 'VERIFIED',
    freshness: 'CURRENT',
    conflict: 'NONE',
    required_for_issue: true,
    gate: 'ENGINEERING_COMPLIANCE',
    reason_code: null,
    input_revision: 'rev-1',
    baseline_set_id: 'baseline-demo',
    evidence_refs: ['demo:evidence'],
    ...overrides,
  }
}

async function routeProjectCapabilities(page: Page) {
  await page.route('**/projects/demo/baseline', async (route) => {
    await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(demoBaseline) })
  })
  await page.route('**/projects/demo/jobs', async (route) => {
    await route.fulfill({ status: 200, contentType: 'application/json', body: '[]' })
  })
  await page.route('**/projects/demo/review', async (route) => {
    await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify([check('check-1')]) })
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

test('language control switches document direction to RTL', async ({ page }) => {
  await page.goto('/')
  await page.getByRole('button', { name: 'Interface direction' }).click()
  await expect(page.locator('html')).toHaveAttribute('dir', 'rtl')
  await expect(page.locator('html')).toHaveAttribute('lang', 'ar')
})

test('loading state is explicit while the real project request is pending', async ({ page }) => {
  await page.route('**/projects/demo', async (route) => {
    await new Promise((resolve) => setTimeout(resolve, 300))
    await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(projectView) })
  })
  await routeProjectCapabilities(page)

  await page.goto('/')
  await page.getByLabel('Project ID').fill('demo')
  await page.getByRole('button', { name: /Open project/i }).click()
  await expect(page.getByText('Loading project state…')).toBeVisible()
  await expect(page.getByText('Demo Office')).toBeVisible()
})

test('API failure renders an explicit recovery state rather than fake project data', async ({ page }) => {
  await page.route('**/projects/demo', async (route) => {
    await route.fulfill({
      status: 503,
      contentType: 'application/json',
      body: JSON.stringify({ code: 'API_OFFLINE', message: 'offline', details: null }),
    })
  })

  await page.goto('/')
  await page.getByLabel('Project ID').fill('demo')
  await page.getByRole('button', { name: /Open project/i }).click()
  await expect(page.getByRole('alert')).toContainText('API_OFFLINE')
  await expect(page.getByText('Demo Office')).toHaveCount(0)
})

test('missing baseline/review capabilities keep project visible and fail the gate closed', async ({ page }) => {
  await page.route('**/projects/demo', async (route) => {
    await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(projectView) })
  })
  await page.route('**/projects/demo/jobs', async (route) => {
    await route.fulfill({ status: 200, contentType: 'application/json', body: '[]' })
  })
  await page.route('**/projects/demo/artifacts', async (route) => {
    await route.fulfill({ status: 200, contentType: 'application/json', body: '[]' })
  })
  await page.route('**/projects/demo/baseline', async (route) => {
    await route.fulfill({
      status: 404,
      contentType: 'application/json',
      body: JSON.stringify({ code: 'BASELINE_NOT_READY', message: 'not configured', details: null }),
    })
  })
  await page.route('**/projects/demo/review', async (route) => {
    await route.fulfill({
      status: 404,
      contentType: 'application/json',
      body: JSON.stringify({ code: 'REVIEW_NOT_READY', message: 'not configured', details: null }),
    })
  })

  await page.goto('/')
  await page.getByLabel('Project ID').fill('demo')
  await page.getByRole('button', { name: /Open project/i }).click()

  await expect(page.getByText('Demo Office')).toBeVisible()
  await expect(page.getByText('Review unavailable · REVIEW_NOT_READY')).toBeVisible()
  await expect(page.getByText('Blocked')).toBeVisible()
})

test('stale canonical check blocks the review gate even when its outcome was PASS', async ({ page }) => {
  await page.route('**/projects/demo', async (route) => {
    await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(projectView) })
  })
  await page.route('**/projects/demo/baseline', async (route) => {
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        ...demoBaseline,
        status: 'APPROVED',
        non_regulatory_demo: false,
        approved_by: 'engineer-demo',
        approved_at: '2026-10-06T08:30:00Z',
        hashes: {
          code_snapshot: 'sha256:' + '1'.repeat(64),
          authority_profile: 'sha256:' + '2'.repeat(64),
          template_set: 'sha256:' + '3'.repeat(64),
          bim_standard: 'sha256:' + '4'.repeat(64),
          workflow_version: 'sha256:' + '5'.repeat(64),
        },
      }),
    })
  })
  await page.route('**/projects/demo/jobs', async (route) => {
    await route.fulfill({ status: 200, contentType: 'application/json', body: '[]' })
  })
  await page.route('**/projects/demo/artifacts', async (route) => {
    await route.fulfill({ status: 200, contentType: 'application/json', body: '[]' })
  })
  await page.route('**/projects/demo/review', async (route) => {
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify([check('check-stale', { freshness: 'STALE' })]),
    })
  })

  await page.goto('/')
  await page.getByLabel('Project ID').fill('demo')
  await page.getByRole('button', { name: /Open project/i }).click()

  await expect(page.getByText('PASS · VERIFIED · STALE · NONE')).toBeVisible()
  await expect(page.getByText('Blocked')).toBeVisible()
  await expect(page.getByText('1 blocking checks')).toBeVisible()
})

test('approved baseline and passing listed checks do not claim authoritative readiness', async ({ page }) => {
  await page.route('**/projects/demo', async (route) => {
    await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(projectView) })
  })
  await routeProjectCapabilities(page)
  await page.route('**/projects/demo/baseline', async (route) => {
    await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({
      ...demoBaseline,
      status: 'APPROVED',
      non_regulatory_demo: false,
      approved_by: 'engineer-demo',
      approved_at: '2026-10-06T08:30:00Z',
    }) })
  })

  await page.goto('/')
  await page.getByLabel('Project ID').fill('demo')
  await page.getByRole('button', { name: /Open project/i }).click()

  await expect(page.getByText('PASS · VERIFIED · CURRENT · NONE')).toBeVisible()
  await expect(page.getByText('Authoritative gate evaluation unavailable')).toBeVisible()
  await expect(page.getByText('Blocked')).toBeVisible()
  await expect(page.getByText('Ready', { exact: true })).toHaveCount(0)
})

test('a failed retry stays visible as an action error', async ({ page }) => {
  await page.route('**/projects/demo', async (route) => {
    await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(projectView) })
  })
  await routeProjectCapabilities(page)
  await page.route('**/projects/demo/jobs', async (route) => {
    await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify([
      jobView('job-failed', 'FAILED', { retryable: true }),
    ]) })
  })
  await page.route('**/projects/demo/jobs/job-failed/retry', async (route) => {
    await route.fulfill({ status: 409, contentType: 'application/json', body: JSON.stringify({
      code: 'RETRY_CONFLICT', message: 'already claimed', details: null,
    }) })
  })

  await page.goto('/')
  await page.getByLabel('Project ID').fill('demo')
  await page.getByRole('button', { name: /Open project/i }).click()
  await page.getByRole('button', { name: 'Retry' }).click()
  await expect(page.getByRole('alert')).toContainText('RETRY_CONFLICT: already claimed')
})

test('a delayed refresh from the previous project cannot replace the selected project', async ({ page }) => {
  let alphaJobsCalls = 0
  let releaseSlowAlpha: () => void = () => {}
  let signalSlowAlpha: () => void = () => {}
  const slowAlphaStarted = new Promise<void>((resolve) => { signalSlowAlpha = resolve })

  for (const [id, name] of [['alpha', 'Alpha Office'], ['beta', 'Beta Office']]) {
    await page.route(`**/projects/${id}`, async (route) => {
      await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({
        ...projectView,
        project: { ...projectView.project, project_id: id, name },
        head_revision: { ...projectView.head_revision, project_id: id },
      }) })
    })
    await page.route(`**/projects/${id}/baseline`, async (route) => {
      await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(demoBaseline) })
    })
    await page.route(`**/projects/${id}/review`, async (route) => {
      await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify([]) })
    })
    await page.route(`**/projects/${id}/artifacts`, async (route) => {
      await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify([]) })
    })
  }
  await page.route('**/projects/alpha/jobs', async (route) => {
    alphaJobsCalls += 1
    if (alphaJobsCalls === 2) {
      await new Promise<void>((resolve) => {
        releaseSlowAlpha = resolve
        signalSlowAlpha()
      })
    }
    await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify([
      jobView('alpha-job', 'RUNNING'),
    ]) })
  })
  await page.route('**/projects/beta/jobs', async (route) => {
    await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify([]) })
  })

  await page.goto('/')
  await page.getByLabel('Project ID').fill('alpha')
  await page.getByRole('button', { name: /Open project/i }).click()
  await expect(page.getByText('Alpha Office')).toBeVisible()
  await slowAlphaStarted
  await page.getByLabel('Project ID').fill('beta')
  await page.getByRole('button', { name: /Open project/i }).click()
  await expect(page.getByText('Beta Office')).toBeVisible()
  const slowResponse = page.waitForResponse((response) =>
    response.url().endsWith('/projects/alpha/jobs') && response.status() === 200)
  releaseSlowAlpha()
  await slowResponse
  await page.waitForTimeout(100)
  await expect(page.getByText('Beta Office')).toBeVisible()
  await expect(page.getByText('alpha-job')).toHaveCount(0)
})

test('a slow polling response still advances a running job', async ({ page }) => {
  await page.route('**/projects/demo', async (route) => {
    await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(projectView) })
  })
  await routeProjectCapabilities(page)
  let calls = 0
  await page.route('**/projects/demo/jobs', async (route) => {
    calls += 1
    if (calls > 1) await new Promise((resolve) => setTimeout(resolve, 3000))
    await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify([
      jobView('slow-job', calls === 1 ? 'RUNNING' : 'SUCCEEDED'),
    ]) })
  })

  await page.goto('/')
  await page.getByLabel('Project ID').fill('demo')
  await page.getByRole('button', { name: /Open project/i }).click()
  await expect(page.getByText('RUNNING', { exact: true })).toBeVisible()
  await expect(page.getByText('SUCCEEDED', { exact: true })).toBeVisible({ timeout: 9000 })
})

test('an earlier retry cannot strand a reload of the same project', async ({ page }) => {
  let projectCalls = 0
  let releaseReload: () => void = () => {}
  let signalReload: () => void = () => {}
  const reloadStarted = new Promise<void>((resolve) => { signalReload = resolve })
  let releaseRetry: () => void = () => {}
  let signalRetry: () => void = () => {}
  const retryStarted = new Promise<void>((resolve) => { signalRetry = resolve })
  await page.route('**/projects/demo', async (route) => {
    projectCalls += 1
    if (projectCalls === 2) {
      await new Promise<void>((resolve) => {
        releaseReload = resolve
        signalReload()
      })
    }
    await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(projectView) })
  })
  await routeProjectCapabilities(page)
  await page.route('**/projects/demo/jobs', async (route) => {
    await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify([
      jobView('retry-job', 'FAILED', { retryable: true }),
    ]) })
  })
  await page.route('**/projects/demo/jobs/retry-job/retry', async (route) => {
    await new Promise<void>((resolve) => { releaseRetry = resolve; signalRetry() })
    await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(jobView('retry-job', 'QUEUED')) })
  })

  await page.goto('/')
  await page.getByLabel('Project ID').fill('demo')
  await page.getByRole('button', { name: /Open project/i }).click()
  await expect(page.getByText('retry-job')).toBeVisible()
  await page.getByRole('button', { name: 'Retry' }).click()
  await retryStarted
  await page.getByRole('button', { name: /Open project/i }).click()
  await reloadStarted
  const retryResponse = page.waitForResponse((response) => response.url().endsWith('/retry-job/retry'))
  releaseRetry()
  await retryResponse
  releaseReload()
  await expect(page.getByText('Demo Office')).toBeVisible()
  await expect(page.getByText('Loading project state…')).toHaveCount(0)
})

test('durable job actions preserve identity and send tenant plus actor headers', async ({ page }) => {
  await page.route('**/projects/demo', async (route) => {
    await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(projectView) })
  })
  await page.route('**/projects/demo/baseline', async (route) => {
    await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(demoBaseline) })
  })
  await page.route('**/projects/demo/review', async (route) => {
    await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify([check('check-1')]) })
  })
  await page.route('**/projects/demo/artifacts', async (route) => {
    await route.fulfill({ status: 200, contentType: 'application/json', body: '[]' })
  })
  await page.route('**/projects/demo/jobs', async (route) => {
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify([
        jobView('job-failed', 'FAILED', { retryable: true, lastError: 'TRANSIENT_IO' }),
        jobView('job-running', 'RUNNING'),
        jobView('job-unknown', 'OUTCOME_UNKNOWN', { lastError: 'LEASE_EXPIRED_RECONCILIATION_REQUIRED' }),
      ]),
    })
  })

  await page.route('**/projects/demo/jobs/job-failed/retry', async (route) => {
    const request = route.request()
    expect(request.headers()['x-tenant-id']).toBe('tenant-demo')
    expect(request.headers()['x-actor-id']).toBe('actor-demo')
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify(jobView('job-failed', 'QUEUED', { attempt: 2 })),
    })
  })
  await page.route('**/projects/demo/jobs/job-running/cancel', async (route) => {
    const request = route.request()
    expect(request.headers()['x-tenant-id']).toBe('tenant-demo')
    expect(request.headers()['x-actor-id']).toBe('actor-demo')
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
  await expect(page.getByText('LEASE_EXPIRED_RECONCILIATION_REQUIRED')).toBeVisible()

  const retryRequest = page.waitForRequest((request) =>
    request.url().endsWith('/projects/demo/jobs/job-failed/retry') && request.method() === 'POST',
  )
  await page.getByRole('button', { name: 'Retry' }).click()
  expect((await retryRequest).url()).toContain('job-failed/retry')

  const cancelRequest = page.waitForRequest((request) =>
    request.url().endsWith('/projects/demo/jobs/job-running/cancel') && request.method() === 'POST',
  )
  await page.getByRole('button', { name: 'Cancel' }).click()
  expect((await cancelRequest).url()).toContain('job-running/cancel')
})

test('upload hashes the file, sends idempotency key and actor identity, then surfaces the same durable job', async ({ page }) => {
  await page.route('**/projects/demo', async (route) => {
    await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(projectView) })
  })
  await routeProjectCapabilities(page)

  let uploadSeen = false
  await page.route('**/projects/demo/imports', async (route) => {
    const request = route.request()
    expect(request.method()).toBe('POST')
    expect(request.headers()['x-tenant-id']).toBe('tenant-demo')
    expect(request.headers()['x-actor-id']).toBe('actor-demo')
    expect(request.headers()['idempotency-key']).toMatch(/^upload-demo-[0-9a-f]{64}$/)
    uploadSeen = true
    await route.fulfill({
      status: 202,
      contentType: 'application/json',
      body: JSON.stringify({
        ...jobView('job-upload-1', 'QUEUED'),
        source_name: 'sample.dxf',
        size_bytes: 6,
        sha256: 'sha256:' + 'b'.repeat(64),
      }),
    })
  })

  await page.goto('/')
  await page.getByLabel('Project ID').fill('demo')
  await page.getByRole('button', { name: /Open project/i }).click()
  await page.locator('input[type="file"]').setInputFiles({
    name: 'sample.dxf',
    mimeType: 'application/dxf',
    buffer: Buffer.from('0\nEOF\n'),
  })
  await expect(page.getByText('Queued job-upload-1')).toBeVisible()
  expect(uploadSeen).toBe(true)
})

test('the upload input can open the file picker from the keyboard', async ({ page }) => {
  await page.route('**/projects/demo', async (route) => {
    await route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(projectView) })
  })
  await routeProjectCapabilities(page)

  await page.goto('/')
  await page.getByLabel('Project ID').fill('demo')
  await page.getByRole('button', { name: /Open project/i }).click()
  const input = page.locator('input[type="file"]')
  await input.focus()
  await expect(input).toBeFocused()
  const chooser = page.waitForEvent('filechooser')
  await input.press('Enter')
  await chooser
})
