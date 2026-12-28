import AxeBuilder from '@axe-core/playwright'
import { expect, test } from '@playwright/test'

async function ask(page, question) {
  await page.getByLabel('Your question').fill(question)
  await page.getByRole('button', { name: 'Ask', exact: true }).click()
}
const last = (page) => page.getByRole('article').last()

async function check(page) {
  const r = await new AxeBuilder({ page })
    .withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa'])
    .analyze()
  expect(r.violations.map((v) => `${v.id}: ${v.nodes[0].html}`)).toEqual([])
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(
    page.viewportSize().width,
  )
}

test('a known question gets an answer with its source, and a vote reaches the other page', async ({ page }) => {
  await page.goto('/')
  await page.getByRole('button', { name: /What does uart_poll_in return/ }).click()
  await expect(last(page)).toContainText('It returns -1 when there is no data.')
  const source = last(page).getByRole('blockquote')
  await expect(source).toContainText('returns a character or -1')
  await expect(source.getByRole('link')).toHaveAttribute(
    'href', 'https://github.com/zephyrproject-rtos/zephyr/blob/v4.5.1/doc/hardware/peripherals/uart.rst')
  await last(page).getByRole('button', { name: /Not helpful/ }).click()
  await last(page).getByLabel('What was wrong?').fill('too short')
  await last(page).getByRole('button', { name: 'Send' }).click()
  await expect(last(page).getByRole('status')).toHaveText('Thank you, saved.')
  await page.getByRole('link', { name: 'What to fix' }).click()
  await expect(page.getByRole('link', { name: 'docs/hardware/peripherals/uart.md' })).toBeVisible()
  await expect(page.getByText('too short')).toBeVisible()
  await page.getByRole('link', { name: 'Ask', exact: true }).click()
  await expect(last(page)).toContainText('It returns -1') // the chat is still there
})

test('no support means no answer, and the question is listed as a gap', async ({ page }) => {
  await page.goto('/')
  await ask(page, 'Which invented fact does the sensor data have?')
  await expect(last(page)).toContainText('I don’t know'.replace('’', "'"))
  await expect(last(page)).not.toContainText('Cheese')
  await page.getByRole('link', { name: 'What to fix' }).click()
  await expect(page.getByRole('cell', { name: /Which invented fact/ })).toBeVisible()
  await expect(page.getByText('the quote is not in the passages').first()).toBeVisible()
})

test('a model that fails is not a missing answer, and the page works on', async ({ page }) => {
  await page.goto('/')
  await ask(page, 'Can the uart break?')
  await expect(last(page)).toContainText('The model isn')
  await expect(last(page).getByRole('button', { name: /Helpful/ })).toHaveCount(0)
  await ask(page, 'What does uart_poll_in return?')
  await expect(last(page)).toContainText('-1')
})

test('without a server the question stays in the field', async ({ page }) => {
  await page.goto('/')
  await page.route('**/api/ask', (r) => r.abort())
  await ask(page, 'What is a message queue?')
  await expect(page.getByRole('alert')).toContainText('can’t be reached')
  await expect(page.getByLabel('Your question')).toHaveValue('What is a message queue?')
})

for (const colorScheme of ['light', 'dark']) {
  for (const width of [320, 1280]) {
    test(`no accessibility findings, ${colorScheme}, ${width} pixels`, async ({ page }) => {
      await page.emulateMedia({ colorScheme })
      await page.setViewportSize({ width, height: 800 })
      await page.goto('/')
      await check(page)
      await ask(page, 'What does uart_poll_in return?')
      await last(page).getByText('Passages that were read').click()
      await last(page).getByRole('button', { name: /Not helpful/ }).click()
      await check(page)
      await page.getByRole('link', { name: 'What to fix' }).click()
      await expect(page.getByRole('heading', { name: 'Pages to fix' })).toBeVisible()
      await check(page)
    })
  }
}
