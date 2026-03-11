import { useEffect } from 'react'
import {
  CheckCircle2,
  Clock,
  AlertCircle,
  TrendingUp,
  Cpu,
  Zap,
  BarChart2,
  Activity,
  ArrowUpRight,
} from 'lucide-react'
import { useTaskStore } from '@/stores/taskStore'
import { useSprintStore } from '@/stores/sprintStore'
import type { TaskStatus } from '@/types'

// ─── Sub-components ───────────────────────────────────────────────────────────

function StatCard({
  label,
  value,
  sub,
  icon: Icon,
  trend,
  color = 'text-blue-400',
}: {
  label: string
  value: string | number
  sub?: string
  icon: React.ComponentType<{ size?: number | string; className?: string }>
  trend?: { value: string; up: boolean }
  color?: string
}) {
  return (
    <div className="card flex items-start gap-4">
      <div className={`p-2.5 rounded-lg bg-slate-700/60 ${color}`}>
        <Icon size={18} />
      </div>
      <div className="flex-1 min-w-0">
        <p className="stat-label">{label}</p>
        <p className="stat-value mt-0.5">{value}</p>
        {sub && <p className="text-xs text-slate-500 mt-0.5">{sub}</p>}
      </div>
      {trend && (
        <div className={`flex items-center gap-0.5 text-xs font-medium ${trend.up ? 'text-emerald-400' : 'text-red-400'}`}>
          <ArrowUpRight size={14} />
          {trend.value}
        </div>
      )}
    </div>
  )
}

// ─── Page ─────────────────────────────────────────────────────────────────────

export function Dashboard() {
  const tasks = useTaskStore((s) => s.tasks)
  const isLoading = useTaskStore((s) => s.isLoading)
  const error = useTaskStore((s) => s.error)
  const fetchTasks = useTaskStore((s) => s.fetchTasks)
  const sprints = useSprintStore((s) => s.sprints)
  const fetchSprints = useSprintStore((s) => s.fetchSprints)

  useEffect(() => {
    fetchTasks()
    fetchSprints()
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  const byStatus = (status: TaskStatus) => tasks.filter((t) => t.status === status).length

  // Find the active sprint (or fall back to the first one)
  const activeSprint = sprints.find((s) => s.status === 'active') ?? sprints[0]

  // Sprint tasks — only for the active sprint
  const sprintTasks = activeSprint
    ? tasks.filter((t) => t.sprintId === activeSprint.id)
    : []
  const sprintDone = sprintTasks.filter((t) => t.status === 'done').length
  const sprintPct = sprintTasks.length > 0 ? Math.round((sprintDone / sprintTasks.length) * 100) : 0
  const sprintPoints = sprintTasks.reduce((s, t) => s + (t.storyPoints ?? 0), 0)

  // Total done across all sprints
  const totalDone = byStatus('done')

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
      {/* Page header */}
      <div className="flex items-center justify-between">
        <div className="pl-10 md:pl-0">
          <h1 className="text-xl md:text-2xl font-bold text-slate-100">Dashboard</h1>
          <p className="text-sm text-slate-400 mt-0.5">
            Overview{activeSprint ? ` · ${activeSprint.name}` : ''}
          </p>
        </div>
        {activeSprint && (
          <div className="flex items-center gap-2 text-xs bg-emerald-500/10 text-emerald-400 border border-emerald-500/20 px-3 py-1.5 rounded-full">
            <span className="w-1.5 h-1.5 rounded-full bg-emerald-500 animate-pulse" />
            Sprint Active
          </div>
        )}
      </div>

      {/* Stat cards */}
      <div className="grid grid-cols-2 xl:grid-cols-4 gap-4">
        <StatCard
          label="Tasks In Progress"
          value={byStatus('in_progress')}
          sub={`${byStatus('review')} in review`}
          icon={Clock}
          color="text-yellow-400"
        />
        <StatCard
          label="Completed"
          value={totalDone}
          sub={`of ${tasks.length} total tasks`}
          icon={CheckCircle2}
          color="text-emerald-400"
          trend={{ value: `${tasks.length > 0 ? Math.round((totalDone / tasks.length) * 100) : 0}%`, up: true }}
        />
        <StatCard
          label="Todo"
          value={byStatus('todo')}
          sub="ready to start"
          icon={AlertCircle}
          color="text-blue-400"
        />
        <StatCard
          label="Total Tasks"
          value={tasks.length}
          sub={`${sprints.length} sprints`}
          icon={TrendingUp}
          color="text-slate-400"
        />
      </div>

      {/* Sprint progress + Task stats */}
      <div className="grid grid-cols-1 xl:grid-cols-2 gap-4">
        {/* Active sprint summary */}
        {activeSprint ? (
          <div className="card space-y-4">
            <div className="flex items-center justify-between">
              <h2 className="section-title flex items-center gap-2">
                <Zap size={16} className="text-blue-400" />
                {activeSprint.name}
              </h2>
              <span className="badge-blue">{activeSprint.status}</span>
            </div>

            <div>
              <div className="flex justify-between text-xs text-slate-400 mb-1.5">
                <span>{sprintDone} of {sprintTasks.length} tasks done</span>
                <span>{sprintPct}% complete</span>
              </div>
              <div className="h-2.5 bg-slate-700 rounded-full overflow-hidden">
                <div
                  className="h-full bg-gradient-to-r from-blue-600 to-blue-400 rounded-full transition-all duration-700"
                  style={{ width: `${sprintPct}%` }}
                />
              </div>
            </div>

            <div className="grid grid-cols-5 gap-2 pt-1">
              {(['backlog','todo','in_progress','review','done'] as TaskStatus[]).map((status) => {
                const count = sprintTasks.filter((t) => t.status === status).length
                return (
                  <div key={status} className="text-center p-2 rounded-lg bg-slate-700/50">
                    <p className="text-lg font-bold text-slate-200">{count}</p>
                    <p className="text-[10px] text-slate-500 capitalize mt-0.5">
                      {status.replace('_', ' ')}
                    </p>
                  </div>
                )
              })}
            </div>

            <div className="divider pt-2">
              <div className="flex items-center justify-between text-xs text-slate-500">
                {activeSprint.startDate && activeSprint.endDate && (
                  <span>{activeSprint.startDate.slice(0, 10)} → {activeSprint.endDate.slice(0, 10)}</span>
                )}
                <span>{sprintPoints} story points</span>
              </div>
            </div>
          </div>
        ) : (
          <div className="card flex items-center justify-center py-12">
            <p className="text-slate-500">No active sprint</p>
          </div>
        )}

        {/* All sprints overview */}
        <div className="card space-y-4">
          <h2 className="section-title flex items-center gap-2">
            <Cpu size={16} className="text-purple-400" />
            Sprint Overview
          </h2>

          <div className="space-y-3">
            {sprints.map((sprint) => {
              const sTasks = tasks.filter((t) => t.sprintId === sprint.id)
              const sDone = sTasks.filter((t) => t.status === 'done').length
              const sPct = sTasks.length > 0 ? Math.round((sDone / sTasks.length) * 100) : 0
              const sPoints = sTasks.reduce((sum, t) => sum + (t.storyPoints ?? 0), 0)
              const statusColor = sprint.status === 'completed' ? 'bg-emerald-500'
                : sprint.status === 'active' ? 'bg-blue-500'
                : 'bg-slate-500'

              return (
                <div key={sprint.id}>
                  <div className="flex justify-between text-xs mb-1.5">
                    <span className="font-medium text-slate-300">{sprint.name}</span>
                    <span className="text-slate-500">
                      {sDone}/{sTasks.length} tasks · {sPoints} pts
                    </span>
                  </div>
                  <div className="h-2 bg-slate-700 rounded-full overflow-hidden">
                    <div
                      className={`h-full ${statusColor} rounded-full transition-all duration-700`}
                      style={{ width: `${sPct}%` }}
                    />
                  </div>
                </div>
              )
            })}
          </div>

          {sprints.length === 0 && (
            <p className="text-sm text-slate-500 text-center py-4">No sprints yet</p>
          )}
        </div>
      </div>

      {/* Task status breakdown + Recent activity */}
      <div className="grid grid-cols-1 xl:grid-cols-3 gap-4">
        {/* Task stats */}
        <div className="card space-y-3">
          <h2 className="section-title flex items-center gap-2">
            <BarChart2 size={16} className="text-blue-400" />
            Task Stats
          </h2>
          {(
            [
              { status: 'backlog'    as TaskStatus, label: 'Backlog',     color: 'bg-slate-500' },
              { status: 'todo'       as TaskStatus, label: 'Todo',        color: 'bg-blue-500' },
              { status: 'in_progress'as TaskStatus, label: 'In Progress', color: 'bg-yellow-500' },
              { status: 'review'     as TaskStatus, label: 'Review',      color: 'bg-purple-500' },
              { status: 'done'       as TaskStatus, label: 'Done',        color: 'bg-emerald-500' },
            ] as const
          ).map(({ status, label, color }) => {
            const count = byStatus(status)
            const pct = tasks.length > 0 ? Math.round((count / tasks.length) * 100) : 0
            return (
              <div key={status} className="flex items-center gap-3">
                <span className={`w-2 h-2 rounded-full ${color} shrink-0`} />
                <span className="text-sm text-slate-400 flex-1">{label}</span>
                <span className="text-sm font-medium text-slate-300 w-4 text-right">{count}</span>
                <div className="w-20 h-1.5 bg-slate-700 rounded-full overflow-hidden">
                  <div className={`h-full ${color} rounded-full`} style={{ width: `${pct}%` }} />
                </div>
                <span className="text-xs text-slate-600 w-8 text-right">{pct}%</span>
              </div>
            )
          })}
        </div>

        {/* Recent activity feed */}
        <div className="card xl:col-span-2 space-y-3">
          <h2 className="section-title flex items-center gap-2">
            <Activity size={16} className="text-blue-400" />
            Recent Activity
          </h2>
          {(() => {
            const recentTasks = [...tasks]
              .sort((a, b) => new Date(b.updatedAt).getTime() - new Date(a.updatedAt).getTime())
              .slice(0, 7)

            const relTime = (iso: string) => {
              const diff = Date.now() - new Date(iso).getTime()
              const mins = Math.floor(diff / 60_000)
              if (mins < 1)   return 'just now'
              if (mins < 60)  return `${mins}m ago`
              const hrs = Math.floor(diff / 3_600_000)
              if (hrs < 24)   return `${hrs}h ago`
              const days = Math.floor(diff / 86_400_000)
              return `${days}d ago`
            }

            const STATUS_BADGE: Record<TaskStatus, string> = {
              backlog:     'badge-slate',
              todo:        'badge-blue',
              in_progress: 'badge-yellow',
              review:      'badge-purple',
              done:        'badge-green',
            }

            const STATUS_LABEL: Record<TaskStatus, string> = {
              backlog:     'Backlog',
              todo:        'Todo',
              in_progress: 'In Progress',
              review:      'Review',
              done:        'Done',
            }

            if (recentTasks.length === 0) {
              return (
                <div className="flex items-center justify-center py-8">
                  <p className="text-sm text-slate-500">No tasks yet</p>
                </div>
              )
            }

            return (
              <div className="space-y-1">
                {recentTasks.map((t) => (
                  <div key={t.id} className="flex items-center gap-3 py-2 border-b border-slate-700/40 last:border-0">
                    <span className={STATUS_BADGE[t.status]}>{STATUS_LABEL[t.status]}</span>
                    <span className="text-sm text-slate-300 flex-1 truncate">{t.title}</span>
                    <span className="text-xs text-slate-500 shrink-0">{relTime(t.updatedAt)}</span>
                  </div>
                ))}
              </div>
            )
          })()}
        </div>
      </div>
    </div>
  )
}
