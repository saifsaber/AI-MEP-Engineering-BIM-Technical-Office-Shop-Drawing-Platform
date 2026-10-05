import { expect, test } from '@playwright/test'

const API = 'http://127.0.0.1:8000'
const TENANT = 'tenant-demo'

test('real FastAPI + browser flow creates project uploads DXF and fails closed on unavailable gates', async ({ page, request }) => {
  const created = await request.post(`${API}/projects`, {
    headers: { 'X-Tenant-Id': TENANT },
    data: { name: 'Browser Integration Office', stage: 'DESIGN' },
  })
  expect(created.status()).toBe(201)
  const project = await created.json()

  await page.goto('/')
  await page.getByLabel('Project ID').fill(project.project_id)
  await page.getByRole('button', { name: /Open project/i }).click()

  await expect(page.getByText('Browser Integration Office')).toBeVisible()
  await expect(page.getByText('Blocked')).toBeVisible()
  await expect(page.getByText(/Review unavailable · HTTP_ERROR|Review unavailable · REVIEW_NOT_READY/)).toBeVisible()

  const fileInput = page.locator('input[type="file"]')
  await fileInput.setInputFiles('../../fixtures/dxf/demo_office_mm.dxf')
  await expect(page.getByText(/Queued job_/)).toBeVisible()
  await expect(page.getByText('input-audit')).toBeVisible()

  await page.getByRole('button', { name: 'Interface direction' }).click()
  await expect(page.locator('html')).toHaveAttribute('dir', 'rtl')
  await expect(page.locator('html')).toHaveAttribute('lang', 'ar')
})
