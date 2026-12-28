import { useEffect, useRef, useState } from 'react'
import { call, original, type Answer, type Passage } from './api'

interface Turn {
  key: number
  question: string
  answer?: Answer
  error?: string
}

const EXAMPLES = [
  'What does uart_poll_in return when nothing was received?',
  'Can an interrupt handler wait on an empty message queue?',
  'How many volts does a CAN transceiver need?',
]

export function Chat() {
  const [turns, setTurns] = useState<Turn[]>([])
  const [text, setText] = useState('')
  const end = useRef<HTMLDivElement>(null)
  const busy = turns.some((t) => !t.answer && !t.error)

  useEffect(() => {
    if (turns.length) end.current?.scrollIntoView({ block: 'nearest' })
  }, [turns])

  async function ask(question: string) {
    if (busy || question.trim().length < 3) return
    const key = Date.now()
    setText('')
    setTurns((all) => [...all, { key, question }])
    const done = (part: Partial<Turn>) =>
      setTurns((all) => all.map((t) => (t.key === key ? { ...t, ...part } : t)))
    try {
      done({ answer: await call<Answer>('/api/ask', { question }) })
    } catch (e) {
      done({ error: (e as Error).message })
      setText((now) => now || question) // so that nobody has to type it again
    }
  }

  return (
    <>
      {turns.length === 0 && (
        <div>
          <p>
            Ask about the Zephyr kernel, its drivers and services. Every answer shows the sentence
            it comes from. Each question is answered on its own, without the ones before it.
          </p>
          <ul className="plain">
            {EXAMPLES.map((q) => (
              <li key={q}>
                <button onClick={() => void ask(q)}>{q}</button>
              </li>
            ))}
          </ul>
        </div>
      )}
      <div role="log" aria-label="Answers">
        {turns.map((t) => (
          <article key={t.key}>
            <h2>{t.question}</h2>
            {t.answer ? (
              <AnswerView answer={t.answer} />
            ) : t.error ? (
              <p role="alert">{t.error}</p>
            ) : (
              <p className="quiet">Searching and reading…</p>
            )}
          </article>
        ))}
      </div>
      <div ref={end} />
      <form
        onSubmit={(e) => {
          e.preventDefault()
          void ask(text)
        }}
      >
        <label htmlFor="question">Your question</label>
        <div className="actions">
          <input
            id="question"
            value={text}
            maxLength={500}
            autoComplete="off"
            onChange={(e) => setText(e.target.value)}
          />
          <button className="main" disabled={busy || text.trim().length < 3}>
            Ask
          </button>
        </div>
      </form>
    </>
  )
}

function AnswerView({ answer: a }: { answer: Answer }) {
  const cited = a.passages.find((p) => p.id === a.cited)
  const others = a.passages.filter((p) => p !== cited)
  return (
    <>
      <p className="answer">{a.answer}</p>
      {cited && (
        <blockquote>
          <q>{a.quote}</q>
          <PageLink passage={cited} />
        </blockquote>
      )}
      {a.outcome !== 'failed' && <Vote id={a.id} />}
      {a.passages.length > 0 && (
        <details>
          <summary>{cited ? 'Passages that were read' : 'Passages that didn’t help'}</summary>
          {[...(cited ? [cited] : []), ...others].map((p) => (
            <section key={p.id}>
              <PageLink passage={p} />
              <pre>{p.text}</pre>
            </section>
          ))}
        </details>
      )}
    </>
  )
}

function PageLink({ passage: p }: { passage: Passage }) {
  return (
    <a className="source" href={original(p.page)} target="_blank" rel="noreferrer">
      {p.title || p.page}
    </a>
  )
}

function Vote({ id }: { id: number }) {
  const [vote, setVote] = useState<1 | -1 | null>(null)
  const [note, setNote] = useState('')
  const [state, setState] = useState<'' | 'saved' | 'failed'>('')

  async function send(value: 1 | -1, text = '') {
    setVote(value)
    setState('')
    try {
      await call(`/api/questions/${id}/vote`, { vote: value, note: text })
      setState('saved')
    } catch {
      setState('failed')
    }
  }

  return (
    <div className="actions">
      <button aria-pressed={vote === 1} onClick={() => void send(1)}>
        👍 Helpful
      </button>
      <button aria-pressed={vote === -1} onClick={() => void send(-1)}>
        👎 Not helpful
      </button>
      {vote === -1 && (
        <form
          className="actions"
          onSubmit={(e) => {
            e.preventDefault()
            void send(-1, note)
          }}
        >
          <label>
            What was wrong?{' '}
            <input value={note} maxLength={500} onChange={(e) => setNote(e.target.value)} />
          </label>
          <button>Send</button>
        </form>
      )}
      <span role="status">
        {state === 'saved' ? 'Thank you, saved.' : state === 'failed' ? 'That wasn’t saved.' : ''}
      </span>
    </div>
  )
}
