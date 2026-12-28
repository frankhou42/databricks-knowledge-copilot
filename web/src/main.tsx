import { StrictMode, useEffect, useState } from 'react'
import { createRoot } from 'react-dom/client'
import { Chat } from './Chat'
import { InsightsView } from './InsightsView'
import './style.css'

const view = () => (location.hash === '#insights' ? 'insights' : 'chat')

function App() {
  const [shown, setShown] = useState(view)
  useEffect(() => {
    const follow = () => setShown(view())
    addEventListener('hashchange', follow)
    return () => removeEventListener('hashchange', follow)
  }, [])
  return (
    <>
      <header>
        <h1>Zephyr copilot</h1>
        <nav aria-label="Views">
          <a href="#chat" aria-current={shown === 'chat' ? 'page' : undefined}>
            Ask
          </a>
          <a href="#insights" aria-current={shown === 'insights' ? 'page' : undefined}>
            What to fix
          </a>
        </nav>
      </header>
      <main>
        {/* The chat stays in memory while the other view is open. */}
        <div hidden={shown !== 'chat'}>
          <Chat />
        </div>
        {shown === 'insights' && <InsightsView />}
      </main>
    </>
  )
}

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <App />
  </StrictMode>,
)
