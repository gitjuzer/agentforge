import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Milestone, CalendarDays, Target, ChevronRight, X, Play, CheckCircle, Pencil, Trash2 } from 'lucide-react'
import { useTaskStore } from '@/stores/taskStore'
import { useSprintStore } from '@/stores/sprintStore'
import type { Sprint } from '@/utils/api'

const STATUS_STYLES: Record<string, string> = {
  planning:  'badge-slate',
  active:    'badge-blue',
  review:    'badge-purple',
  completed: 'badge-green',
  done:      'badge-green',
}

// ─── Edit Sprint Modal ────────────────────────────────────────────────────────

function EditSprintModal({ sprint, onClose }: { sprint: Sprint; onClose: () => void }) {
  const updateSprint = useSprintStore((s) => s.updateSprint)
  const [name, setName] = useState(sprint.name)
  const [goal, setGoal] = useState(sprint.goal ?? '')
  const [startDate, setStartDate] = useState(sprint.startDate ?? '')
  const [endDate, setEndDate] = useState(sprint.endDate ?? '')
  const [saving, setSaving] = useState(false)

  const handleSave = async () => {
    if (!name.trim()) return
    setSaving(true)
    await updateSprint(sprint.id, {
      name: name.trim(),
      description: goal.trim() || undefined,
      startDate: startDate || undefined,
      endDate: endDate || undefined,
    })
    setSaving(false)
    onClose()
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm animate-fade-in">
      <div className="bg-slate-800 border border-slate-700 rounded-2xl p-6 w-full max-w-md shadow-2xl">
        <div className="flex items-center justify-between mb-5">
          <h2 className="text-base font-semibold text-slate-100">Edit Sprint</h2>
          <button onClick={onClose} className="btn-ghost p-1.5"><X size={16} /></button>
        </div>

        <div className="space-y-4">
          <div>
            <label className="block text-xs font-medium text-slate-400 mb-1.5">Sprint Name</label>
            <input
              autoFocus
              className="input-field"
              placeholder="e.g. Sprint 4"
              value={name}
              onChange={(e) => setName(e.target.value)}
              onKeyDown={(e) => e.key === 'Enter' && handleSave()}
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-400 mb-1.5">Goal</label>
            <input
              className="input-field"
              placeholder="What is the sprint goal?"
              value={goal}
              onChange={(e) => setGoal(e.target.value)}
            />
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-medium text-slate-400 mb-1.5">Start Date</label>
              <input
                type="date"
                className="input-field text-xs"
                value={startDate}
                onChange={(e) => setStartDate(e.target.value)}
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-400 mb-1.5">End Date</label>
              <input
                type="date"
                className="input-field text-xs"
                value={endDate}
                onChange={(e) => setEndDate(e.target.value)}
              />
            </div>
          </div>
        </div>

        <div className="flex gap-2 mt-6">
          <button onClick={handleSave} disabled={saving} className="btn-primary flex-1">
            {saving ? 'Saving...' : 'Save Changes'}
          </button>
          <button onClick={onClose} className="btn-secondary">Cancel</button>
        </div>
      </div>
    </div>
  )
}

// ─── Create Sprint Modal ──────────────────────────────────────────────────────

function CreateSprintModal({ onClose }: { onClose: () => void }) {
  const createSprint = useSprintStore((s) => s.createSprint)
  const [name, setName] = useState('')
  const [goal, setGoal] = useState('')
  const [startDate, setStartDate] = useState('')
  const [endDate, setEndDate] = useState('')
  const [saving, setSaving] = useState(false)

  const handleSave = async () => {
    if (!name.trim()) return
    setSaving(true)
    await createSprint({
      name: name.trim(),
      description: goal.trim() || undefined,
      startDate: startDate || undefined,
      endDate: endDate || undefined,
    })
    setSaving(false)
    onClose()
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm animate-fade-in">
      <div className="bg-slate-800 border border-slate-700 rounded-2xl p-6 w-full max-w-md shadow-2xl">
        <div className="flex items-center justify-between mb-5">
          <h2 className="text-base font-semibold text-slate-100">New Sprint</h2>
          <button onClick={onClose} className="btn-ghost p-1.5"><X size={16} /></button>
        </div>

        <div className="space-y-4">
          <div>
            <label className="block text-xs font-medium text-slate-400 mb-1.5">Sprint Name</label>
            <input
              autoFocus
              className="input-field"
              placeholder="e.g. Sprint 4"
              value={name}
              onChange={(e) => setName(e.target.value)}
              onKeyDown={(e) => e.key === 'Enter' && handleSave()}
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-400 mb-1.5">Goal</label>
            <input
              className="input-field"
              placeholder="What is the sprint goal?"
              value={goal}
              onChange={(e) => setGoal(e.target.value)}
            />
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-medium text-slate-400 mb-1.5">Start Date</label>
              <input
                type="date"
                className="input-field text-xs"
                value={startDate}
                onChange={(e) => setStartDate(e.target.value)}
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-400 mb-1.5">End Date</label>
              <input
                type="date"
                className="input-field text-xs"
                value={endDate}
                onChange={(e) => setEndDate(e.target.value)}
              />
            </div>
          </div>
        </div>

        <div className="flex gap-2 mt-6">
          <button onClick={handleSave} disabled={saving} className="btn-primary flex-1">
            {saving ? 'Creating...' : 'Create Sprint'}
          </button>
          <button onClick={onClose} className="btn-secondary">Cancel</button>
        </div>
      </div>
    </div>
  )
}

// ─── Page ─────────────────────────────────────────────────────────────────────

export function SprintsPage() {
  const navigate = useNavigate()
  const tasks = useTaskStore((s) => s.tasks)
  const fetchTasks = useTaskStore((s) => s.fetchTasks)
  const sprints = useSprintStore((s) => s.sprints)
  const isLoading = useSprintStore((s) => s.isLoading)
  const error = useSprintStore((s) => s.error)
  const fetchSprints = useSprintStore((s) => s.fetchSprints)
  const startSprintAction = useSprintStore((s) => s.startSprint)
  const completeSprintAction = useSprintStore((s) => s.completeSprint)
  const deleteSprintAction = useSprintStore((s) => s.deleteSprint)

  const [showCreate, setShowCreate] = useState(false)
  const [editingSprint, setEditingSprint] = useState<Sprint | null>(null)
  const [deletingId, setDeletingId] = useState<string | null>(null)
  const [confirmDeleteId, setConfirmDeleteId] = useState<string | null>(null)

  const handleDelete = async (id: string) => {
    setDeletingId(id)
    await deleteSprintAction(id)
    setDeletingId(null)
    setConfirmDeleteId(null)
  }

  useEffect(() => {
    fetchSprints()
    fetchTasks()
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  if (isLoading) {
    return (
      <div className="p-6 flex items-center justify-center h-full">
        <p className="text-slate-400">Loading...</p>
      </div>
    )
  }

  if (error) {
    return (
      <div className="p-6 flex items-center justify-center h-full">
        <p className="text-red-400">Error: {error}</p>
      </div>
    )
  }

  return (
    <div className="p-4 md:p-6 space-y-6 animate-fade-in">
      <div className="flex items-center justify-between">
        <div className="pl-10 md:pl-0">
          <h1 className="text-xl md:text-2xl font-bold text-slate-100">Sprints</h1>
          <p className="text-sm text-slate-400 mt-0.5">Roadmap and sprint planning</p>
        </div>
        <button className="btn-primary gap-2" onClick={() => setShowCreate(true)}>
          <Milestone size={15} />
          New Sprint
        </button>
      </div>

      <div className="space-y-4">
        {sprints.map((sprint) => {
          const sprintTasks = tasks.filter((t) => t.sprintId === sprint.id)
          const done = sprintTasks.filter((t) => t.status === 'done').length
          const pct = sprintTasks.length > 0 ? Math.round((done / sprintTasks.length) * 100) : 0
          const totalPoints = sprintTasks.reduce((s, t) => s + t.storyPoints, 0)

          return (
            <div key={sprint.id} className="card space-y-4">
              <div className="flex items-start gap-3">
                <div className="p-2 rounded-lg bg-slate-700/60 text-blue-400 mt-0.5">
                  <Milestone size={16} />
                </div>
                <div className="flex-1 min-w-0">
                  <div className="flex items-center gap-2">
                    <h2 className="text-base font-semibold text-slate-100">{sprint.name}</h2>
                    <span className={STATUS_STYLES[sprint.status] ?? 'badge-slate'}>{sprint.status}</span>
                  </div>
                  {sprint.goal && <p className="text-sm text-slate-400 mt-1">{sprint.goal}</p>}
                </div>
                <div className="flex items-center gap-2">
                  {sprint.status === 'planning' && (
                    <button
                      className="btn-ghost gap-1 text-xs text-blue-400 hover:text-blue-300 hover:bg-blue-500/10"
                      onClick={() => startSprintAction(sprint.id)}
                    >
                      <Play size={12} />
                      Start Sprint
                    </button>
                  )}
                  {sprint.status === 'active' && (
                    <button
                      className="btn-ghost gap-1 text-xs text-emerald-400 hover:text-emerald-300 hover:bg-emerald-500/10"
                      onClick={() => completeSprintAction(sprint.id)}
                    >
                      <CheckCircle size={12} />
                      Complete Sprint
                    </button>
                  )}
                  <button className="btn-ghost gap-1 text-xs" onClick={() => {
                    useTaskStore.getState().setFilters({ sprintId: sprint.id })
                    navigate('/tasks')
                  }}>
                    View Board <ChevronRight size={12} />
                  </button>
                  <button
                    className="btn-ghost p-1.5 text-slate-400 hover:text-slate-200"
                    title="Edit sprint"
                    onClick={() => setEditingSprint(sprint)}
                  >
                    <Pencil size={13} />
                  </button>
                  {confirmDeleteId === sprint.id ? (
                    <div className="flex items-center gap-1">
                      <button
                        className="btn-ghost gap-1 text-xs text-red-400 hover:text-red-300 hover:bg-red-500/10"
                        disabled={deletingId === sprint.id}
                        onClick={() => handleDelete(sprint.id)}
                      >
                        {deletingId === sprint.id ? 'Deleting...' : 'Confirm'}
                      </button>
                      <button
                        className="btn-ghost text-xs text-slate-400"
                        onClick={() => setConfirmDeleteId(null)}
                      >
                        Cancel
                      </button>
                    </div>
                  ) : (
                    <button
                      className="btn-ghost p-1.5 text-slate-400 hover:text-red-400 hover:bg-red-500/10"
                      title="Delete sprint"
                      onClick={() => setConfirmDeleteId(sprint.id)}
                    >
                      <Trash2 size={13} />
                    </button>
                  )}
                </div>
              </div>

              <div className="grid grid-cols-4 gap-3">
                <div className="p-3 rounded-xl bg-slate-700/40 text-center">
                  <p className="text-lg font-bold text-slate-100">{sprintTasks.length}</p>
                  <p className="text-[11px] text-slate-500">Tasks</p>
                </div>
                <div className="p-3 rounded-xl bg-slate-700/40 text-center">
                  <p className="text-lg font-bold text-slate-100">{totalPoints}</p>
                  <p className="text-[11px] text-slate-500">Points</p>
                </div>
                <div className="p-3 rounded-xl bg-slate-700/40 text-center">
                  <p className="text-lg font-bold text-slate-100">{done}</p>
                  <p className="text-[11px] text-slate-500">Done</p>
                </div>
                <div className="p-3 rounded-xl bg-slate-700/40 text-center">
                  <p className="text-lg font-bold text-slate-100">{pct}%</p>
                  <p className="text-[11px] text-slate-500">Complete</p>
                </div>
              </div>

              {sprint.status === 'active' && (
                <div>
                  <div className="flex justify-between text-xs text-slate-500 mb-1.5">
                    <span>{done} of {sprintTasks.length} tasks done</span>
                    <span>{pct}%</span>
                  </div>
                  <div className="h-2 bg-slate-700 rounded-full overflow-hidden">
                    <div
                      className="h-full bg-gradient-to-r from-blue-600 to-blue-400 rounded-full transition-all duration-700"
                      style={{ width: `${pct}%` }}
                    />
                  </div>
                </div>
              )}

              <div className="flex items-center gap-4 text-xs text-slate-500 pt-1">
                <div className="flex items-center gap-1.5">
                  <CalendarDays size={12} />
                  {sprint.startDate || 'TBD'} {sprint.startDate && sprint.endDate ? '→' : ''} {sprint.endDate || ''}
                </div>
                <div className="flex items-center gap-1.5">
                  <Target size={12} />
                  {sprintTasks.length} tasks · {totalPoints} pts
                </div>
              </div>
            </div>
          )
        })}

        {sprints.length === 0 && (
          <div className="card text-center py-12">
            <Milestone size={32} className="text-slate-600 mx-auto mb-3" />
            <p className="text-slate-400">No sprints found</p>
            <p className="text-sm text-slate-600 mt-1">Create your first sprint to get started</p>
          </div>
        )}
      </div>

      {showCreate && <CreateSprintModal onClose={() => setShowCreate(false)} />}
      {editingSprint && <EditSprintModal sprint={editingSprint} onClose={() => setEditingSprint(null)} />}
    </div>
  )
}
