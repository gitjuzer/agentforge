import { useEffect, useState, useCallback } from 'react'
import {
  TrendingUp, Database, AlertTriangle, Loader2,
  CheckCircle2, Clock, Zap, Users, Lightbulb, Activity, Eye, DollarSign,
} from 'lucide-react'
import {
  fetchDashboardMetrics,
  fetchSkillMatrix,
  fetchMemoryStats,
  fetchObservationStats,
  fetchObservationTopics,
  fetchObservations,
  fetchModelMetrics,
  triggerCalibration,
} from '../utils/api'
import type { DashboardMetrics, SkillMatrixEntry, MemoryStats, ObservationStats, AgentObservation, ModelMetricsData, ModelMetricsResponse } from '../utils/api'

// ─── Helpers ─────────────────────────────────────────────────────────────────

function formatCycleTime(hours: number): string {
  if (hours < 1) return `${Math.round(hours * 60)}m`
  if (hours < 24) return `${hours.toFixed(1)}h`
  return `${(hours / 24).toFixed(1)}d`
}

function buildSkillMatrix(entries: SkillMatrixEntry[]): Record<string, Record<string, number>> {
  const matrix: Record<string, Record<string, number>> = {}
  for (const entry of entries) {
    if (!matrix[entry.skillId]) matrix[entry.skillId] = {}
    matrix[entry.skillId][entry.agentId] = entry.proficiency
  }
  return matrix
}

interface MemoryTierDisplay {
  tier: string
  entries: number
  maxEntries: number
  size: string
  color: string
}

function buildMemoryTiers(stats: MemoryStats): MemoryTierDisplay[] {
  const byType = stats.by_type ?? {}
  const colorMap: Record<string, string> = {
    short_term: 'bg-yellow-500', long_term: 'bg-blue-500',
    episodic: 'bg-emerald-500', semantic: 'bg-purple-500',
  }
  const labelMap: Record<string, string> = {
    short_term: 'Short-term', long_term: 'Long-term',
    episodic: 'Episodic', semantic: 'Semantic',
  }
  return Object.entries(byType).map(([type, count]) => ({
    tier: labelMap[type] ?? type,
    entries: count,
    maxEntries: Math.max(count, 50),
    size: `${count} entries`,
    color: colorMap[type] ?? 'bg-slate-500',
  }))
}

// ─── Sub-components ───────────────────────────────────────────────────────────

function HeatCell({ score }: { score: number }) {
  const bg =
    score >= 90 ? 'bg-emerald-500/80 text-emerald-100' :
    score >= 75 ? 'bg-blue-500/70 text-blue-100' :
    score >= 60 ? 'bg-yellow-500/60 text-yellow-100' :
    score >= 40 ? 'bg-orange-500/50 text-orange-100' :
                  'bg-red-500/40 text-red-200'
  return (
    <div className={`flex items-center justify-center text-xs font-semibold h-8 rounded ${bg}`}>
      {score}
    </div>
  )
}

const STATUS_COLORS: Record<string, string> = {
  backlog: 'bg-slate-500',
  todo: 'bg-blue-500',
  in_progress: 'bg-yellow-500',
  review: 'bg-purple-500',
  done: 'bg-emerald-500',
}

const STATUS_LABELS: Record<string, string> = {
  backlog: 'Backlog',
  todo: 'To Do',
  in_progress: 'In Progress',
  review: 'Review',
  done: 'Done',
}

const PRIORITY_COLORS: Record<string, string> = {
  low: 'bg-slate-400',
  medium: 'bg-blue-400',
  high: 'bg-orange-400',
  critical: 'bg-red-500',
}

function HorizontalBar({
  label,
  value,
  total,
  color,
}: {
  label: string
  value: number
  total: number
  color: string
}) {
  const pct = total > 0 ? Math.round((value / total) * 100) : 0
  return (
    <div className="space-y-1">
      <div className="flex items-center justify-between text-xs">
        <span className="text-slate-400 capitalize">{label}</span>
        <span className="font-mono text-slate-300">{value} <span className="text-slate-600">({pct}%)</span></span>
      </div>
      <div className="h-2 bg-slate-700 rounded-full overflow-hidden">
        <div
          className={`h-full rounded-full transition-all duration-700 ${color}`}
          style={{ width: `${pct}%` }}
        />
      </div>
    </div>
  )
}

// ─── Page ─────────────────────────────────────────────────────────────────────

export function Metrics() {
  const [metrics, setMetrics] = useState<DashboardMetrics | null>(null)
  const [skillEntries, setSkillEntries] = useState<SkillMatrixEntry[]>([])
  const [memoryStats, setMemoryStats] = useState<MemoryStats | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [skillsLoading, setSkillsLoading] = useState(true)
  const [memoryLoading, setMemoryLoading] = useState(true)
  const [skillsError, setSkillsError] = useState<string | null>(null)
  const [memoryError, setMemoryError] = useState<string | null>(null)
  const [obsStats, setObsStats] = useState<ObservationStats | null>(null)
  const [modelMetrics, setModelMetrics] = useState<ModelMetricsResponse | null>(null)
  const [obsTopics, setObsTopics] = useState<string[]>([])
  const [selectedTopic, setSelectedTopic] = useState<string>('')
  const [filteredObs, setFilteredObs] = useState<AgentObservation[]>([])
  const [calibrating, setCalibrating] = useState(false)
  const [calibrateStatus, setCalibrateStatus] = useState<'idle' | 'success' | 'error'>('idle')

  const loadMetrics = useCallback(() => {
    fetchDashboardMetrics()
      .then((data) => {
        setMetrics(data)
        setError(null)
      })
      .catch((err) => setError(err instanceof Error ? err.message : 'Failed to load metrics'))
      .finally(() => setLoading(false))
  }, [])

  useEffect(() => {
    loadMetrics()
    const interval = setInterval(loadMetrics, 30_000)
    return () => clearInterval(interval)
  }, [loadMetrics])

  useEffect(() => {
    fetchSkillMatrix()
      .then(setSkillEntries)
      .catch((err) => setSkillsError(err instanceof Error ? err.message : 'Failed'))
      .finally(() => setSkillsLoading(false))
  }, [])

  useEffect(() => {
    fetchMemoryStats()
      .then(setMemoryStats)
      .catch((err) => setMemoryError(err instanceof Error ? err.message : 'Failed'))
      .finally(() => setMemoryLoading(false))
  }, [])

  useEffect(() => {
    fetchObservationStats(24)
      .then(setObsStats)
      .catch(() => { /* endpoint may not exist yet */ })
  }, [])

  useEffect(() => {
    fetchObservationTopics()
      .then(setObsTopics)
      .catch(() => { /* endpoint may not exist yet */ })
  }, [])

  useEffect(() => {
    if (!selectedTopic) {
      setFilteredObs([])
      return
    }
    fetchObservations({ topic: selectedTopic, limit: 20 })
      .then(setFilteredObs)
      .catch(() => setFilteredObs([]))
  }, [selectedTopic])

  useEffect(() => {
    fetchModelMetrics()
      .then(setModelMetrics)
      .catch(() => { /* endpoint may not exist yet */ })
  }, [])

  const handleCalibrate = useCallback(async () => {
    setCalibrating(true)
    setCalibrateStatus('idle')
    try {
      await triggerCalibration({})
      const fresh = await fetchSkillMatrix()
      setSkillEntries(fresh)
      setCalibrateStatus('success')
    } catch {
      setCalibrateStatus('error')
    } finally {
      setCalibrating(false)
      setTimeout(() => setCalibrateStatus('idle'), 3000)
    }
  }, [])

  const skillMatrix = buildSkillMatrix(skillEntries)
  const skillAgentIds = Array.from(new Set(skillEntries.map((e) => e.agentId)))
  const memoryTiers = memoryStats ? buildMemoryTiers(memoryStats) : []
  const totalMemoryEntries = memoryStats?.total_entries ?? 0

  if (loading) {
    return (
      <div className="p-6 flex items-center justify-center h-full">
        <Loader2 size={24} className="animate-spin text-slate-500" />
      </div>
    )
  }

  if (error || !metrics) {
    return (
      <div className="p-6 flex items-center justify-center h-full">
        <p className="text-red-400 text-sm">{error ?? 'No data available'}</p>
      </div>
    )
  }

  const { task_summary, velocity, sprint_health, agent_activity, brainstorm_stats } = metrics
  const totalStatusCount = Object.values(task_summary.by_status).reduce((a, b) => a + b, 0)
  const totalPriorityCount = Object.values(task_summary.by_priority).reduce((a, b) => a + b, 0)

  return (
    <div className="p-4 md:p-6 space-y-6 animate-fade-in">
      {/* Header */}
      <div className="pl-10 md:pl-0">
        <h1 className="text-xl md:text-2xl font-bold text-slate-100">Metrics</h1>
        <p className="text-sm text-slate-400 mt-0.5">Live project performance data</p>
      </div>

      {/* Top stat cards */}
      <div className="grid grid-cols-2 xl:grid-cols-4 gap-4">
        {[
          {
            label: 'Total Tasks',
            value: task_summary.total,
            sub: `${task_summary.by_status.done ?? 0} done`,
            icon: CheckCircle2,
            color: 'text-blue-400',
          },
          {
            label: 'Completion Rate',
            value: `${task_summary.completion_rate.toFixed(1)}%`,
            sub: `avg ${task_summary.avg_story_points.toFixed(1)} pts/task`,
            icon: TrendingUp,
            color: 'text-emerald-400',
          },
          {
            label: 'Velocity',
            value: velocity.tasks_done_last_7d,
            sub: 'tasks this week',
            icon: Zap,
            color: 'text-yellow-400',
          },
          {
            label: 'Avg Cycle Time',
            value: formatCycleTime(velocity.avg_cycle_time_hours),
            sub: 'per task',
            icon: Clock,
            color: 'text-purple-400',
          },
        ].map(({ label, value, sub, icon: Icon, color }) => (
          <div key={label} className="card flex items-start gap-4">
            <div className={`p-2.5 rounded-lg bg-slate-700/60 ${color}`}><Icon size={18} /></div>
            <div>
              <p className="stat-label">{label}</p>
              <p className="stat-value mt-0.5">{value}</p>
              <p className="text-xs text-slate-500 mt-0.5">{sub}</p>
            </div>
          </div>
        ))}
      </div>

      {/* Task Distribution */}
      <div className="grid grid-cols-1 xl:grid-cols-2 gap-4">
        {/* By Status */}
        <div className="card space-y-3">
          <h2 className="section-title flex items-center gap-2 mb-4">
            <CheckCircle2 size={16} className="text-blue-400" />
            Tasks by Status
          </h2>
          {Object.entries(task_summary.by_status).map(([status, count]) => (
            <HorizontalBar
              key={status}
              label={STATUS_LABELS[status] ?? status}
              value={count}
              total={totalStatusCount}
              color={STATUS_COLORS[status] ?? 'bg-slate-500'}
            />
          ))}
        </div>

        {/* By Priority */}
        <div className="card space-y-3">
          <h2 className="section-title flex items-center gap-2 mb-4">
            <AlertTriangle size={16} className="text-orange-400" />
            Tasks by Priority
          </h2>
          {Object.entries(task_summary.by_priority).map(([priority, count]) => (
            <HorizontalBar
              key={priority}
              label={priority}
              value={count}
              total={totalPriorityCount}
              color={PRIORITY_COLORS[priority] ?? 'bg-slate-500'}
            />
          ))}
        </div>
      </div>

      {/* Sprint Health */}
      {sprint_health.active_sprint !== null && (
        <div className="card">
          <h2 className="section-title flex items-center gap-2 mb-4">
            <Activity size={16} className="text-emerald-400" />
            Sprint Health
          </h2>
          <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2 mb-3">
            <div>
              <span className="font-semibold text-slate-200">{sprint_health.active_sprint}</span>
              <span className="ml-2 text-xs text-slate-500">
                {sprint_health.done_in_sprint} / {sprint_health.tasks_in_sprint} tasks done
              </span>
            </div>
            <span className="text-sm font-mono text-slate-300">{sprint_health.sprint_progress}%</span>
          </div>
          <div className="h-3 bg-slate-700 rounded-full overflow-hidden">
            <div
              className="h-full bg-emerald-500 rounded-full transition-all duration-700"
              style={{ width: `${sprint_health.sprint_progress}%` }}
            />
          </div>
        </div>
      )}

      {/* Velocity */}
      <div className="card">
        <h2 className="section-title flex items-center gap-2 mb-4">
          <Zap size={16} className="text-yellow-400" />
          Velocity
        </h2>
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
          {[
            { label: 'Tasks (7d)', value: velocity.tasks_done_last_7d },
            { label: 'Tasks (30d)', value: velocity.tasks_done_last_30d },
            { label: 'Story Pts (7d)', value: velocity.story_points_done_last_7d },
            { label: 'Story Pts (30d)', value: velocity.story_points_done_last_30d },
          ].map(({ label, value }) => (
            <div key={label} className="bg-slate-700/40 rounded-lg p-3 text-center">
              <p className="stat-value text-2xl">{value}</p>
              <p className="stat-label mt-1">{label}</p>
            </div>
          ))}
        </div>
      </div>

      {/* Model Performance */}
      {modelMetrics && modelMetrics.models.length > 0 && (
        <div className="card">
          <h2 className="section-title flex items-center gap-2 mb-4">
            <Activity size={16} className="text-purple-400" />
            Model Performance
          </h2>
          <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-3 gap-4">
            {modelMetrics.models.map((m: ModelMetricsData) => {
              const isOpus = m.model.includes('opus')
              const isSonnet = m.model.includes('sonnet')
              const isHaiku = m.model.includes('haiku')
              const accent = isOpus
                ? { border: 'border-purple-500/40', badge: 'bg-purple-500/20 text-purple-300', bar: 'bg-purple-500' }
                : isSonnet
                  ? { border: 'border-amber-500/40', badge: 'bg-amber-500/20 text-amber-300', bar: 'bg-amber-500' }
                  : isHaiku
                    ? { border: 'border-emerald-500/40', badge: 'bg-emerald-500/20 text-emerald-300', bar: 'bg-emerald-500' }
                    : { border: 'border-slate-600', badge: 'bg-slate-500/20 text-slate-300', bar: 'bg-slate-500' }
              const shortName = m.model.split('/').pop() ?? m.model
              return (
                <div key={m.model} className={`bg-slate-700/40 rounded-lg p-4 border ${accent.border}`}>
                  <div className="flex items-center gap-2 mb-3">
                    <span className={`text-xs font-semibold px-2 py-0.5 rounded-full ${accent.badge}`}>
                      {shortName}
                    </span>
                  </div>
                  <div className="space-y-2 text-xs">
                    <div className="flex justify-between">
                      <span className="text-slate-400">Tasks</span>
                      <span className="font-mono text-slate-200">{m.totalTasks}</span>
                    </div>
                    <div className="flex justify-between items-center gap-2">
                      <span className="text-slate-400">Success</span>
                      <div className="flex items-center gap-2">
                        <div className="w-16 h-1.5 bg-slate-700 rounded-full overflow-hidden">
                          <div className={`h-full rounded-full ${accent.bar}`} style={{ width: `${m.successRate}%` }} />
                        </div>
                        <span className="font-mono text-slate-200">{m.successRate.toFixed(1)}%</span>
                      </div>
                    </div>
                    <div className="flex justify-between">
                      <span className="text-slate-400">Avg Latency</span>
                      <span className="font-mono text-slate-200">{m.avgLatencyMs < 1000 ? `${Math.round(m.avgLatencyMs)}ms` : `${(m.avgLatencyMs / 1000).toFixed(1)}s`}</span>
                    </div>
                    <div className="flex justify-between">
                      <span className="text-slate-400">Cost</span>
                      <span className="font-mono text-slate-200">${m.totalCost.toFixed(4)}</span>
                    </div>
                    <div className="flex justify-between">
                      <span className="text-slate-400">Tokens</span>
                      <span className="font-mono text-slate-200">{m.totalTokens.toLocaleString()}</span>
                    </div>
                  </div>
                </div>
              )
            })}
          </div>
        </div>
      )}

      {/* Cost History */}
      {modelMetrics && (
        <div className="card">
          <h2 className="section-title flex items-center gap-2 mb-4">
            <DollarSign size={16} className="text-emerald-400" />
            Cost History
          </h2>
          {modelMetrics.costHistory.length === 0 ? (
            <p className="text-slate-500 text-sm">No cost data yet.</p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-xs">
                <thead>
                  <tr className="text-slate-500 border-b border-slate-700/60">
                    <th className="text-left pb-2 pr-4 font-medium">Date</th>
                    <th className="text-right pb-2 px-4 font-medium text-purple-400">Opus ($)</th>
                    <th className="text-right pb-2 px-4 font-medium text-amber-400">Sonnet ($)</th>
                    <th className="text-right pb-2 px-4 font-medium text-emerald-400">Haiku ($)</th>
                    <th className="text-right pb-2 pl-4 font-medium text-slate-300">Total ($)</th>
                  </tr>
                </thead>
                <tbody>
                  {modelMetrics.costHistory.map((entry) => {
                    const total = entry.opus + entry.sonnet + entry.haiku
                    return (
                      <tr key={entry.date} className="border-b border-slate-700/30 hover:bg-slate-700/20 transition-colors">
                        <td className="py-2 pr-4 text-slate-400 whitespace-nowrap">{entry.date}</td>
                        <td className="py-2 px-4 text-right font-mono text-purple-300">{entry.opus.toFixed(4)}</td>
                        <td className="py-2 px-4 text-right font-mono text-amber-300">{entry.sonnet.toFixed(4)}</td>
                        <td className="py-2 px-4 text-right font-mono text-emerald-300">{entry.haiku.toFixed(4)}</td>
                        <td className="py-2 pl-4 text-right font-mono text-slate-200 font-semibold">{total.toFixed(4)}</td>
                      </tr>
                    )
                  })}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {/* Agent Activity */}
      <div className="card">
        <h2 className="section-title flex items-center gap-2 mb-4">
          <Users size={16} className="text-blue-400" />
          Agent Activity
        </h2>
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
          {[
            { label: 'Total Agents', value: agent_activity.total_agents, color: 'text-slate-300' },
            { label: 'Active Now', value: agent_activity.active_agents, color: 'text-emerald-400' },
            { label: 'Chat Messages', value: agent_activity.total_chat_messages, color: 'text-slate-300' },
            { label: 'Agent Msgs (24h)', value: agent_activity.agent_messages_last_24h, color: 'text-blue-400' },
          ].map(({ label, value, color }) => (
            <div key={label} className="bg-slate-700/40 rounded-lg p-3 text-center">
              <p className={`stat-value text-2xl ${color}`}>{value}</p>
              <p className="stat-label mt-1">{label}</p>
            </div>
          ))}
        </div>
      </div>

      {/* Brainstorm Stats */}
      <div className="card">
        <h2 className="section-title flex items-center gap-2 mb-4">
          <Lightbulb size={16} className="text-yellow-400" />
          Brainstorm Stats
        </h2>
        <div className="grid grid-cols-3 gap-4">
          {[
            { label: 'Total Sessions', value: brainstorm_stats.total_sessions },
            { label: 'Total Ideas', value: brainstorm_stats.total_ideas },
            { label: 'Avg Ideas / Session', value: brainstorm_stats.avg_ideas_per_session.toFixed(1) },
          ].map(({ label, value }) => (
            <div key={label} className="bg-slate-700/40 rounded-lg p-3 text-center">
              <p className="stat-value text-2xl">{value}</p>
              <p className="stat-label mt-1">{label}</p>
            </div>
          ))}
        </div>
      </div>

      {/* Skill heatmap + Memory stats */}
      <div className="grid grid-cols-1 xl:grid-cols-2 gap-4">
        {/* Skill heatmap */}
        <div className="card">
          <div className="flex items-center justify-between mb-4">
            <h2 className="section-title flex items-center gap-2">
              <TrendingUp size={16} className="text-blue-400" />
              Skill Heatmap
            </h2>
            <button
              onClick={handleCalibrate}
              disabled={calibrating}
              className={`flex items-center gap-1.5 text-xs px-3 py-1.5 rounded-lg font-medium transition-colors disabled:opacity-60 ${
                calibrateStatus === 'success'
                  ? 'bg-emerald-500/20 text-emerald-300'
                  : calibrateStatus === 'error'
                    ? 'bg-red-500/20 text-red-300'
                    : 'bg-slate-700 text-slate-300 hover:bg-slate-600'
              }`}
            >
              {calibrating ? (
                <Loader2 size={12} className="animate-spin" />
              ) : calibrateStatus === 'success' ? (
                <CheckCircle2 size={12} />
              ) : calibrateStatus === 'error' ? (
                <AlertTriangle size={12} />
              ) : null}
              {calibrating ? 'Calibrating…' : calibrateStatus === 'success' ? 'Calibrated!' : calibrateStatus === 'error' ? 'Failed' : 'Calibrate Skills'}
            </button>
          </div>
          {skillsLoading ? (
            <p className="text-slate-400 text-sm">Loading...</p>
          ) : skillsError ? (
            <p className="text-red-400 text-sm">Error: {skillsError}</p>
          ) : Object.keys(skillMatrix).length === 0 ? (
            <p className="text-slate-500 text-sm">No skill data available.</p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-xs">
                <thead>
                  <tr className="text-slate-500">
                    <th className="text-left pb-2 pr-3 font-medium">Skill</th>
                    {skillAgentIds.map((agentId) => (
                      <th key={agentId} className="pb-2 px-1 font-medium text-center w-16">{agentId}</th>
                    ))}
                  </tr>
                </thead>
                <tbody className="space-y-1">
                  {Object.entries(skillMatrix).map(([skill, scores]) => (
                    <tr key={skill}>
                      <td className="py-0.5 pr-3 text-slate-400 whitespace-nowrap">{skill}</td>
                      {skillAgentIds.map((agentId) => (
                        <td key={agentId} className="py-0.5 px-1">
                          <HeatCell score={scores[agentId] ?? 0} />
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          <div className="flex items-center gap-2 mt-3 pt-3 border-t border-slate-700/60">
            <span className="text-[10px] text-slate-600">Score scale:</span>
            {[
              { label: '90+', cls: 'bg-emerald-500/80' },
              { label: '75+', cls: 'bg-blue-500/70' },
              { label: '60+', cls: 'bg-yellow-500/60' },
              { label: '40+', cls: 'bg-orange-500/50' },
              { label: '<40', cls: 'bg-red-500/40' },
            ].map(({ label, cls }) => (
              <div key={label} className="flex items-center gap-1">
                <div className={`w-3 h-3 rounded-sm ${cls}`} />
                <span className="text-[10px] text-slate-500">{label}</span>
              </div>
            ))}
          </div>
        </div>

        {/* Memory stats */}
        <div className="card space-y-4">
          <h2 className="section-title flex items-center gap-2">
            <Database size={16} className="text-purple-400" />
            Memory Usage
            {!memoryLoading && (
              <span className="ml-auto text-xs font-normal text-slate-500">{totalMemoryEntries} total entries</span>
            )}
          </h2>
          {memoryLoading ? (
            <p className="text-slate-400 text-sm">Loading...</p>
          ) : memoryError ? (
            <p className="text-red-400 text-sm">Error: {memoryError}</p>
          ) : memoryTiers.length === 0 ? (
            <p className="text-slate-500 text-sm">No memory data available.</p>
          ) : (
            memoryTiers.map((tier) => {
              const pct = Math.round((tier.entries / tier.maxEntries) * 100)
              const isWarning = pct > 80
              return (
                <div key={tier.tier}>
                  <div className="flex items-center justify-between text-xs mb-1.5">
                    <div className="flex items-center gap-2">
                      <span className={`w-2 h-2 rounded-full ${tier.color}`} />
                      <span className="font-medium text-slate-300">{tier.tier}</span>
                    </div>
                    <div className="flex items-center gap-2 text-slate-500">
                      {isWarning && <AlertTriangle size={11} className="text-yellow-400" />}
                      <span className="font-mono">{tier.entries}/{tier.maxEntries}</span>
                      <span className="text-slate-600">({tier.size})</span>
                    </div>
                  </div>
                  <div className="h-2 bg-slate-700 rounded-full overflow-hidden">
                    <div
                      className={`h-full rounded-full transition-all duration-700 ${isWarning ? 'bg-yellow-500' : tier.color}`}
                      style={{ width: `${pct}%` }}
                    />
                  </div>
                  <p className="text-[10px] text-slate-600 mt-0.5 text-right">{pct}% used</p>
                </div>
              )
            })
          )}
        </div>
      </div>

      {/* Agent Observation Bus */}
      <div className="card">
        <div className="flex items-center justify-between mb-4">
          <h2 className="section-title flex items-center gap-2">
            <Eye size={16} className="text-cyan-400" />
            Agent Observation Bus
            {obsStats && (
              <span className="ml-2 text-xs font-normal text-slate-500">
                {obsStats.totalObservations} total
              </span>
            )}
          </h2>
          {obsTopics.length > 0 && (
            <select
              value={selectedTopic}
              onChange={(e) => setSelectedTopic(e.target.value)}
              className="text-xs bg-slate-700 text-slate-300 rounded px-2 py-1 border border-slate-600 focus:outline-none focus:border-cyan-500"
            >
              <option value="">All topics</option>
              {obsTopics.map((topic) => (
                <option key={topic} value={topic}>{topic}</option>
              ))}
            </select>
          )}
        </div>
        {!obsStats || obsStats.totalObservations === 0 ? (
          <p className="text-slate-500 text-sm">
            No observations recorded yet. Agent observations will appear here as agents perform tasks.
          </p>
        ) : (
          <div className="space-y-5">
            {/* By Model breakdown */}
            <div className="space-y-3">
              <h3 className="text-xs font-medium text-slate-400 uppercase tracking-wider">By Model</h3>
              {Object.entries(obsStats.byModel).map(([model, count]) => {
                const modelColor = model.includes('opus')
                  ? 'bg-purple-500'
                  : model.includes('sonnet')
                    ? 'bg-amber-500'
                    : model.includes('haiku')
                      ? 'bg-emerald-500'
                      : 'bg-slate-500'
                return (
                  <HorizontalBar
                    key={model}
                    label={model}
                    value={count}
                    total={obsStats.totalObservations}
                    color={modelColor}
                  />
                )
              })}
            </div>

            {/* By Type breakdown */}
            <div>
              <h3 className="text-xs font-medium text-slate-400 uppercase tracking-wider mb-2">By Type</h3>
              <div className="flex flex-wrap gap-2">
                {Object.entries(obsStats.byType).map(([type, count]) => (
                  <span
                    key={type}
                    className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-slate-700/60 text-xs text-slate-300"
                  >
                    <span className="font-medium">{type}</span>
                    <span className="text-slate-500">{count}</span>
                  </span>
                ))}
              </div>
            </div>

            {/* Recent Observations */}
            <div>
              <h3 className="text-xs font-medium text-slate-400 uppercase tracking-wider mb-2">
                {selectedTopic ? `Observations: ${selectedTopic}` : 'Recent Observations'}
              </h3>
              <div className="space-y-2">
                {(selectedTopic && filteredObs.length > 0 ? filteredObs.slice(0, 10) : obsStats.recentObservations.slice(0, 5)).map((obs) => {
                  const modelBadgeColor = obs.agentModel.includes('opus')
                    ? 'bg-purple-500/20 text-purple-300'
                    : obs.agentModel.includes('sonnet')
                      ? 'bg-amber-500/20 text-amber-300'
                      : obs.agentModel.includes('haiku')
                        ? 'bg-emerald-500/20 text-emerald-300'
                        : 'bg-slate-500/20 text-slate-300'
                  const ago = (() => {
                    const diff = Date.now() - new Date(obs.createdAt).getTime()
                    const mins = Math.floor(diff / 60000)
                    if (mins < 1) return 'just now'
                    if (mins < 60) return `${mins}m ago`
                    const hrs = Math.floor(mins / 60)
                    if (hrs < 24) return `${hrs}h ago`
                    return `${Math.floor(hrs / 24)}d ago`
                  })()
                  return (
                    <div key={obs.id} className="flex items-start gap-2 bg-slate-700/30 rounded-lg px-3 py-2">
                      <span className={`shrink-0 mt-0.5 text-[10px] font-medium px-1.5 py-0.5 rounded ${modelBadgeColor}`}>
                        {obs.agentModel.split('/').pop() ?? obs.agentModel}
                      </span>
                      <span className="shrink-0 mt-0.5 text-[10px] text-slate-500 px-1.5 py-0.5 rounded bg-slate-700/60">
                        {obs.observationType}
                      </span>
                      <div className="min-w-0 flex-1">
                        <span className="text-xs font-semibold text-slate-200">{obs.topic}</span>
                        <span className="text-xs text-slate-400 ml-1.5">
                          {obs.content.length > 80 ? obs.content.slice(0, 80) + '...' : obs.content}
                        </span>
                      </div>
                      <span className="shrink-0 text-[10px] text-slate-600">{ago}</span>
                    </div>
                  )
                })}
                {selectedTopic && filteredObs.length === 0 && (
                  <p className="text-slate-500 text-xs">No observations for topic "{selectedTopic}"</p>
                )}
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  )
}
