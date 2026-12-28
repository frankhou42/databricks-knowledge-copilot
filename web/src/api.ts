export interface Passage {
  id: string
  page: string
  title: string
  text: string
}

export interface Answer {
  id: number
  outcome: 'answered' | 'unknown' | 'failed'
  answer: string
  cited: string | null
  quote: string | null
  passages: Passage[]
}

export interface Insights {
  totals: {
    release: string
    asked: number
    answered: number
    unknown: number
    failed: number
    up: number
    down: number
    seconds: number
    tokens: number
  }[]
  pages: { page: string; cited: number; up: number; down: number }[]
  gaps: { question: string; asked: number; reason: string }[]
  reasons: { reason: string; n: number }[]
  notes: { question: string; answer: string; note: string; cited: string | null }[]
  broken: { page: string; problem: string }[]
  passages: number
  search: string
}

export async function call<T>(url: string, body?: unknown): Promise<T> {
  let r: Response
  try {
    r = await fetch(url, {
      signal: AbortSignal.timeout(180_000),
      ...(body !== undefined && {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
      }),
    })
  } catch {
    throw new Error('The server can’t be reached.')
  }
  const data = await r.json().catch(() => null)
  if (!r.ok || data === null) throw new Error(`The server answered with an error (${r.status}).`)
  return data as T
}

const REPO = 'https://github.com/zephyrproject-rtos/zephyr'

/** The original of a page in the corpus. */
export function original(page: string): string {
  const issue = /^issues\/(\d+)\.md$/.exec(page)
  if (issue) return `${REPO}/issues/${issue[1]}`
  return `${REPO}/blob/v4.5.1/doc/${page.replace(/^docs\//, '').replace(/\.md$/, '.rst')}`
}
