import { expect, test } from '@playwright/test'

const PROJECT_ID = 'project-demo-e2e'

test('one-click demo is visible and downloadable through the real FastAPI + browser path', async ({ page }) => {
  await page.goto('/')
  await page.getByLabel('Project ID').fill(PROJECT_ID)
  await page.getByRole('button', { name: /Open project/i }).click()

  await expect(page.getByText('One Click Demo Office')).toBeVisible()
  await expect(page.getByText('Blocked')).toBeVisible()
  await expect(page.getByText(/Review unavailable · HTTP_ERROR|Review unavailable · REVIEW_NOT_READY/)).toBeVisible()

  await expect(page.getByText('draft-plan.dxf')).toBeVisible()
  await expect(page.getByText('draft-summary.pdf')).toBeVisible()
  await expect(page.getByText('draft-schedule.xlsx')).toBeVisible()

  const downloadPromise = page.waitForEvent('download')
  await page.getByRole('button', { name: 'Download' }).first().click()
  const download = await downloadPromise
  expect(download.suggestedFilename()).toMatch(/draft-(plan\.dxf|summary\.pdf|schedule\.xlsx)/)

  const fileInput = page.locator('input[type="file"]')
  await fileInput.setInputFiles('../../fixtures/dxf/demo_office_mm.dxf')
  await expect(page.getByText(/Queued job_/)).toBeVisible()
  await expect(page.getByText('input-audit')).toBeVisible()

  await page.getByRole('button', { name: 'Interface direction' }).click()
  await expect(page.locator('html')).toHaveAttribute('dir', 'rtl')
  await expect(page.locator('html')).toHaveAttribute('lang', 'ar')
})
