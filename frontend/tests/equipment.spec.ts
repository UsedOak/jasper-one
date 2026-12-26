import { test, expect } from '@playwright/test'
import { readFileSync } from 'node:fs'
import { join } from 'node:path'

test.use({ baseURL: 'https://localhost:18443', ignoreHTTPSErrors: true })
for (const width of [390, 768, 1440, 320]) {
  test('equipment workflow ' + width, async ({ page }) => {
    test.setTimeout(75000)
    page.setDefaultTimeout(7000)
    const click = (name: string) => page.getByRole('button', { name, exact: true }).click()
    const label = (name: string) => page.getByLabel(name, { exact: true })
    const snap = async (name: string) => {
      await expect
        .poll(() => page.evaluate(() => document.documentElement.scrollWidth - innerWidth))
        .toBeLessThanOrEqual(0)
      if (process.env.CAPTURE)
        await page.screenshot({ path: 'test-results/qa-' + name + '-' + width + '.png', fullPage: true })
    }
    const customer = 'QA Equipment Studio ' + width,
      unit = 'North office switch ' + width
    await page.setViewportSize({ width, height: 900 })
    await page.emulateMedia({ colorScheme: width === 390 || width === 1440 ? 'dark' : 'light' })
    await page.goto('/customers')
    await label('Username').fill('operator')
    await label('Password').fill(process.env.TEST_PASSWORD!)
    await click('Sign in')
    await click('New customer')
    const dialog = page.getByRole('dialog')
    await dialog.locator('[name=name]').fill(customer)
    await dialog.locator('[name=kind]').selectOption('Business')
    await dialog.locator('[name=status]').selectOption('Client')
    await click('Save customer')
    await page.getByRole('group', {name:'Record sections', exact:true}).waitFor()
    if (await page.getByRole('button', {name:'More sections'}).isVisible()) await page.getByRole('button', {name:'More sections'}).click()
    await click('Files')
    await page.getByLabel('Choose files').setInputFiles(join(process.env.SAMPLES!, 'Wave.png'))
    await expect(page.locator('.fmQueue strong')).toContainText('1 of 1 saved')
    await page.getByRole('group', {name:'Record sections', exact:true}).waitFor()
    if (await page.getByRole('button', {name:'More sections'}).isVisible()) await page.getByRole('button', {name:'More sections'}).click()
    await click('Equipment')
    await click('New equipment')
    await label('Equipment name').fill(unit)
    await label('Manufacturer').fill('QA Systems')
    await label('Model').fill('Port 48')
    await label('Serial number').fill('QA-99876543')
    await page.getByRole('combobox', { name: 'Installed location' }).waitFor()
    await snap('editor')
    await click('Save equipment')
    await click('Link file')
    await page.getByRole('combobox', { name: 'Customer document' }).selectOption({ index: 1 })
    await click('Save')
    await expect(page.locator('.eqArt img')).toBeVisible()
    await click('Manage warranties')
    await label('Expires').fill('2030-01-01')
    await label('Warning window in days').fill('30')
    await click('Save')
    await expect(page.getByText('Manufacturer · Active', { exact: false }).first()).toBeVisible()
    await click('QR labels')
    if (process.env.QR_SAMPLE) {
      // A camera stand-in streams a pre-existing external test image on localhost.
      await page.route('**/qr-test-fixture.png', route => route.fulfill({contentType:'image/png',body:readFileSync(process.env.QR_SAMPLE!)}))
      await page.evaluate(async (sample) => {
        const image = await createImageBitmap(await (await fetch('/' + sample)).blob())
        const canvas = document.createElement('canvas')
        canvas.width = image.width
        canvas.height = image.height
        const ctx = canvas.getContext('2d')!
        navigator.mediaDevices.getUserMedia = async () => {
          const stream = canvas.captureStream(10)
          const timer = window.setInterval(() => {
            if (!stream.active) clearInterval(timer)
            else ctx.drawImage(image, 0, 0)
          }, 100)
          return stream
        }
      }, 'qr-test-fixture.png')
      await click('Use camera')
      await expect(page.getByRole('textbox', {name:'QR value'})).toHaveValue(/^MEBKM:URL:/)
      await page.getByRole('textbox', {name:'QR value'}).fill('')
      await page.getByLabel('Import QR image').setInputFiles(process.env.QR_SAMPLE)
      await expect(page.getByRole('textbox',{name:'QR value'})).toHaveValue(/^MEBKM:URL:/)
      await click('Check code')
      await expect(page.getByText('Available for assignment')).toBeVisible()
      expect(new URL(page.url()).pathname).toMatch(/^\/equipment\//)
    }
    await page.getByRole('textbox',{name:'QR value'}).fill('https://example.invalid/' + width)
    await click('Check code')
    await label('Label purpose').fill('Exterior')
    await page.getByRole('checkbox').check()
    await click('Assign code')
    await expect(page.getByText('QR history saved.')).toBeVisible()
    await click('Done')
    await click('Configuration vault (0)')
    await label('Confirm password').fill(process.env.TEST_PASSWORD!)
    await click('Unlock for 3 minutes')
    await page
      .locator('input[type=file]')
      .setInputFiles({
        name: 'sample.backup',
        mimeType: 'application/octet-stream',
        buffer: Buffer.from('test fixture'),
      })
    await label('Compatibility').fill('QA 1.0')
    await label('Revision notes').fill('Synthetic')
    await click('Encrypt & save revision')
    await expect(page.getByText(/v1 · Current/)).toBeVisible()
    await snap('vault')
    await click('Close vault')
    await expect(page.getByText('Configuration stored')).toBeVisible()
    await snap('equipment')
    await page.getByRole('link', { name: 'Registry' }).click()
    await label('Search equipment').fill(unit)
    await expect(page.getByText('1 equipment record', { exact: true })).toBeVisible()
    await snap('registry')
    await click('Compact')
    await snap('compact')
  })
}
