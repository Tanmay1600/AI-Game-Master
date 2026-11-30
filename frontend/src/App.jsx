import { useEffect, useRef, useState } from 'react'

const DEFAULT_EXAMPLE_COMMANDS = [
  'look around',
  'check inventory',
]

function generateSessionId() {
  return `game-${Date.now().toString(36)}`
}

export default function App() {
  const [sessionId, setSessionId] = useState(() => generateSessionId())
  const [worldMeta, setWorldMeta] = useState(null)
  const [gameState, setGameState] = useState(null)
  const [story, setStory] = useState([])
  const [input, setInput] = useState('')
  const [isThinking, setIsThinking] = useState(false)
  const [elapsedSec, setElapsedSec] = useState(0)
  const [errorState, setErrorState] = useState(null)
  const [debugOpen, setDebugOpen] = useState(false)
  const [debugTurns, setDebugTurns] = useState([])
  const [savedSessions, setSavedSessions] = useState([])
  const [loadModalOpen, setLoadModalOpen] = useState(false)
  const [statusBanner, setStatusBanner] = useState(null)

  const inputRef = useRef(null)
  const storyEndRef = useRef(null)
  const thinkingStartRef = useRef(null)

  useEffect(() => {
    storyEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [story, isThinking, errorState])

  useEffect(() => {
    if (!isThinking) {
      thinkingStartRef.current = null
      setElapsedSec(0)
      return
    }
    thinkingStartRef.current = Date.now()
    const timer = setInterval(() => {
      if (thinkingStartRef.current) {
        setElapsedSec(+((Date.now() - thinkingStartRef.current) / 1000).toFixed(1))
      }
    }, 100)
    return () => clearInterval(timer)
  }, [isThinking])

  function buildStoryFromTurns(turns, meta) {
    const intro =
      meta?.start_intro || 'Your adventure begins. Type a command below to explore.'
    const entries = [{ id: 'intro', kind: 'intro', text: intro }]
    ;(turns || []).forEach((turn, idx) => {
      if (turn.error) return
      if (turn.input) {
        entries.push({ id: `p-${idx}`, kind: 'player', text: turn.input })
      }
      if (turn.narration) {
        const hasRejected =
          Array.isArray(turn.validation_results) &&
          turn.validation_results.some((a) => a.valid === false)
        entries.push({
          id: `n-${idx}`,
          kind: turn.needs_clarification
            ? 'clarification'
            : hasRejected
              ? 'rejected'
              : 'narration',
          text: turn.narration,
          actions: turn.validation_results || [],
        })
      }
    })
    return entries
  }

  useEffect(() => {
    let active = true
    async function init() {
      try {
        const worldRes = await fetch('/api/world')
        const worldJson = worldRes.ok ? await worldRes.json() : null
        if (active && worldJson) {
          setWorldMeta(worldJson)
        }
        const savedSid = localStorage.getItem('ai_gm_session_id')
        if (savedSid) {
          const checkRes = await fetch(`/api/sessions/${encodeURIComponent(savedSid)}`)
          if (checkRes.ok) {
            await handleLoadSession(savedSid, worldJson)
            return
          }
        }
        await startNewGame(generateSessionId(), worldJson)
      } catch {
        if (active) {
          setErrorState({
            message: 'The storyteller lost their train of thought. Try again.',
            retryCommand: null,
          })
        }
      }
    }
    init()
    return () => {
      active = false
    }
  }, [])

  async function refreshSessions() {
    try {
      const res = await fetch('/api/sessions')
      if (res.ok) {
        const data = await res.json()
        setSavedSessions(data.sessions || [])
      }
    } catch {
      // Ignore background list error
    }
  }

  async function refreshDebug(sid) {
    try {
      const res = await fetch(`/api/sessions/${encodeURIComponent(sid)}/debug`)
      if (res.ok) {
        const data = await res.json()
        setDebugTurns(data.turns || [])
      }
    } catch {
      // Ignore debug fetch error
    }
  }

  async function startNewGame(newSid = generateSessionId(), metaOverride = worldMeta) {
    setErrorState(null)
    setStatusBanner(null)
    const res = await fetch('/api/new', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ session_id: newSid }),
    })
    if (!res.ok) {
      setErrorState({
        message: 'Could not start a new adventure. Please try again.',
        retryCommand: null,
      })
      return
    }
    const data = await res.json()
    localStorage.setItem('ai_gm_session_id', newSid)
    setSessionId(newSid)
    setGameState(data.state)
    setDebugTurns([])
    const intro =
      metaOverride?.start_intro || 'Your adventure begins. Type a command below to explore.'
    setStory([{ id: Date.now(), kind: 'intro', text: intro }])
    await refreshSessions()
    setTimeout(() => inputRef.current?.focus(), 20)
  }

  async function handleSave() {
    localStorage.setItem('ai_gm_session_id', sessionId)
    setStatusBanner(`Session "${sessionId}" is saved in SQLite.`)
    await refreshSessions()
    setTimeout(() => setStatusBanner(null), 3000)
  }

  async function handleLoadSession(targetSid, metaOverride = worldMeta) {
    setErrorState(null)
    const res = await fetch(`/api/sessions/${encodeURIComponent(targetSid)}`)
    if (!res.ok) {
      setErrorState({
        message: 'Could not load that saved session.',
        retryCommand: null,
      })
      return
    }
    const data = await res.json()
    localStorage.setItem('ai_gm_session_id', targetSid)
    setSessionId(targetSid)
    setGameState(data.state)
    setLoadModalOpen(false)
    const debugRes = await fetch(`/api/sessions/${encodeURIComponent(targetSid)}/debug`)
    const debugData = debugRes.ok ? await debugRes.json() : { turns: [] }
    const turns = debugData.turns || []
    setDebugTurns(turns)
    setStory(buildStoryFromTurns(turns, metaOverride))
    await refreshSessions()
    setTimeout(() => inputRef.current?.focus(), 20)
  }

  async function submitCommand(commandText) {
    const trimmed = commandText.trim()
    if (!trimmed || isThinking) return

    setErrorState(null)
    setInput('')
    setIsThinking(true)
    setStory((prev) => [...prev, { id: Date.now(), kind: 'player', text: trimmed }])

    try {
      const res = await fetch('/api/turn', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ session_id: sessionId, input: trimmed }),
      })

      if (!res.ok) {
        setErrorState({
          message: 'The storyteller lost their train of thought. Try again.',
          retryCommand: trimmed,
        })
        return
      }

      const data = await res.json()
      setGameState(data.state)

      const hasRejected =
        Array.isArray(data.actions) && data.actions.some((action) => action.valid === false)

      setStory((prev) => [
        ...prev,
        {
          id: Date.now() + 1,
          kind: data.needs_clarification
            ? 'clarification'
            : hasRejected
              ? 'rejected'
              : 'narration',
          text: data.narration,
          actions: data.actions || [],
        },
      ])

      await refreshDebug(sessionId)
    } catch {
      setErrorState({
        message: 'The storyteller lost their train of thought. Try again.',
        retryCommand: trimmed,
      })
    } finally {
      setIsThinking(false)
      setTimeout(() => inputRef.current?.focus(), 20)
    }
  }

  function handleFormSubmit(e) {
    e.preventDefault()
    submitCommand(input)
  }

  const isGameOver = gameState?.status === 'won' || gameState?.status === 'lost'
  const roomDisplayName =
    (gameState && worldMeta?.rooms?.[gameState.room]?.name) || gameState?.room || '—'
  const maxInventory = worldMeta?.max_inventory ?? 5
  const maxHealth = worldMeta?.max_health ?? 10

  return (
    <div className="min-h-screen bg-stone-950 text-stone-100 flex flex-col">
      {/* Header */}
      <header className="border-b border-stone-800 bg-stone-900/90 px-6 py-3 flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <h1 className="text-lg font-bold tracking-wide text-amber-300">AI Game Master</h1>
          <span className="text-xs px-2 py-0.5 rounded bg-stone-800 text-stone-300 border border-stone-700">
            Session: {sessionId}
          </span>
        </div>

        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => startNewGame()}
            className="px-3 py-1.5 text-sm font-medium rounded bg-amber-600 hover:bg-amber-500 text-stone-950 focus:outline-none focus:ring-2 focus:ring-amber-300 cursor-pointer"
          >
            New Game
          </button>
          <button
            type="button"
            onClick={handleSave}
            className="px-3 py-1.5 text-sm font-medium rounded bg-stone-800 hover:bg-stone-700 border border-stone-700 focus:outline-none focus:ring-2 focus:ring-amber-300 cursor-pointer"
          >
            Save
          </button>
          <button
            type="button"
            onClick={() => {
              refreshSessions()
              setLoadModalOpen((prev) => !prev)
            }}
            className="px-3 py-1.5 text-sm font-medium rounded bg-stone-800 hover:bg-stone-700 border border-stone-700 focus:outline-none focus:ring-2 focus:ring-amber-300 cursor-pointer"
          >
            Load
          </button>
          <button
            type="button"
            aria-expanded={debugOpen}
            onClick={() => {
              const next = !debugOpen
              setDebugOpen(next)
              if (next) refreshDebug(sessionId)
            }}
            className={`px-3 py-1.5 text-sm font-medium rounded border focus:outline-none focus:ring-2 focus:ring-amber-300 cursor-pointer ${
              debugOpen
                ? 'bg-indigo-600 border-indigo-400 text-white'
                : 'bg-stone-800 hover:bg-stone-700 border-stone-700 text-stone-200'
            }`}
          >
            Debug {debugOpen ? 'On' : 'Off'}
          </button>
        </div>
      </header>

      {statusBanner && (
        <div className="bg-emerald-950/80 border-b border-emerald-700 px-6 py-2 text-xs text-emerald-200">
          {statusBanner}
        </div>
      )}

      {loadModalOpen && (
        <div className="bg-stone-900 border-b border-stone-700 px-6 py-3 flex flex-wrap items-center gap-2">
          <span className="text-xs font-semibold uppercase tracking-wider text-stone-400 mr-2">
            Saved Sessions:
          </span>
          {savedSessions.length === 0 ? (
            <span className="text-xs text-stone-400">No saved sessions found.</span>
          ) : (
            savedSessions.map((sid) => (
              <button
                key={sid}
                type="button"
                onClick={() => handleLoadSession(sid)}
                className="px-2.5 py-1 text-xs rounded bg-stone-800 hover:bg-stone-700 border border-stone-600 focus:outline-none focus:ring-2 focus:ring-amber-300 cursor-pointer"
              >
                {sid}
              </button>
            ))
          )}
        </div>
      )}

      {/* Main Content */}
      <main className="flex-1 max-w-7xl w-full mx-auto p-4 grid grid-cols-1 lg:grid-cols-12 gap-4 overflow-hidden">
        {/* Story Column */}
        <section
          aria-label="Adventure story"
          className={`${
            debugOpen ? 'lg:col-span-5' : 'lg:col-span-8'
          } flex flex-col bg-stone-900 border border-stone-800 rounded-lg overflow-hidden h-[calc(100vh-8.5rem)]`}
        >
          <div className="flex-1 overflow-y-auto p-5 space-y-4">
            {story.map((entry) => (
              <div key={entry.id}>
                {entry.kind === 'intro' && (
                  <div className="p-4 rounded-lg bg-stone-800/70 border border-stone-700 text-stone-200 space-y-3">
                    <p className="leading-relaxed">{entry.text}</p>
                    <div className="flex flex-wrap gap-2 pt-1">
                      {(worldMeta?.example_commands || DEFAULT_EXAMPLE_COMMANDS).map((cmd) => (
                        <button
                          key={cmd}
                          type="button"
                          disabled={isThinking || isGameOver}
                          onClick={() => submitCommand(cmd)}
                          className="text-xs px-2.5 py-1 rounded-full bg-stone-900 hover:bg-stone-700 border border-stone-600 text-amber-200 focus:outline-none focus:ring-2 focus:ring-amber-300 cursor-pointer disabled:opacity-50"
                        >
                          Try: &ldquo;{cmd}&rdquo;
                        </button>
                      ))}
                    </div>
                  </div>
                )}

                {entry.kind === 'player' && (
                  <div className="flex justify-end">
                    <div className="max-w-[85%] px-3.5 py-2 rounded-lg bg-amber-900/40 border border-amber-700/60 text-amber-100 text-sm">
                      &gt; {entry.text}
                    </div>
                  </div>
                )}

                {entry.kind === 'narration' && (
                  <div className="p-3.5 rounded-lg bg-stone-800/50 border border-stone-700/70 text-stone-100 leading-relaxed">
                    {entry.text}
                  </div>
                )}

                {entry.kind === 'rejected' && (
                  <div className="p-3.5 rounded-lg bg-stone-800/40 border border-amber-800/60 text-stone-300 italic leading-relaxed">
                    <span className="not-italic text-[11px] uppercase tracking-wider text-amber-400 font-semibold block mb-1">
                      Action Blocked
                    </span>
                    {entry.text}
                  </div>
                )}

                {entry.kind === 'clarification' && (
                  <div className="p-3.5 rounded-lg bg-sky-950/60 border border-sky-600 text-sky-100 leading-relaxed">
                    <span className="text-[11px] uppercase tracking-wider text-sky-300 font-semibold block mb-1">
                      Clarification Needed
                    </span>
                    {entry.text}
                  </div>
                )}
              </div>
            ))}

            {isThinking && (
              <div
                role="status"
                className="p-3 rounded-lg bg-stone-800/50 border border-stone-700 text-amber-300 text-sm flex items-center gap-2"
              >
                <span className="inline-block w-2 h-2 rounded-full bg-amber-400 animate-pulse" />
                Thinking... ({elapsedSec.toFixed(1)}s)
              </div>
            )}

            {errorState && (
              <div
                role="alert"
                className="p-3.5 rounded-lg bg-rose-950/60 border border-rose-700 text-rose-100 flex items-center justify-between gap-3"
              >
                <span className="text-sm">{errorState.message}</span>
                {errorState.retryCommand && (
                  <button
                    type="button"
                    onClick={() => submitCommand(errorState.retryCommand)}
                    className="px-3 py-1 text-xs font-semibold rounded bg-rose-700 hover:bg-rose-600 text-white focus:outline-none focus:ring-2 focus:ring-rose-300 cursor-pointer"
                  >
                    Retry
                  </button>
                )}
              </div>
            )}

            {isGameOver && (
              <div
                className={`p-4 rounded-lg border flex items-center justify-between gap-3 ${
                  gameState.status === 'won'
                    ? 'bg-emerald-950/70 border-emerald-600 text-emerald-100'
                    : 'bg-rose-950/70 border-rose-600 text-rose-100'
                }`}
              >
                <div>
                  <p className="font-bold text-sm uppercase tracking-wider">
                    {gameState.status === 'won' ? 'Victory!' : 'Defeat'}
                  </p>
                  <p className="text-xs opacity-90">
                    The adventure has ended. Start a new game to play again.
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() => startNewGame()}
                  className="px-3 py-1.5 text-xs font-semibold rounded bg-amber-500 hover:bg-amber-400 text-stone-950 focus:outline-none focus:ring-2 focus:ring-amber-200 cursor-pointer"
                >
                  New Game
                </button>
              </div>
            )}

            <div ref={storyEndRef} />
          </div>

          {/* Command Input */}
          <form onSubmit={handleFormSubmit} className="border-t border-stone-800 p-3 bg-stone-900">
            <label htmlFor="command-input" className="sr-only">
              Enter your adventure command
            </label>
            <div className="flex gap-2">
              <input
                id="command-input"
                ref={inputRef}
                type="text"
                value={input}
                onChange={(e) => setInput(e.target.value)}
                disabled={isThinking || isGameOver}
                placeholder={
                  isGameOver
                    ? 'Game over — click New Game to play again'
                    : 'Type a command (e.g. "take oil lamp and go up")...'
                }
                className="flex-1 px-3.5 py-2 rounded bg-stone-950 border border-stone-700 text-stone-100 placeholder-stone-500 focus:outline-none focus:ring-2 focus:ring-amber-400 disabled:opacity-50"
              />
              <button
                type="submit"
                disabled={isThinking || isGameOver || !input.trim()}
                className="px-4 py-2 rounded bg-amber-600 hover:bg-amber-500 text-stone-950 font-semibold text-sm focus:outline-none focus:ring-2 focus:ring-amber-300 disabled:opacity-40 cursor-pointer"
              >
                Send
              </button>
            </div>
          </form>
        </section>

        {/* State Panel */}
        <aside
          aria-label="Player state"
          className={`${
            debugOpen ? 'lg:col-span-3' : 'lg:col-span-4'
          } bg-stone-900 border border-stone-800 rounded-lg p-5 space-y-5 h-[calc(100vh-8.5rem)] overflow-y-auto`}
        >
          <h2 className="text-sm font-bold uppercase tracking-wider text-stone-400 border-b border-stone-800 pb-2">
            Adventurer State
          </h2>

          <div>
            <div className="text-xs text-stone-400">Location</div>
            <div className="text-base font-semibold text-amber-200 mt-0.5">{roomDisplayName}</div>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div className="p-3 rounded bg-stone-950 border border-stone-800">
              <div className="text-xs text-stone-400">Health</div>
              <div className="text-lg font-bold text-emerald-400 mt-0.5">
                {gameState ? `${gameState.health} / ${maxHealth}` : '—'}
              </div>
            </div>
            <div className="p-3 rounded bg-stone-950 border border-stone-800">
              <div className="text-xs text-stone-400">Coins</div>
              <div className="text-lg font-bold text-amber-300 mt-0.5">
                {gameState ? gameState.coins : '—'}
              </div>
            </div>
          </div>

          <div>
            <div className="flex items-center justify-between text-xs text-stone-400 mb-1.5">
              <span>Inventory</span>
              <span>
                {gameState ? `${gameState.inventory.length} / ${maxInventory}` : `0 / ${maxInventory}`}
              </span>
            </div>
            {gameState && gameState.inventory.length > 0 ? (
              <ul className="space-y-1.5">
                {gameState.inventory.map((itemId) => (
                  <li
                    key={itemId}
                    className="px-3 py-1.5 rounded bg-stone-950 border border-stone-800 text-sm text-stone-200"
                  >
                    {worldMeta?.items?.[itemId]?.name || itemId}
                  </li>
                ))}
              </ul>
            ) : (
              <p className="text-xs text-stone-500 italic">Empty</p>
            )}
          </div>

          <div>
            <div className="text-xs text-stone-400">Game Status</div>
            <span
              className={`inline-block mt-1 px-2.5 py-0.5 rounded text-xs font-semibold uppercase ${
                gameState?.status === 'won'
                  ? 'bg-emerald-900 text-emerald-200'
                  : gameState?.status === 'lost'
                    ? 'bg-rose-900 text-rose-200'
                    : 'bg-stone-800 text-stone-200'
              }`}
            >
              {gameState?.status || 'loading'}
            </span>
          </div>
        </aside>

        {/* Debug Panel */}
        {debugOpen && (
          <aside
            aria-label="Developer debug panel"
            className="lg:col-span-4 bg-stone-900 border border-indigo-800/70 rounded-lg p-4 space-y-3 h-[calc(100vh-8.5rem)] overflow-y-auto"
          >
            <h2 className="text-sm font-bold uppercase tracking-wider text-indigo-300 border-b border-stone-800 pb-2">
              Debug Trace ({debugTurns.length} turns)
            </h2>
            {debugTurns.length === 0 ? (
              <p className="text-xs text-stone-500 italic">Play a turn to inspect trace data.</p>
            ) : (
              debugTurns
                .slice()
                .reverse()
                .map((turn, idx) => (
                  <div
                    key={`${turn.timestamp}-${idx}`}
                    className="p-3 rounded bg-stone-950 border border-stone-800 text-xs space-y-2"
                  >
                    <div className="font-semibold text-amber-200">&gt; {turn.input}</div>
                    <div className="text-stone-400">
                      Timings: parser {turn.timings_ms?.parser_ms ?? 0}ms | engine{' '}
                      {turn.timings_ms?.engine_ms ?? 0}ms | narrator{' '}
                      {turn.timings_ms?.narrator_ms ?? 0}ms
                    </div>
                    <div>
                      <span className="text-stone-400">Actions:</span>
                      <pre className="mt-1 p-2 rounded bg-stone-900 text-stone-200 overflow-x-auto">
                        {JSON.stringify(turn.validation_results, null, 2)}
                      </pre>
                    </div>
                    <div>
                      <span className="text-stone-400">Raw Parser Output:</span>
                      <pre className="mt-1 p-2 rounded bg-stone-900 text-indigo-200 overflow-x-auto whitespace-pre-wrap">
                        {turn.parser_raw_output || '—'}
                      </pre>
                    </div>
                  </div>
                ))
            )}
          </aside>
        )}
      </main>
    </div>
  )
}
