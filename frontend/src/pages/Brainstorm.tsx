import { useEffect, useState } from 'react'
import {
  Lightbulb,
  Plus,
  Check,
  Trash2,
  ArrowLeft,
  Send,
  Sparkles,
  Brain,
  Zap,
  ThumbsUp,
  ThumbsDown,
  Tag,
  Merge,
  ChevronRight,
} from 'lucide-react'
import { useBrainstormStore } from '@/stores/brainstormStore'
import { useAuthStore } from '@/stores/authStore'

// ─── Constants ──────────────────────────────────────────────────────────────

const SOURCE_STYLES: Record<string, { bg: string; text: string; label: string }> = {
  human:  { bg: 'bg-blue-500/15',    text: 'text-blue-400',    label: 'You' },
  opus:   { bg: 'bg-purple-500/15',  text: 'text-purple-400',  label: 'Opus' },
  sonnet: { bg: 'bg-amber-500/15',   text: 'text-amber-400',   label: 'Sonnet' },
  haiku:  { bg: 'bg-emerald-500/15', text: 'text-emerald-400', label: 'Haiku' },
}

const SIZE_LABELS: Record<string, { label: string; desc: string }> = {
  small:  { label: 'Quick',    desc: 'Haiku only · 2 rounds' },
  medium: { label: 'Balanced', desc: 'Sonnet + Haiku · 3 rounds' },
  large:  { label: 'Deep',     desc: 'Opus + Sonnet + Haiku · 5 rounds' },
}

const PHASES = ['diverge', 'cluster', 'vote', 'combine', 'done'] as const
const PHASE_LABELS: Record<string, string> = {
  diverge: 'Diverge', cluster: 'Cluster', vote: 'Vote', combine: 'Combine', done: 'Done',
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
          <input className="input-field w-full" value={title} onChange={(e) => setTitle(e.target.value)}
            placeholder="e.g. Architecture decisions" autoFocus />
        </div>
        <div>
          <label className="text-xs text-slate-400 block mb-1">Topic / Question</label>
          <textarea className="input-field w-full h-24 resize-none" value={topic} onChange={(e) => setTopic(e.target.value)}
            placeholder="What should we brainstorm about?" />
        </div>
        <div>
          <label className="text-xs text-slate-400 block mb-1">Context (optional)</label>
          <textarea className="input-field w-full h-16 resize-none" value={context} onChange={(e) => setContext(e.target.value)}
            placeholder="Constraints, background..." />
        </div>
        <div>
          <label className="text-xs text-slate-400 block mb-1">Session Size</label>
          <div className="grid grid-cols-3 gap-2">
            {(['small', 'medium', 'large'] as const).map((s) => (
              <button key={s} type="button" onClick={() => setSize(s)}
                className={`p-3 rounded-lg border text-left transition-colors ${
                  size === s ? 'border-blue-500 bg-blue-500/10 text-blue-400'
                    : 'border-slate-700 bg-slate-800/50 text-slate-400 hover:border-slate-600'}`}>
                <p className="text-sm font-medium">{SIZE_LABELS[s].label}</p>
                <p className="text-[10px] mt-0.5 opacity-70">{SIZE_LABELS[s].desc}</p>
              </button>
            ))}
          </div>
        </div>
        <div className="flex justify-end gap-2 pt-2">
          <button type="button" onClick={onClose} className="btn-secondary">Cancel</button>
          <button type="submit" disabled={!title.trim() || !topic.trim()} className="btn-primary">Create</button>
        </div>
      </form>
    </div>
  )
}

// ─── Phase Stepper ──────────────────────────────────────────────────────────

function PhaseStepper({ currentPhase }: { currentPhase: string }) {
  const currentIdx = PHASES.indexOf(currentPhase as typeof PHASES[number])
  return (
    <div className="flex items-center gap-1">
      {PHASES.map((phase, i) => (
        <div key={phase} className="flex items-center">
          <div className={`text-xs px-2.5 py-1 rounded-full font-medium transition-colors ${
            i < currentIdx ? 'bg-emerald-500/15 text-emerald-400'
            : i === currentIdx ? 'bg-blue-500/20 text-blue-400 ring-1 ring-blue-500/40'
            : 'bg-slate-800 text-slate-600'}`}>
            {PHASE_LABELS[phase]}
          </div>
          {i < PHASES.length - 1 && <ChevronRight size={12} className="text-slate-700 mx-0.5" />}
        </div>
      ))}
    </div>
  )
}

// ─── Idea Card ──────────────────────────────────────────────────────────────

function IdeaCard({ idea, phase, onVote, onGroup, onSelect, isSelected, existingGroups }: {
  idea: ReturnType<typeof useBrainstormStore>['activeSession'] extends { ideas: (infer T)[] } ? T : never
  phase: string
  onVote?: (dir: 'up' | 'down') => void
  onGroup?: (label: string) => void
  onSelect?: () => void
  isSelected?: boolean
  existingGroups: string[]
}) {
  const style = SOURCE_STYLES[idea.source] || SOURCE_STYLES.human
  const [showGroupInput, setShowGroupInput] = useState(false)
  const [groupInput, setGroupInput] = useState(idea.groupLabel || '')

  return (
    <div className={`p-3 rounded-lg border transition-colors ${
      isSelected ? 'border-blue-500 bg-blue-500/5' : 'border-slate-800 bg-slate-800/30 hover:border-slate-700'
    } ${phase === 'combine' && onSelect ? 'cursor-pointer' : ''}`}
      onClick={phase === 'combine' && onSelect ? onSelect : undefined}>

      <div className="flex items-start justify-between gap-2">
        <p className="text-sm text-slate-300 flex-1">{idea.content}</p>
        <div className="flex items-center gap-1 shrink-0">
          {idea.source === 'human' && idea.authorNickname && (
            <span className="text-[9px] px-1.5 py-0.5 rounded bg-slate-700 text-slate-400 font-medium">
              {idea.authorNickname}
            </span>
          )}
          <span className={`text-[9px] px-1.5 py-0.5 rounded font-medium ${style.bg} ${style.text}`}>
            {idea.source === 'human' && idea.authorNickname ? 'Human' : style.label}
          </span>
        </div>
      </div>

      {/* Vote buttons (vote phase) */}
      {phase === 'vote' && onVote && (
        <div className="flex items-center gap-2 mt-2">
          <button onClick={() => onVote('up')}
            className="p-1 rounded text-slate-500 hover:text-emerald-400 hover:bg-emerald-500/10">
            <ThumbsUp size={12} />
          </button>
          <span className={`text-xs font-medium min-w-[1.5rem] text-center ${
            idea.votes > 0 ? 'text-emerald-400' : idea.votes < 0 ? 'text-red-400' : 'text-slate-600'}`}>
            {idea.votes > 0 ? '+' : ''}{idea.votes}
          </span>
          <button onClick={() => onVote('down')}
            className="p-1 rounded text-slate-500 hover:text-red-400 hover:bg-red-500/10">
            <ThumbsDown size={12} />
          </button>
        </div>
      )}

      {/* Group label (cluster phase) */}
      {phase === 'cluster' && (
        <div className="mt-2">
          {idea.groupLabel && !showGroupInput ? (
            <button onClick={() => setShowGroupInput(true)}
              className="text-[10px] px-2 py-0.5 rounded bg-indigo-500/15 text-indigo-400 font-medium hover:bg-indigo-500/25">
              <Tag size={8} className="inline mr-1" />{idea.groupLabel}
            </button>
          ) : showGroupInput ? (
            <div className="flex gap-1">
              <input className="input-field text-xs flex-1 py-1" value={groupInput}
                onChange={(e) => setGroupInput(e.target.value)}
                onKeyDown={(e) => { if (e.key === 'Enter' && groupInput.trim() && onGroup) { onGroup(groupInput.trim()); setShowGroupInput(false) }}}
                placeholder="Group name..." autoFocus list="group-suggestions" />
              <datalist id="group-suggestions">
                {existingGroups.map((g) => <option key={g} value={g} />)}
              </datalist>
              <button onClick={() => { if (groupInput.trim() && onGroup) { onGroup(groupInput.trim()); setShowGroupInput(false) }}}
                className="text-xs px-2 py-1 bg-indigo-500/20 text-indigo-400 rounded hover:bg-indigo-500/30">Set</button>
            </div>
          ) : (
            <button onClick={() => setShowGroupInput(true)}
              className="text-[10px] text-slate-600 hover:text-slate-400">+ Add group</button>
          )}
        </div>
      )}

      {/* Show votes in non-vote phases too if they exist */}
      {phase !== 'vote' && idea.votes !== 0 && (
        <div className="mt-1.5">
          <span className={`text-[10px] ${idea.votes > 0 ? 'text-emerald-500' : 'text-red-500'}`}>
            {idea.votes > 0 ? '+' : ''}{idea.votes} votes
          </span>
        </div>
      )}

      {/* Group label badge in non-cluster phases */}
      {phase !== 'cluster' && idea.groupLabel && (
        <div className="mt-1.5">
          <span className="text-[9px] px-1.5 py-0.5 rounded bg-indigo-500/10 text-indigo-400">
            {idea.groupLabel}
          </span>
        </div>
      )}
    </div>
  )
}

// ─── Session Detail View ────────────────────────────────────────────────────

function SessionView() {
  const activeSession = useBrainstormStore((s) => s.activeSession)
  const isGenerating = useBrainstormStore((s) => s.isGenerating)
  const addIdea = useBrainstormStore((s) => s.addIdea)
  const currentUser = useAuthStore((s) => s.user)
  const runAIRound = useBrainstormStore((s) => s.runAIRound)
  const voteIdea = useBrainstormStore((s) => s.voteIdea)
  const groupIdea = useBrainstormStore((s) => s.groupIdea)
  const combineIdeasAction = useBrainstormStore((s) => s.combineIdeas)
  const advancePhase = useBrainstormStore((s) => s.advancePhase)
  const clearActive = useBrainstormStore((s) => s.clearActive)

  const [newIdea, setNewIdea] = useState('')
  const [focus, setFocus] = useState('')
  const [selectedIds, setSelectedIds] = useState<Set<string>>(new Set())
  const [combineText, setCombineText] = useState('')

  if (!activeSession) return null

  const phase = activeSession.phase
  const ideas = activeSession.ideas.filter((i) => !i.isCombined)
  const combinedIdeas = activeSession.ideas.filter((i) => i.isCombined)
  const canAdvance = phase !== 'done'
  const roundsLeft = activeSession.maxRounds - activeSession.currentRound

  // Existing group labels for autocomplete
  const existingGroups = [...new Set(ideas.map((i) => i.groupLabel).filter(Boolean) as string[])]

  // Group ideas by label for cluster/vote/combine views
  const grouped: Record<string, typeof ideas> = {}
  const ungrouped: typeof ideas = []
  for (const idea of ideas) {
    if (idea.groupLabel) {
      if (!grouped[idea.groupLabel]) grouped[idea.groupLabel] = []
      grouped[idea.groupLabel].push(idea)
    } else {
      ungrouped.push(idea)
    }
  }

  const handleAddIdea = () => {
    if (!newIdea.trim()) return
    addIdea(
      newIdea.trim(),
      currentUser?.id,
      currentUser?.nickname || currentUser?.displayName,
    )
    setNewIdea('')
  }

  const handleGenerate = () => {
    runAIRound(undefined, focus.trim() || undefined)
    setFocus('')
  }

  const toggleSelect = (id: string) => {
    setSelectedIds((prev) => {
      const next = new Set(prev)
      if (next.has(id)) next.delete(id)
      else next.add(id)
      return next
    })
  }

  const handleCombine = () => {
    if (!combineText.trim() || selectedIds.size === 0) return
    combineIdeasAction([...selectedIds], combineText.trim())
    setSelectedIds(new Set())
    setCombineText('')
  }

  return (
    <div className="p-6 space-y-4 animate-fade-in">
      {/* Header */}
      <div className="flex items-start gap-4">
        <button onClick={clearActive} className="p-2 rounded-lg hover:bg-slate-800 text-slate-400 mt-0.5">
          <ArrowLeft size={18} />
        </button>
        <div className="flex-1 min-w-0">
          <h1 className="text-xl font-bold text-slate-100 truncate">{activeSession.title}</h1>
          <p className="text-sm text-slate-400 mt-0.5">{activeSession.topic}</p>
        </div>
        <span className="text-xs text-slate-500 shrink-0">{activeSession.ideaCount} ideas</span>
      </div>

      {/* Phase stepper */}
      <div className="flex items-center justify-between">
        <PhaseStepper currentPhase={phase} />
        {canAdvance && (
          <button onClick={advancePhase}
            className="btn-secondary text-xs flex items-center gap-1">
            Next: {PHASE_LABELS[PHASES[PHASES.indexOf(phase as typeof PHASES[number]) + 1]]}
            <ChevronRight size={12} />
          </button>
        )}
      </div>

      {/* Phase-specific controls */}
      {phase === 'diverge' && (
        <div className="flex gap-2">
          <input className="input-field flex-1" value={newIdea}
            onChange={(e) => setNewIdea(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && handleAddIdea()}
            placeholder="Add a short idea (one sentence)..." />
          <button onClick={handleAddIdea} disabled={!newIdea.trim()} className="btn-primary px-3">
            <Send size={14} />
          </button>
          <input className="input-field w-40 text-xs" value={focus}
            onChange={(e) => setFocus(e.target.value)}
            placeholder="AI focus (optional)" />
          <button onClick={handleGenerate}
            disabled={roundsLeft <= 0 || isGenerating}
            className="btn-primary flex items-center gap-1.5">
            {isGenerating ? (
              <><span className="w-3 h-3 border-2 border-white/30 border-t-white rounded-full animate-spin" />Generating...</>
            ) : (
              <><Sparkles size={14} />AI Round ({roundsLeft})</>
            )}
          </button>
        </div>
      )}

      {phase === 'combine' && (
        <div className="flex gap-2 items-end">
          <div className="flex-1">
            <p className="text-xs text-slate-500 mb-1">Select ideas to combine, then write a merged proposal:</p>
            <div className="flex gap-2">
              <input className="input-field flex-1" value={combineText}
                onChange={(e) => setCombineText(e.target.value)}
                placeholder="Write combined proposal..." />
              <button onClick={handleCombine}
                disabled={selectedIds.size === 0 || !combineText.trim()}
                className="btn-primary flex items-center gap-1.5">
                <Merge size={14} />Combine ({selectedIds.size})
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Ideas display */}
      {ideas.length === 0 && combinedIdeas.length === 0 ? (
        <div className="text-center py-16 text-slate-500">
          <Brain size={40} className="mx-auto mb-3 opacity-30" />
          <p>No ideas yet. Add yours or run an AI round.</p>
        </div>
      ) : (phase === 'diverge') ? (
        /* Diverge: flat grid of all ideas */
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-2">
          {ideas.map((idea) => (
            <IdeaCard key={idea.id} idea={idea} phase={phase} existingGroups={existingGroups} />
          ))}
        </div>
      ) : (
        /* Cluster/Vote/Combine: grouped view */
        <div className="space-y-6">
          {Object.entries(grouped)
            .sort(([, a], [, b]) => {
              const aVotes = a.reduce((s, i) => s + i.votes, 0)
              const bVotes = b.reduce((s, i) => s + i.votes, 0)
              return bVotes - aVotes
            })
            .map(([label, groupIdeas]) => (
            <div key={label}>
              <div className="flex items-center gap-2 mb-2">
                <Tag size={12} className="text-indigo-400" />
                <span className="text-sm font-medium text-indigo-400">{label}</span>
                <div className="flex-1 h-px bg-slate-800" />
                <span className="text-xs text-slate-600">
                  {groupIdeas.length} ideas · {groupIdeas.reduce((s, i) => s + i.votes, 0)} votes
                </span>
              </div>
              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-2">
                {groupIdeas
                  .sort((a, b) => b.votes - a.votes)
                  .map((idea) => (
                  <IdeaCard key={idea.id} idea={idea} phase={phase}
                    onVote={(dir) => voteIdea(idea.id, dir)}
                    onGroup={(label) => groupIdea(idea.id, label)}
                    onSelect={() => toggleSelect(idea.id)}
                    isSelected={selectedIds.has(idea.id)}
                    existingGroups={existingGroups} />
                ))}
              </div>
            </div>
          ))}

          {ungrouped.length > 0 && (
            <div>
              <div className="flex items-center gap-2 mb-2">
                <span className="text-sm font-medium text-slate-500">Ungrouped</span>
                <div className="flex-1 h-px bg-slate-800" />
                <span className="text-xs text-slate-600">{ungrouped.length} ideas</span>
              </div>
              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-2">
                {ungrouped.map((idea) => (
                  <IdeaCard key={idea.id} idea={idea} phase={phase}
                    onVote={(dir) => voteIdea(idea.id, dir)}
                    onGroup={(label) => groupIdea(idea.id, label)}
                    onSelect={() => toggleSelect(idea.id)}
                    isSelected={selectedIds.has(idea.id)}
                    existingGroups={existingGroups} />
                ))}
              </div>
            </div>
          )}

          {/* Combined proposals */}
          {combinedIdeas.length > 0 && (
            <div>
              <div className="flex items-center gap-2 mb-2">
                <Merge size={12} className="text-blue-400" />
                <span className="text-sm font-medium text-blue-400">Proposals</span>
                <div className="flex-1 h-px bg-slate-800" />
              </div>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                {combinedIdeas.map((idea) => (
                  <div key={idea.id} className="p-4 rounded-lg border border-blue-500/30 bg-blue-500/5">
                    <p className="text-sm text-slate-200">{idea.content}</p>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}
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

  if (activeSession) return <SessionView />

  return (
    <div className="p-6 space-y-6 animate-fade-in">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-slate-100">Brainstorm</h1>
          <p className="text-sm text-slate-400 mt-0.5">Diverge → Cluster → Vote → Combine</p>
        </div>
        <button onClick={() => setShowCreate(true)} className="btn-primary flex items-center gap-1.5">
          <Plus size={14} /> New Session
        </button>
      </div>

      {isLoading && <div className="flex items-center justify-center py-16"><p className="text-slate-400">Loading...</p></div>}

      {!isLoading && sessions.length === 0 && (
        <div className="text-center py-20 text-slate-500">
          <Lightbulb size={48} className="mx-auto mb-4 opacity-20" />
          <p className="text-lg font-medium text-slate-400">No brainstorm sessions yet</p>
          <p className="text-sm mt-1">Create one to start generating ideas.</p>
        </div>
      )}

      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
        {sessions.map((session) => (
          <div key={session.id}
            className="card hover:border-slate-600 transition-colors cursor-pointer group"
            onClick={() => loadSession(session.id)}>
            <div className="flex items-start justify-between mb-2">
              <PhaseStepper currentPhase={session.phase} />
              <button onClick={(e) => { e.stopPropagation(); if (window.confirm('Delete?')) deleteSession(session.id) }}
                className="p-1 rounded text-slate-600 hover:text-red-400 opacity-0 group-hover:opacity-100 transition-all">
                <Trash2 size={12} />
              </button>
            </div>
            <h3 className="font-medium text-slate-200 truncate">{session.title}</h3>
            <p className="text-xs text-slate-500 mt-1 line-clamp-2">{session.topic}</p>
            <div className="flex items-center justify-between mt-3 pt-3 border-t border-slate-800">
              <span className="text-[10px] text-slate-500">{SIZE_LABELS[session.size]?.label || session.size}</span>
              <span className="text-[10px] text-slate-500">{session.ideaCount} ideas</span>
            </div>
          </div>
        ))}
      </div>

      {showCreate && (
        <CreateSessionModal onClose={() => setShowCreate(false)}
          onCreate={async (data) => { const s = await createSession(data); setShowCreate(false); loadSession(s.id) }} />
      )}
    </div>
  )
}
