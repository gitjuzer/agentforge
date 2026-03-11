import { useEffect, useState } from 'react'
import {
  Lightbulb,
  Plus,
  Trash2,
  ArrowLeft,
  Send,
  Sparkles,
  Brain,
  Tag,
  ChevronRight,
  HelpCircle,
  Layers,
  BarChart3,
  FileText,
  Link2,
  Star,
  CheckSquare,
  Square,
  ArrowRightCircle,
} from 'lucide-react'
import { useBrainstormStore } from '@/stores/brainstormStore'
import { useAuthStore } from '@/stores/authStore'
import type { BrainstormIdea } from '@/utils/api'

// ─── Constants ──────────────────────────────────────────────────────────────

const SOURCE_STYLES: Record<string, { bg: string; text: string; label: string }> = {
  human:  { bg: 'bg-blue-500/15',    text: 'text-blue-400',    label: 'You' },
  opus:   { bg: 'bg-purple-500/15',  text: 'text-purple-400',  label: 'Opus' },
  sonnet: { bg: 'bg-amber-500/15',   text: 'text-amber-400',   label: 'Sonnet' },
  haiku:  { bg: 'bg-emerald-500/15', text: 'text-emerald-400', label: 'Haiku' },
}

const SIZE_LABELS: Record<string, { label: string; desc: string }> = {
  small:  { label: 'Quick',    desc: 'Sonnet · 2 rounds' },
  medium: { label: 'Balanced', desc: 'Opus + Sonnet · 3 rounds' },
  large:  { label: 'Full',     desc: 'Opus + Sonnet + Haiku · 5 rounds' },
}

const PHASES = ['frame', 'diverge', 'cluster', 'critique', 'evaluate', 'synthesize', 'done'] as const
const PHASE_LABELS: Record<string, string> = {
  frame: 'Frame', diverge: 'Diverge', cluster: 'Cluster',
  critique: 'Critique', evaluate: 'Evaluate', synthesize: 'Synthesize', done: 'Done',
}

const IDEA_TYPE_STYLES: Record<string, { bg: string; text: string; label: string }> = {
  new:        { bg: 'bg-blue-500/15',    text: 'text-blue-400',    label: 'New' },
  build_on:   { bg: 'bg-amber-500/15',   text: 'text-amber-400',   label: 'Build-on' },
  generalize: { bg: 'bg-purple-500/15',  text: 'text-purple-400',  label: 'Generalize' },
  combine:    { bg: 'bg-emerald-500/15', text: 'text-emerald-400', label: 'Combine' },
}

function scoreColor(score: number | null): string {
  if (score === null) return 'text-slate-600'
  if (score >= 7) return 'text-emerald-400'
  if (score >= 4) return 'text-amber-400'
  return 'text-red-400'
}

function scoreBgColor(score: number | null): string {
  if (score === null) return 'bg-slate-800'
  if (score >= 7) return 'bg-emerald-500/10'
  if (score >= 4) return 'bg-amber-500/10'
  return 'bg-red-500/10'
}

function combinedScore(idea: { impactScore: number | null; feasibilityScore: number | null; noveltyScore: number | null }): number | null {
  const { impactScore, feasibilityScore, noveltyScore } = idea
  if (impactScore === null && feasibilityScore === null && noveltyScore === null) return null
  const impact = impactScore ?? 0
  const feasibility = feasibilityScore ?? 0
  const novelty = noveltyScore ?? 0
  const count = (impactScore !== null ? 1 : 0) + (feasibilityScore !== null ? 1 : 0) + (noveltyScore !== null ? 1 : 0)
  return count > 0 ? (impact + feasibility + novelty) / count : null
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
    <div className="flex items-center gap-1 flex-wrap">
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

function IdeaCard({ idea, phase, onGroup, onEvaluate, existingGroups, allIdeas }: {
  idea: BrainstormIdea
  phase: string
  onGroup?: (label: string) => void
  onEvaluate?: (scores: { impact: number; feasibility: number; novelty: number }) => void
  existingGroups: string[]
  allIdeas?: BrainstormIdea[]
}) {
  const style = SOURCE_STYLES[idea.source] || SOURCE_STYLES.human
  const typeStyle = IDEA_TYPE_STYLES[idea.ideaType] || IDEA_TYPE_STYLES.new
  const [showGroupInput, setShowGroupInput] = useState(false)
  const [groupInput, setGroupInput] = useState(idea.groupLabel || '')
  const [localImpact, setLocalImpact] = useState(idea.impactScore ?? 5)
  const [localFeasibility, setLocalFeasibility] = useState(idea.feasibilityScore ?? 5)
  const [localNovelty, setLocalNovelty] = useState(idea.noveltyScore ?? 5)

  const parentIdea = idea.parentIdeaId && allIdeas
    ? allIdeas.find((i) => i.id === idea.parentIdeaId)
    : null

  const combined = combinedScore(idea)

  return (
    <div className={`p-3 rounded-lg border transition-colors border-slate-800 bg-slate-800/30 hover:border-slate-700`}>
      {/* Header: type badge + source badge */}
      <div className="flex items-start justify-between gap-2">
        <p className="text-sm text-slate-300 flex-1">{idea.content}</p>
        <div className="flex items-center gap-1 shrink-0">
          {idea.ideaType && idea.ideaType !== 'new' && (
            <span className={`text-[9px] px-1.5 py-0.5 rounded font-medium ${typeStyle.bg} ${typeStyle.text}`}>
              {typeStyle.label}
            </span>
          )}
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

      {/* Parent idea reference */}
      {parentIdea && (
        <div className="mt-1.5 flex items-center gap-1 text-[10px] text-slate-500">
          <Link2 size={9} />
          <span className="truncate">Builds on: "{parentIdea.content.slice(0, 60)}{parentIdea.content.length > 60 ? '...' : ''}"</span>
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

      {/* Evaluation sliders (evaluate phase) */}
      {phase === 'evaluate' && onEvaluate && (
        <div className="mt-3 space-y-2">
          <div>
            <div className="flex justify-between text-[10px] mb-0.5">
              <span className="text-slate-500">Impact</span>
              <span className={scoreColor(localImpact)}>{localImpact}</span>
            </div>
            <input type="range" min={0} max={10} step={1} value={localImpact}
              onChange={(e) => setLocalImpact(Number(e.target.value))}
              className="w-full h-1 bg-slate-700 rounded-lg appearance-none cursor-pointer accent-blue-500" />
          </div>
          <div>
            <div className="flex justify-between text-[10px] mb-0.5">
              <span className="text-slate-500">Feasibility</span>
              <span className={scoreColor(localFeasibility)}>{localFeasibility}</span>
            </div>
            <input type="range" min={0} max={10} step={1} value={localFeasibility}
              onChange={(e) => setLocalFeasibility(Number(e.target.value))}
              className="w-full h-1 bg-slate-700 rounded-lg appearance-none cursor-pointer accent-blue-500" />
          </div>
          <div>
            <div className="flex justify-between text-[10px] mb-0.5">
              <span className="text-slate-500">Novelty</span>
              <span className={scoreColor(localNovelty)}>{localNovelty}</span>
            </div>
            <input type="range" min={0} max={10} step={1} value={localNovelty}
              onChange={(e) => setLocalNovelty(Number(e.target.value))}
              className="w-full h-1 bg-slate-700 rounded-lg appearance-none cursor-pointer accent-blue-500" />
          </div>
          <button
            onClick={() => onEvaluate({ impact: localImpact, feasibility: localFeasibility, novelty: localNovelty })}
            className="text-[10px] px-2 py-1 bg-blue-500/20 text-blue-400 rounded hover:bg-blue-500/30 w-full mt-1">
            Save Scores
          </button>
        </div>
      )}

      {/* Score display (non-evaluate phases, when scores exist) */}
      {phase !== 'evaluate' && combined !== null && (
        <div className={`mt-2 flex items-center gap-2 text-[10px] px-2 py-1 rounded ${scoreBgColor(combined)}`}>
          <Star size={9} className={scoreColor(combined)} />
          <span className={scoreColor(combined)}>
            Score: {combined.toFixed(1)}
          </span>
          {idea.impactScore !== null && (
            <span className="text-slate-500">I:{idea.impactScore}</span>
          )}
          {idea.feasibilityScore !== null && (
            <span className="text-slate-500">F:{idea.feasibilityScore}</span>
          )}
          {idea.noveltyScore !== null && (
            <span className="text-slate-500">N:{idea.noveltyScore}</span>
          )}
        </div>
      )}

      {/* Score display in evaluate phase (existing scores from AI) */}
      {phase === 'evaluate' && idea.scoreCount > 0 && (
        <div className={`mt-2 flex items-center gap-2 text-[10px] px-2 py-1 rounded ${scoreBgColor(combined)}`}>
          <Star size={9} className={scoreColor(combined)} />
          <span className={scoreColor(combined)}>
            Avg: {combined !== null ? combined.toFixed(1) : '-'}
          </span>
          <span className="text-slate-600">({idea.scoreCount} eval{idea.scoreCount !== 1 ? 's' : ''})</span>
        </div>
      )}

      {/* Critique flag */}
      {idea.critiqueFlag && (
        <div className={`mt-2 px-2 py-1.5 rounded text-[10px] ${
          idea.critiqueFlag === 'kill' ? 'bg-red-500/10 border border-red-500/20' :
          idea.critiqueFlag === 'challenge' ? 'bg-yellow-500/10 border border-yellow-500/20' :
          'bg-emerald-500/10 border border-emerald-500/20'
        }`}>
          <span className={`font-semibold ${
            idea.critiqueFlag === 'kill' ? 'text-red-400' :
            idea.critiqueFlag === 'challenge' ? 'text-yellow-400' :
            'text-emerald-400'
          }`}>
            {idea.critiqueFlag === 'kill' ? 'KILL' : idea.critiqueFlag === 'challenge' ? 'CHALLENGE' : 'DEFEND'}
          </span>
          {idea.critiqueReason && (
            <span className="text-slate-400 ml-1.5">{idea.critiqueReason}</span>
          )}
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
  const groupIdea = useBrainstormStore((s) => s.groupIdea)
  const advancePhase = useBrainstormStore((s) => s.advancePhase)
  const clearActive = useBrainstormStore((s) => s.clearActive)
  const frameSessionAction = useBrainstormStore((s) => s.frameSession)
  const autoCluster = useBrainstormStore((s) => s.autoCluster)
  const critiqueIdeas = useBrainstormStore((s) => s.critiqueIdeas)
  const evaluateIdeaAction = useBrainstormStore((s) => s.evaluateIdea)
  const aiEvaluate = useBrainstormStore((s) => s.aiEvaluate)
  const synthesizeAction = useBrainstormStore((s) => s.synthesize)
  const convertIdeas = useBrainstormStore((s) => s.convertIdeas)

  const [newIdea, setNewIdea] = useState('')
  const [ideaType, setIdeaType] = useState<string>('new')
  const [parentIdeaId, setParentIdeaId] = useState<string>('')
  const [focus, setFocus] = useState('')
  const [hmwQuestions, setHmwQuestions] = useState<string[]>([])
  const [customHmw, setCustomHmw] = useState('')

  useEffect(() => {
    if (activeSession && (activeSession.phase === 'frame' || activeSession.phase === 'diverge') && hmwQuestions.length === 0) {
      // Load frame ideas (round 0) from persisted session
      const frameIdeas = activeSession.ideas
        .filter((i) => i.roundNumber === 0)
        .map((i) => i.content)
      if (frameIdeas.length > 0) {
        setHmwQuestions(frameIdeas)
      }
    }
  }, [activeSession])
  const [selectedIds, setSelectedIds] = useState<Set<string>>(new Set())
  const [convertResult, setConvertResult] = useState<{ created: number; tasks: { id: string; title: string }[] } | null>(null)

  const toggleSelect = (id: string) => {
    setSelectedIds((prev) => {
      const next = new Set(prev)
      if (next.has(id)) next.delete(id)
      else next.add(id)
      return next
    })
  }

  const handleConvert = async () => {
    if (selectedIds.size === 0) return
    const result = await convertIdeas([...selectedIds])
    if (result) {
      setConvertResult(result)
      setSelectedIds(new Set())
    }
  }

  if (!activeSession) return null

  const phase = activeSession.phase
  const ideas = activeSession.ideas.filter((i) => !i.isCombined)
  const combinedIdeas = activeSession.ideas.filter((i) => i.isCombined)
  const canAdvance = phase !== 'done'
  const roundsLeft = activeSession.maxRounds - activeSession.currentRound

  // Existing group labels for autocomplete
  const existingGroups = [...new Set(ideas.map((i) => i.groupLabel).filter(Boolean) as string[])]

  // Group ideas by label for cluster/evaluate views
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

  // Sort ideas by combined score for evaluate phase
  const sortedIdeas = phase === 'evaluate'
    ? [...ideas].sort((a, b) => {
        const scoreA = combinedScore(a) ?? -1
        const scoreB = combinedScore(b) ?? -1
        return scoreB - scoreA
      })
    : ideas

  const handleAddIdea = () => {
    if (!newIdea.trim()) return
    addIdea(
      newIdea.trim(),
      currentUser?.id,
      currentUser?.nickname || currentUser?.displayName,
      ideaType,
      parentIdeaId || undefined,
    )
    setNewIdea('')
    setIdeaType('new')
    setParentIdeaId('')
  }

  const handleGenerate = () => {
    runAIRound(undefined, focus.trim() || undefined)
    setFocus('')
  }

  const handleFrame = async () => {
    const questions = await frameSessionAction()
    if (questions.length > 0) {
      setHmwQuestions(questions)
    }
  }

  const handleAddHmw = () => {
    if (!customHmw.trim()) return
    setHmwQuestions((prev) => [...prev, customHmw.trim()])
    setCustomHmw('')
  }

  return (
    <div className="p-4 md:p-6 space-y-4 animate-fade-in">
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
      <div className="flex flex-col md:flex-row items-start md:items-center justify-between gap-2">
        <PhaseStepper currentPhase={phase} />
        {canAdvance && (
          <button onClick={advancePhase}
            className="btn-secondary text-xs flex items-center gap-1">
            Next: {PHASE_LABELS[PHASES[PHASES.indexOf(phase as typeof PHASES[number]) + 1]]}
            <ChevronRight size={12} />
          </button>
        )}
      </div>

      {/* ─── Frame Phase ─── */}
      {phase === 'frame' && (
        <div className="space-y-4">
          <div className="card border-blue-500/20">
            <div className="flex items-center gap-2 mb-3">
              <HelpCircle size={16} className="text-blue-400" />
              <h3 className="text-sm font-medium text-slate-200">Frame the Problem</h3>
            </div>
            <p className="text-sm text-slate-400 mb-4">
              Generate "How Might We..." questions to reframe the topic into actionable directions.
            </p>
            <button onClick={handleFrame} disabled={isGenerating}
              className="btn-primary flex items-center gap-1.5">
              {isGenerating ? (
                <><span className="w-3 h-3 border-2 border-white/30 border-t-white rounded-full animate-spin" />Generating...</>
              ) : (
                <><Sparkles size={14} />Generate HMW Questions</>
              )}
            </button>
          </div>

          {/* Custom HMW input */}
          <div className="flex gap-2">
            <input className="input-field flex-1" value={customHmw}
              onChange={(e) => setCustomHmw(e.target.value)}
              onKeyDown={(e) => e.key === 'Enter' && handleAddHmw()}
              placeholder="Add your own 'How Might We...' question" />
            <button onClick={handleAddHmw} disabled={!customHmw.trim()} className="btn-primary px-3">
              <Plus size={14} />
            </button>
          </div>

          {/* HMW question cards */}
          {hmwQuestions.length > 0 && (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
              {hmwQuestions.map((q, i) => (
                <div key={i} className="p-4 rounded-lg border border-blue-500/20 bg-blue-500/5">
                  <div className="flex items-start gap-2">
                    <HelpCircle size={14} className="text-blue-400 mt-0.5 shrink-0" />
                    <p className="text-sm text-slate-200">{q}</p>
                  </div>
                </div>
              ))}
            </div>
          )}

          {hmwQuestions.length === 0 && (
            <div className="text-center py-12 text-slate-500">
              <HelpCircle size={40} className="mx-auto mb-3 opacity-30" />
              <p>No HMW questions yet. Generate them or add your own.</p>
            </div>
          )}
        </div>
      )}

      {/* ─── Diverge Phase (Brainwriting) ─── */}
      {phase === 'diverge' && (
        <>
          <div className="flex flex-col md:flex-row gap-2">
            <div className="flex gap-2 flex-1">
              <input className="input-field flex-1" value={newIdea}
                onChange={(e) => setNewIdea(e.target.value)}
                onKeyDown={(e) => e.key === 'Enter' && handleAddIdea()}
                placeholder="Add a short idea (one sentence)..." />
              <select className="input-field w-28 text-xs" value={ideaType}
                onChange={(e) => setIdeaType(e.target.value)}>
                <option value="new">New</option>
                <option value="build_on">Build-on</option>
                <option value="generalize">Generalize</option>
                <option value="combine">Combine</option>
              </select>
              {(ideaType === 'build_on' || ideaType === 'generalize') && (
                <select className="input-field w-40 text-xs" value={parentIdeaId}
                  onChange={(e) => setParentIdeaId(e.target.value)}>
                  <option value="">Parent idea...</option>
                  {ideas.map((idea) => (
                    <option key={idea.id} value={idea.id}>
                      {idea.content.slice(0, 40)}{idea.content.length > 40 ? '...' : ''}
                    </option>
                  ))}
                </select>
              )}
              <button onClick={handleAddIdea} disabled={!newIdea.trim()} className="btn-primary px-3">
                <Send size={14} />
              </button>
            </div>
            <div className="flex gap-2">
              <input className="input-field w-40 text-xs" value={focus}
                onChange={(e) => setFocus(e.target.value)}
                placeholder="AI focus (optional)" />
              <button onClick={handleGenerate}
                disabled={roundsLeft <= 0 || isGenerating}
                className="btn-primary flex items-center gap-1.5 whitespace-nowrap">
                {isGenerating ? (
                  <><span className="w-3 h-3 border-2 border-white/30 border-t-white rounded-full animate-spin" />Generating...</>
                ) : (
                  <><Sparkles size={14} />AI Brainwriting ({roundsLeft})</>
                )}
              </button>
            </div>
          </div>

          {/* Round indicator */}
          {activeSession.currentRound > 0 && (
            <div className="text-xs text-slate-500">
              Round {activeSession.currentRound} of {activeSession.maxRounds}
            </div>
          )}

          {ideas.length === 0 ? (
            <div className="text-center py-16 text-slate-500">
              <Brain size={40} className="mx-auto mb-3 opacity-30" />
              <p>No ideas yet. Add yours or run an AI brainwriting round.</p>
            </div>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-2">
              {ideas.map((idea) => (
                <IdeaCard key={idea.id} idea={idea} phase={phase} existingGroups={existingGroups} allIdeas={activeSession.ideas} />
              ))}
            </div>
          )}
        </>
      )}

      {/* ─── Cluster Phase ─── */}
      {phase === 'cluster' && (
        <>
          <div className="flex gap-2">
            <button onClick={autoCluster} disabled={isGenerating}
              className="btn-primary flex items-center gap-1.5">
              {isGenerating ? (
                <><span className="w-3 h-3 border-2 border-white/30 border-t-white rounded-full animate-spin" />Clustering...</>
              ) : (
                <><Layers size={14} />AI Auto-Cluster</>
              )}
            </button>
          </div>

          <div className="space-y-6">
            {Object.entries(grouped)
              .sort(([, a], [, b]) => b.length - a.length)
              .map(([label, groupIdeas]) => (
              <div key={label}>
                <div className="flex items-center gap-2 mb-2">
                  <Tag size={12} className="text-indigo-400" />
                  <span className="text-sm font-medium text-indigo-400">{label}</span>
                  <div className="flex-1 h-px bg-slate-800" />
                  <span className="text-xs text-slate-600">{groupIdeas.length} ideas</span>
                </div>
                <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-2">
                  {groupIdeas.map((idea) => (
                    <IdeaCard key={idea.id} idea={idea} phase={phase}
                      onGroup={(label) => groupIdea(idea.id, label)}
                      existingGroups={existingGroups}
                      allIdeas={activeSession.ideas} />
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
                      onGroup={(label) => groupIdea(idea.id, label)}
                      existingGroups={existingGroups}
                      allIdeas={activeSession.ideas} />
                  ))}
                </div>
              </div>
            )}
          </div>

          {ideas.length === 0 && (
            <div className="text-center py-16 text-slate-500">
              <Layers size={40} className="mx-auto mb-3 opacity-30" />
              <p>No ideas to cluster. Go back and add some ideas first.</p>
            </div>
          )}
        </>
      )}

      {/* ─── Critique Phase ─── */}
      {phase === 'critique' && (
        <>
          <div className="flex items-center gap-3">
            <button onClick={critiqueIdeas} disabled={isGenerating}
              className="btn-primary flex items-center gap-1.5">
              {isGenerating ? (
                <><span className="w-3 h-3 border-2 border-white/30 border-t-white rounded-full animate-spin" />Critiquing...</>
              ) : (
                <><HelpCircle size={14} />Run Devil's Advocate</>
              )}
            </button>
            <span className="text-xs text-slate-500">Opus challenges each idea — kills weak ones, defends strong ones</span>
          </div>

          {/* Show ideas grouped by cluster with critique flags */}
          <div className="space-y-6">
            {Object.entries(grouped)
              .sort(([, a], [, b]) => b.length - a.length)
              .map(([label, groupIdeas]) => {
                const killed = groupIdeas.filter((i) => i.critiqueFlag === 'kill').length
                const challenged = groupIdeas.filter((i) => i.critiqueFlag === 'challenge').length
                const defended = groupIdeas.filter((i) => i.critiqueFlag === 'defend').length
                return (
                  <div key={label}>
                    <div className="flex items-center gap-2 mb-2">
                      <Tag size={12} className="text-indigo-400" />
                      <span className="text-sm font-medium text-indigo-400">{label}</span>
                      <div className="flex-1 h-px bg-slate-800" />
                      <div className="flex gap-2 text-[10px]">
                        {defended > 0 && <span className="text-emerald-400">{defended} defended</span>}
                        {challenged > 0 && <span className="text-yellow-400">{challenged} challenged</span>}
                        {killed > 0 && <span className="text-red-400">{killed} killed</span>}
                        <span className="text-slate-600">{groupIdeas.length} total</span>
                      </div>
                    </div>
                    <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-2">
                      {groupIdeas.map((idea) => (
                        <IdeaCard key={idea.id} idea={idea} phase={phase}
                          existingGroups={existingGroups}
                          allIdeas={activeSession.ideas} />
                      ))}
                    </div>
                  </div>
                )
              })}

            {ungrouped.length > 0 && (
              <div>
                <div className="flex items-center gap-2 mb-2">
                  <span className="text-sm font-medium text-slate-500">Ungrouped</span>
                  <div className="flex-1 h-px bg-slate-800" />
                </div>
                <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-2">
                  {ungrouped.map((idea) => (
                    <IdeaCard key={idea.id} idea={idea} phase={phase}
                      existingGroups={existingGroups}
                      allIdeas={activeSession.ideas} />
                  ))}
                </div>
              </div>
            )}
          </div>

          {/* Summary stats if critique has been run */}
          {ideas.some((i) => i.critiqueFlag) && (
            <div className="card bg-slate-800/50 border-slate-700">
              <h3 className="text-sm font-medium text-slate-300 mb-2">Critique Summary</h3>
              <div className="grid grid-cols-3 gap-4 text-center">
                <div>
                  <p className="text-lg font-bold text-emerald-400">{ideas.filter((i) => i.critiqueFlag === 'defend').length}</p>
                  <p className="text-[10px] text-slate-500">Defended</p>
                </div>
                <div>
                  <p className="text-lg font-bold text-yellow-400">{ideas.filter((i) => i.critiqueFlag === 'challenge').length}</p>
                  <p className="text-[10px] text-slate-500">Challenged</p>
                </div>
                <div>
                  <p className="text-lg font-bold text-red-400">{ideas.filter((i) => i.critiqueFlag === 'kill').length}</p>
                  <p className="text-[10px] text-slate-500">Killed</p>
                </div>
              </div>
            </div>
          )}
        </>
      )}

      {/* ─── Evaluate Phase ─── */}
      {phase === 'evaluate' && (
        <>
          <div className="flex gap-2">
            <button onClick={aiEvaluate} disabled={isGenerating}
              className="btn-primary flex items-center gap-1.5">
              {isGenerating ? (
                <><span className="w-3 h-3 border-2 border-white/30 border-t-white rounded-full animate-spin" />Evaluating...</>
              ) : (
                <><BarChart3 size={14} />AI Evaluate</>
              )}
            </button>
            <div className="flex items-center gap-2 text-xs text-slate-500">
              <span>Score each idea on Impact, Feasibility, and Novelty (0-10)</span>
            </div>
          </div>

          {sortedIdeas.length === 0 ? (
            <div className="text-center py-16 text-slate-500">
              <BarChart3 size={40} className="mx-auto mb-3 opacity-30" />
              <p>No ideas to evaluate.</p>
            </div>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
              {sortedIdeas.map((idea) => (
                <IdeaCard key={idea.id} idea={idea} phase={phase}
                  onEvaluate={(scores) => evaluateIdeaAction(idea.id, scores)}
                  existingGroups={existingGroups}
                  allIdeas={activeSession.ideas} />
              ))}
            </div>
          )}
        </>
      )}

      {/* ─── Synthesize Phase ─── */}
      {phase === 'synthesize' && (
        <>
          <div className="flex gap-2">
            <button onClick={synthesizeAction} disabled={isGenerating}
              className="btn-primary flex items-center gap-1.5">
              {isGenerating ? (
                <><span className="w-3 h-3 border-2 border-white/30 border-t-white rounded-full animate-spin" />Synthesizing...</>
              ) : (
                <><FileText size={14} />Generate Proposals</>
              )}
            </button>
            {combinedIdeas.length > 0 && (
              <button onClick={handleConvert} disabled={isGenerating || selectedIds.size === 0}
                className="btn-secondary flex items-center gap-1.5 disabled:opacity-40">
                <ArrowRightCircle size={14} />
                Convert to Tasks{selectedIds.size > 0 && ` (${selectedIds.size})`}
              </button>
            )}
          </div>

          {/* Convert success banner */}
          {convertResult && (
            <div className="p-3 rounded-lg border border-emerald-500/30 bg-emerald-500/10 flex items-center justify-between">
              <span className="text-sm text-emerald-400">
                Created {convertResult.created} task{convertResult.created !== 1 ? 's' : ''}: {convertResult.tasks.map((t) => t.title).join(', ')}
              </span>
              <button onClick={() => setConvertResult(null)} className="text-xs text-slate-500 hover:text-slate-300">Dismiss</button>
            </div>
          )}

          {/* Synthesized proposals */}
          {combinedIdeas.length > 0 && (
            <div className="space-y-4">
              <div className="flex items-center gap-2 mb-2">
                <FileText size={14} className="text-blue-400" />
                <span className="text-sm font-medium text-blue-400">Proposals</span>
                <div className="flex-1 h-px bg-slate-800" />
                {combinedIdeas.length > 1 && (
                  <button onClick={() => {
                    if (selectedIds.size === combinedIdeas.length) setSelectedIds(new Set())
                    else setSelectedIds(new Set(combinedIdeas.map((i) => i.id)))
                  }} className="text-[10px] text-slate-500 hover:text-slate-300">
                    {selectedIds.size === combinedIdeas.length ? 'Deselect all' : 'Select all'}
                  </button>
                )}
              </div>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {combinedIdeas.map((proposal) => {
                  const proposalScore = combinedScore(proposal)
                  const isSelected = selectedIds.has(proposal.id)
                  return (
                    <div key={proposal.id}
                      onClick={() => toggleSelect(proposal.id)}
                      className={`p-5 rounded-lg border cursor-pointer transition-colors ${
                        isSelected ? 'border-emerald-500/50 bg-emerald-500/5' : 'border-blue-500/30 bg-blue-500/5 hover:border-blue-500/50'
                      }`}>
                      <div className="flex items-start gap-2">
                        {isSelected ? <CheckSquare size={16} className="text-emerald-400 shrink-0 mt-0.5" /> : <Square size={16} className="text-slate-600 shrink-0 mt-0.5" />}
                        <p className="text-sm text-slate-200 leading-relaxed">{proposal.content}</p>
                      </div>
                      {proposalScore !== null && (
                        <div className={`mt-3 flex items-center gap-2 text-xs px-2 py-1 rounded ${scoreBgColor(proposalScore)}`}>
                          <Star size={10} className={scoreColor(proposalScore)} />
                          <span className={scoreColor(proposalScore)}>Score: {proposalScore.toFixed(1)}</span>
                        </div>
                      )}
                      {proposal.parentIdeaId && (
                        <div className="mt-2 text-[10px] text-slate-500 flex items-center gap-1">
                          <Link2 size={9} />
                          <span>Based on top-scoring ideas</span>
                        </div>
                      )}
                    </div>
                  )
                })}
              </div>
            </div>
          )}

          {/* Source ideas (collapsed) */}
          {ideas.length > 0 && (
            <div className="mt-6">
              <div className="flex items-center gap-2 mb-2">
                <span className="text-sm font-medium text-slate-500">Source Ideas ({ideas.length})</span>
                <div className="flex-1 h-px bg-slate-800" />
              </div>
              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-2">
                {[...ideas]
                  .sort((a, b) => (combinedScore(b) ?? -1) - (combinedScore(a) ?? -1))
                  .map((idea) => (
                  <IdeaCard key={idea.id} idea={idea} phase={phase}
                    existingGroups={existingGroups}
                    allIdeas={activeSession.ideas} />
                ))}
              </div>
            </div>
          )}

          {combinedIdeas.length === 0 && ideas.length === 0 && (
            <div className="text-center py-16 text-slate-500">
              <FileText size={40} className="mx-auto mb-3 opacity-30" />
              <p>No ideas or proposals yet.</p>
            </div>
          )}
        </>
      )}

      {/* ─── Done Phase ─── */}
      {phase === 'done' && (
        <div className="space-y-6">
          {/* Summary stats */}
          <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
            <div className="card text-center">
              <p className="text-2xl font-bold text-slate-100">{ideas.length}</p>
              <p className="text-xs text-slate-500 mt-1">Ideas Generated</p>
            </div>
            <div className="card text-center">
              <p className="text-2xl font-bold text-slate-100">{combinedIdeas.length}</p>
              <p className="text-xs text-slate-500 mt-1">Proposals</p>
            </div>
            <div className="card text-center">
              <p className="text-2xl font-bold text-slate-100">{existingGroups.length}</p>
              <p className="text-xs text-slate-500 mt-1">Clusters</p>
            </div>
            <div className="card text-center">
              <p className="text-2xl font-bold text-slate-100">{activeSession.currentRound}</p>
              <p className="text-xs text-slate-500 mt-1">Rounds</p>
            </div>
          </div>

          {/* Convert button + success banner */}
          {(combinedIdeas.length > 0 || ideas.length > 0) && (
            <div className="flex items-center gap-2">
              <button onClick={handleConvert} disabled={isGenerating || selectedIds.size === 0}
                className="btn-primary flex items-center gap-1.5 disabled:opacity-40">
                <ArrowRightCircle size={14} />
                Convert to Tasks{selectedIds.size > 0 && ` (${selectedIds.size})`}
              </button>
            </div>
          )}

          {convertResult && (
            <div className="p-3 rounded-lg border border-emerald-500/30 bg-emerald-500/10 flex items-center justify-between">
              <span className="text-sm text-emerald-400">
                Created {convertResult.created} task{convertResult.created !== 1 ? 's' : ''}: {convertResult.tasks.map((t) => t.title).join(', ')}
              </span>
              <button onClick={() => setConvertResult(null)} className="text-xs text-slate-500 hover:text-slate-300">Dismiss</button>
            </div>
          )}

          {/* Top proposals */}
          {combinedIdeas.length > 0 && (
            <div>
              <div className="flex items-center gap-2 mb-3">
                <FileText size={14} className="text-blue-400" />
                <span className="text-sm font-medium text-blue-400">Final Proposals</span>
                <div className="flex-1 h-px bg-slate-800" />
                {combinedIdeas.length > 1 && (
                  <button onClick={() => {
                    if (selectedIds.size === combinedIdeas.length) setSelectedIds(new Set())
                    else setSelectedIds(new Set(combinedIdeas.map((i) => i.id)))
                  }} className="text-[10px] text-slate-500 hover:text-slate-300">
                    {selectedIds.size === combinedIdeas.length ? 'Deselect all' : 'Select all'}
                  </button>
                )}
              </div>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {combinedIdeas
                  .sort((a, b) => (combinedScore(b) ?? -1) - (combinedScore(a) ?? -1))
                  .map((proposal) => {
                    const proposalScore = combinedScore(proposal)
                    const isSelected = selectedIds.has(proposal.id)
                    return (
                      <div key={proposal.id}
                        onClick={() => toggleSelect(proposal.id)}
                        className={`p-5 rounded-lg border cursor-pointer transition-colors ${
                          isSelected ? 'border-emerald-500/50 bg-emerald-500/5' : 'border-blue-500/30 bg-blue-500/5 hover:border-blue-500/50'
                        }`}>
                        <div className="flex items-start gap-2">
                          {isSelected ? <CheckSquare size={16} className="text-emerald-400 shrink-0 mt-0.5" /> : <Square size={16} className="text-slate-600 shrink-0 mt-0.5" />}
                          <p className="text-sm text-slate-200 leading-relaxed">{proposal.content}</p>
                        </div>
                        {proposalScore !== null && (
                          <div className={`mt-3 flex items-center gap-2 text-xs px-2 py-1 rounded ${scoreBgColor(proposalScore)}`}>
                            <Star size={10} className={scoreColor(proposalScore)} />
                            <span className={scoreColor(proposalScore)}>Score: {proposalScore.toFixed(1)}</span>
                          </div>
                        )}
                      </div>
                    )
                  })}
              </div>
            </div>
          )}

          {/* All ideas (selectable for conversion) */}
          {ideas.length > 0 && (
            <div>
              <div className="flex items-center gap-2 mb-3">
                <Lightbulb size={14} className="text-amber-400" />
                <span className="text-sm font-medium text-amber-400">Ideas ({ideas.length})</span>
                <div className="flex-1 h-px bg-slate-800" />
                <button onClick={() => {
                  const allIds = ideas.map((i) => i.id)
                  if (allIds.every((id) => selectedIds.has(id))) setSelectedIds(new Set())
                  else setSelectedIds(new Set([...selectedIds, ...allIds]))
                }} className="text-[10px] text-slate-500 hover:text-slate-300">
                  {ideas.every((i) => selectedIds.has(i.id)) ? 'Deselect all' : 'Select all ideas'}
                </button>
              </div>
              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-2">
                {[...ideas]
                  .sort((a, b) => (combinedScore(b) ?? -1) - (combinedScore(a) ?? -1))
                  .map((idea) => {
                    const isSelected = selectedIds.has(idea.id)
                    return (
                      <div key={idea.id}
                        onClick={() => toggleSelect(idea.id)}
                        className={`p-3 rounded-lg border cursor-pointer transition-colors ${
                          isSelected ? 'border-emerald-500/40 bg-emerald-500/5' : 'border-slate-800 bg-slate-800/30 hover:border-slate-700'
                        }`}>
                        <div className="flex items-start gap-2">
                          {isSelected ? <CheckSquare size={14} className="text-emerald-400 shrink-0 mt-0.5" /> : <Square size={14} className="text-slate-600 shrink-0 mt-0.5" />}
                          <p className="text-xs text-slate-300 flex-1">{idea.content}</p>
                        </div>
                        {idea.groupLabel && (
                          <div className="mt-1.5 ml-6 text-[10px] text-indigo-400">{idea.groupLabel}</div>
                        )}
                        {idea.critiqueFlag && (
                          <div className={`mt-1 ml-6 text-[10px] ${
                            idea.critiqueFlag === 'kill' ? 'text-red-400' : idea.critiqueFlag === 'challenge' ? 'text-yellow-400' : 'text-emerald-400'
                          }`}>{idea.critiqueFlag}: {idea.critiqueReason?.slice(0, 60)}</div>
                        )}
                      </div>
                    )
                  })}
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
    <div className="p-4 md:p-6 space-y-6 animate-fade-in">
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-3">
        <div className="pl-10 md:pl-0">
          <h1 className="text-xl md:text-2xl font-bold text-slate-100">Brainstorm</h1>
          <p className="text-sm text-slate-400 mt-0.5">Frame &rarr; Diverge &rarr; Cluster &rarr; Evaluate &rarr; Synthesize</p>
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
