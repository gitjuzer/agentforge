import { useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import { Milestone, CalendarDays, Target, ChevronRight } from 'lucide-react'
import { useTaskStore } from '@/stores/taskStore'
import { useSprintStore } from '@/stores/sprintStore'

const STATUS_STYLES: Record<string, string> = {
  planning:  'badge-slate',
  active:    'badge-blue',
  review:    'badge-purple',
  completed: 'badge-green',
  done:      'badge-green',
}

export function SprintsPage() {
  const navigate = useNavigate()
  const tasks = useTaskStore((s) => s.tasks)
  const fetchTasks = useTaskStore((s) => s.fetchTasks)
  const sprints = useSprintStore((s) => s.sprints)
  const isLoading = useSprintStore((s) => s.isLoading)
  const error = useSprintStore((s) => s.error)
  const fetchSprints = useSprintStore((s) => s.fetchSprints)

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
        <button className="btn-primary gap-2">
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
                <button className="btn-ghost gap-1 text-xs" onClick={() => navigate('/tasks')}>
                  View Board <ChevronRight size={12} />
                </button>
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
    </div>
  )
}
