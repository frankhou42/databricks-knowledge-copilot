import { useEffect, useState } from 'react'
import { call, original, type Insights } from './api'

export function InsightsView() {
  const [data, setData] = useState<Insights | null>(null)
  const [error, setError] = useState('')
  useEffect(() => {
    let current = true
    call<Insights>('/api/insights').then(
      (d) => current && setData(d),
      (e: Error) => current && setError(e.message),
    )
    return () => {
      current = false
    }
  }, [])
  if (!data) return error ? <p role="alert">{error}</p> : <p>Loading…</p>
  return (
    <>
      {data.search === 'bm25' && (
        <p className="warning">
          Only the word search is running, because the embedding model wasn’t available at the start.
        </p>
      )}
      <h2>Use</h2>
      <Table
        empty="No questions yet."
        head={['Release', 'Asked', 'Answered', 'Unknown', 'Failed', '👍', '👎', 'Seconds', 'Tokens']}
        rows={data.totals.map((t) => [
          t.release, t.asked, t.answered, t.unknown, t.failed, t.up, t.down, t.seconds,
          t.tokens.toLocaleString('en-US'),
        ])}
      />
      <h2>Pages to fix</h2>
      <p className="quiet">Pages behind answers that people didn’t find helpful.</p>
      <Table
        empty="None."
        head={['Page', 'Cited', '👍', '👎']}
        rows={data.pages.map((p) => [<a href={original(p.page)}>{p.page}</a>, p.cited, p.up, p.down])}
      />
      <h2>Questions without an answer</h2>
      <p className="quiet">Either the documents don’t say it, or the search doesn’t find it.</p>
      <Table
        empty="None."
        head={['Question', 'Asked', 'Why']}
        rows={data.gaps.map((g) => [g.question, g.asked, g.reason])}
      />
      <h2>Why there was no answer</h2>
      <p className="quiet">Many wrong quotes or citations mean that the prompt needs work.</p>
      <Table empty="None." head={['Reason', 'Times']} rows={data.reasons.map((r) => [r.reason, r.n])} />
      <h2>What people said</h2>
      <Table
        empty="Nothing yet."
        head={['Question', 'Answer', 'Note']}
        rows={data.notes.map((n) => [n.question, n.answer, n.note || '–'])}
      />
      {data.broken.length > 0 && (
        <>
          <h2>Documents that can’t be used</h2>
          <Table
            empty=""
            head={['Page', 'Problem']}
            rows={data.broken.map((b) => [b.page, b.problem])}
          />
        </>
      )}
    </>
  )
}

function Table({ head, rows, empty }: { head: string[]; rows: React.ReactNode[][]; empty: string }) {
  if (rows.length === 0) return <p>{empty}</p>
  return (
    <div className="wide" tabIndex={0} role="region" aria-label={`Table: ${head.join(', ')}`}>
      <table>
        <thead>
          <tr>
            {head.map((h) => (
              <th key={h} scope="col">
                {h}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={i}>
              {r.map((c, k) => (
                <td key={k}>{c}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
