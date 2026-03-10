import { useEffect, useState } from 'react'
import {
  Lightbulb,
  Plus,
  Play,
  Check,
  Trash2,
  ArrowLeft,
  Send,
  Sparkles,
  Brain,
  Zap,
  ChevronDown,
} from 'lucide-react'
import { useBrainstormStore } from '@/stores/brainstormStore'

// ─── Source badge colors ────────────────────────────────────────────────────

const SOURCE_STYLES: Record<string, { bg: string; text: string; label: string }> = {
  human:  { bg: 'bg-blue-500/15',   text: 'text-blue-400',    label: 'You' },
  opus:   { bg: 'bg-purple-500/15', text: 'text-purple-400',  label: 'Opus' },
  sonnet: { bg: 'bg-amber-500/15',  text: 'text-amber-400',   label: 'Sonnet' },
  haiku:  { bg: 'bg-emerald-500/15', text: 'text-emerald-400', label: 'Haiku' },
}

const SIZE_LABELS: Record<string, { label: string; desc: string }> = {
  small:  { label: 'Quick',    desc: 'Haiku only · 2 rounds' },
  medium: { label: 'Balanced', desc: 'Sonnet + Haiku · 3 rounds' },
  large:  { label: 'Deep',     desc: 'Opus + Sonnet + Haiku · 5 rounds' },
}

// ─── Create Session Modal ───────────────────────────────────────────────────

function CreateSessionModal({ onClose, onCreate }: {
  onClose: () => void
  onCreate: (data: { title: string; topic: string; context?: string; size: string }) => void
}) {
  const [title, setTitle] = useState('')
  const [topic, setTopic] = useState('')
  const [context, setContext] = useState('')
  const [size, setSize] = useState('medium')

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault()
    if (!title.trim() || !topic.trim()) return
    onCreate({ title: title.trim(), topic: topic.trim(), context: context.trim() || undefined, size })
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60">
      <form onSubmit={handleSubmit} className="card w-full max-w-lg mx-4 space-y-4">
        <h2 className="text-lg font-bold text-slate-100">New Brainstorm Session</h2>

        <div>
          <label className="text-xs text-slate-400 block mb-1">Title</label>
          <input
            className="input-field w-full"
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder="e.g. Architecture for auth system"
            autoFocus
          />
        </div>

        <div>
          <label className="text-xs text-slate-400 block mb-1">Topic / Question</label>
          <textarea
            className="input-field w-full h-24 resize-none"
            value={topic}
            onChange={(e) => setTopic(e.target.value)}
            placeholder="What specific problem or question should we brainstorm about?"
          />
        </div>

        <div>
          <label className="text-xs text-slate-400 block mb-1">Context (optional)</label>
          <textarea
            className="input-field w-full h-16 resize-none"
            value={context}
            onChange={(e) => setContext(e.target.value)}
            placeholder="Any constraints, existing decisions, or background info..."
          />
        </div>

        <div>
          <label className="text-xs text-slate-400 block mb-1">Session Size</label>
          <div className="grid grid-cols-3 gap-2">
            {(['small', 'medium', 'large'] as const).map((s) => (
              <button
                key={s}
                type="button"
                onClick={() => setSize(s)}
                className={`p-3 rounded-lg border text-left transition-colors ${
                  size === s
                    ? 'border-blue-500 bg-blue-500/10 text-blue-400'
                    : 'border-slate-700 bg-slate-800/50 text-slate-400 hover:border-slate-600'
                }`}
              >
                <p className="text-sm font-medium">{SIZE_LABELS[s].label}</p>
                <p className="text-[10px] mt-0.5 opacity-70">{SIZE_LABELS[s].desc}</p>
              </button>
            ))}
          </div>
        </div>

        <div className="flex justify-end gap-2 pt-2">
          <button type="button" onClick={onClose} className="btn-secondary">Cancel</button>
          <button type="submit" disabled={!title.trim() || !topic.trim()} className="btn-primary">
            Create Session
          </button>
        </div>
      </form>
    </div>
  )
}

// ─── Session Detail View ────────────────────────────────────────────────────

function SessionView() {
  const activeSession = useBrainstormStore((s) => s.activeSession)
  const isGenerating = useBrainstormStore((s) => s.isGenerating)
  const addIdea = useBrainstormStore((s) => s.addIdea)
  const runAIRound = useBrainstormStore((s) => s.runAIRound)
  const completeSession = useBrainstormStore((s) => s.completeSession)
  const clearActive = useBrainstormStore((s) => s.clearActive)

  const [newIdea, setNewIdea] = useState('')
  const [focus, setFocus] = useState('')
  const [showFocus, setShowFocus] = useState(false)

  if (!activeSession) return null

  const isActive = activeSession.status === 'active'
  const canGenerate = isActive && activeSession.currentRound < activeSession.maxRounds && !isGenerating
  const roundsLeft = activeSession.maxRounds - activeSession.currentRound

  const handleAddIdea = () => {
    if (!newIdea.trim()) return
    addIdea(newIdea.trim())
    setNewIdea('')
  }

  const handleGenerate = () => {
    runAIRound(undefined, focus.trim() || undefined)
    setFocus('')
    setShowFocus(false)
  }

  // Group ideas by round
  const rounds: Record<number, typeof activeSession.ideas> = {}
  for (const idea of activeSession.ideas) {
    const r = idea.roundNumber
    if (!rounds[r]) rounds[r] = []
    rounds[r].push(idea)
  }
  const roundNumbers = Object.keys(rounds).map(Number).sort((a, b) => a - b)

  return (
    <div className="p-6 space-y-4 animate-fade-in">
      {/* Header */}
      <div className="flex items-start gap-4">
        <button onClick={clearActive} className="p-2 rounded-lg hover:bg-slate-800 text-slate-400 mt-0.5">
          <ArrowLeft size={18} />
        </button>
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2">
            <h1 className="text-xl font-bold text-slate-100 truncate">{activeSession.title}</h1>
            <span className={`text-[10px] px-2 py-0.5 rounded-full font-medium ${
              activeSession.status === 'active' ? 'bg-emerald-500/15 text-emerald-400'
              : activeSession.status === 'completed' ? 'bg-blue-500/15 text-blue-400'
              : 'bg-slate-700 text-slate-400'
            }`}>
              {activeSession.status}
            </span>
          </div>
          <p className="text-sm text-slate-400 mt-0.5">{activeSession.topic}</p>
          {activeSession.context && (
            <p className="text-xs text-slate-500 mt-1">{activeSession.context}</p>
          )}
        </div>
        <div className="flex items-center gap-2 shrink-0">
          <span className="text-xs text-slate-500">
            Round {activeSession.currentRound}/{activeSession.maxRounds} · {activeSession.ideaCount} ideas
          </span>
          {isActive && (
            <button onClick={completeSession} className="btn-secondary text-xs flex items-center gap-1">
              <Check size={12} /> Complete
            </button>
          )}
        </div>
      </div>

      {/* Progress bar */}
      <div className="h-1.5 bg-slate-700 rounded-full overflow-hidden">
        <div
          className="h-full bg-gradient-to-r from-blue-600 to-purple-500 rounded-full transition-all duration-700"
          style={{ width: `${(activeSession.currentRound / activeSession.maxRounds) * 100}%` }}
        />
      </div>

      {/* Controls */}
      {isActive && (
        <div className="flex gap-2">
          {/* Human idea input */}
          <div className="flex-1 flex gap-2">
            <input
              className="input-field flex-1"
              value={newIdea}
              onChange={(e) => setNewIdea(e.target.value)}
              onKeyDown={(e) => e.key === 'Enter' && handleAddIdea()}
              placeholder="Add your idea..."
            />
            <button
              onClick={handleAddIdea}
              disabled={!newIdea.trim()}
              className="btn-primary px-3"
            >
              <Send size={14} />
            </button>
          </div>

          {/* AI generate button */}
          <div className="flex items-center gap-1">
            {showFocus && (
              <input
                className="input-field w-48 text-xs"
                value={focus}
                onChange={(e) => setFocus(e.target.value)}
                placeholder="Focus this round on..."
                autoFocus
              />
            )}
            <button
              onClick={() => setShowFocus(!showFocus)}
              className="p-2 rounded-lg text-slate-400 hover:bg-slate-800"
              title="Set focus for AI round"
            >
              <ChevronDown size={14} className={showFocus ? 'rotate-180 transition-transform' : 'transition-transform'} />
            </button>
            <button
              onClick={handleGenerate}
              disabled={!canGenerate}
              className="btn-primary flex items-center gap-1.5"
            >
              {isGenerating ? (
                <>
                  <span className="w-3 h-3 border-2 border-white/30 border-t-white rounded-full animate-spin" />
                  Generating...
                </>
              ) : (
                <>
                  <Sparkles size={14} />
                  Run AI Round ({roundsLeft} left)
                </>
              )}
            </button>
          </div>
        </div>
      )}

      {/* Ideas by round */}
      <div className="space-y-6">
        {roundNumbers.length === 0 && (
          <div className="text-center py-16 text-slate-500">
            <Brain size={40} className="mx-auto mb-3 opacity-30" />
            <p>No ideas yet. Add your ideas or run an AI round.</p>
          </div>
        )}

        {roundNumbers.map((roundNum) => (
          <div key={roundNum}>
            <div className="flex items-center gap-2 mb-2">
              <span className="text-xs font-medium text-slate-500 uppercase tracking-wider">
                Round {roundNum}
              </span>
              <div className="flex-1 h-px bg-slate-800" />
              <span className="text-xs text-slate-600">{rounds[roundNum].length} ideas</span>
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-2 xl:grid-cols-3 gap-3">
              {rounds[roundNum].map((idea) => {
                const style = SOURCE_STYLES[idea.source] || SOURCE_STYLES.human
                return (
                  <div key={idea.id} className="card p-3 space-y-2">
                    <div className="flex items-center gap-2">
                      <span className={`text-[10px] px-1.5 py-0.5 rounded font-medium ${style.bg} ${style.text}`}>
                        {style.label}
                      </span>
                    </div>
                    <p className="text-sm text-slate-300 leading-relaxed">{idea.content}</p>
                  </div>
                )
              })}
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}

// ─── Main Page ──────────────────────────────────────────────────────────────

export function Brainstorm() {
  const sessions = useBrainstormStore((s) => s.sessions)
  const activeSession = useBrainstormStore((s) => s.activeSession)
  const isLoading = useBrainstormStore((s) => s.isLoading)
  const fetchSessions = useBrainstormStore((s) => s.fetchSessions)
  const loadSession = useBrainstormStore((s) => s.loadSession)
  const createSession = useBrainstormStore((s) => s.createSession)
  const deleteSession = useBrainstormStore((s) => s.deleteSession)

  const [showCreate, setShowCreate] = useState(false)

  useEffect(() => {
    fetchSessions()
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  // Session detail view
  if (activeSession) {
    return <SessionView />
  }

  // Session list view
  return (
    <div className="p-6 space-y-6 animate-fade-in">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-slate-100">Brainstorm</h1>
          <p className="text-sm text-slate-400 mt-0.5">
            Collaborative sessions with AI subagents
          </p>
        </div>
        <button onClick={() => setShowCreate(true)} className="btn-primary flex items-center gap-1.5">
          <Plus size={14} /> New Session
        </button>
      </div>

      {isLoading && (
        <div className="flex items-center justify-center py-16">
          <p className="text-slate-400">Loading...</p>
        </div>
      )}

      {!isLoading && sessions.length === 0 && (
        <div className="text-center py-20 text-slate-500">
          <Lightbulb size={48} className="mx-auto mb-4 opacity-20" />
          <p className="text-lg font-medium text-slate-400">No brainstorm sessions yet</p>
          <p className="text-sm mt-1">Create one to start generating ideas with AI agents.</p>
        </div>
      )}

      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
        {sessions.map((session) => {
          const isActive = session.status === 'active'
          return (
            <div
              key={session.id}
              className="card hover:border-slate-600 transition-colors cursor-pointer group"
              onClick={() => loadSession(session.id)}
            >
              <div className="flex items-start justify-between mb-2">
                <div className="flex items-center gap-2">
                  {isActive ? (
                    <Zap size={14} className="text-emerald-400" />
                  ) : (
                    <Check size={14} className="text-blue-400" />
                  )}
                  <span className={`text-[10px] px-1.5 py-0.5 rounded font-medium ${
                    isActive ? 'bg-emerald-500/15 text-emerald-400' : 'bg-blue-500/15 text-blue-400'
                  }`}>
                    {session.status}
                  </span>
                </div>
                <button
                  onClick={(e) => {
                    e.stopPropagation()
                    if (window.confirm('Delete this session?')) deleteSession(session.id)
                  }}
                  className="p-1 rounded text-slate-600 hover:text-red-400 hover:bg-red-500/10 opacity-0 group-hover:opacity-100 transition-all"
                >
                  <Trash2 size={12} />
                </button>
              </div>

              <h3 className="font-medium text-slate-200 truncate">{session.title}</h3>
              <p className="text-xs text-slate-500 mt-1 line-clamp-2">{session.topic}</p>

              <div className="flex items-center justify-between mt-3 pt-3 border-t border-slate-800">
                <span className="text-[10px] text-slate-500 capitalize">{SIZE_LABELS[session.size]?.label || session.size}</span>
                <span className="text-[10px] text-slate-500">
                  R{session.currentRound}/{session.maxRounds} · {session.ideaCount} ideas
                </span>
              </div>
            </div>
          )
        })}
      </div>

      {showCreate && (
        <CreateSessionModal
          onClose={() => setShowCreate(false)}
          onCreate={async (data) => {
            const session = await createSession(data)
            setShowCreate(false)
            loadSession(session.id)
          }}
        />
      )}
    </div>
  )
}
