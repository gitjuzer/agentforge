import { useEffect, useState } from 'react'
import { TrendingUp, Cpu, Database, DollarSign, Award, AlertTriangle, Loader2 } from 'lucide-react'
import { fetchModelMetrics, fetchSkillMatrix, fetchMemoryStats } from '../utils/api'
import type { ModelMetricsData, CostHistoryEntry, SkillMatrixEntry, MemoryStats } from '../utils/api'

// ─── Helpers ─────────────────────────────────────────────────────────────────

const MODEL_DISPLAY: Record<string, { label: string; color: string; badgeClass: string }> = {
  opus:   { label: 'Claude Opus',   color: 'bg-purple-500',  badgeClass: 'badge-purple' },
  sonnet: { label: 'Claude Sonnet', color: 'bg-blue-500',    badgeClass: 'badge-blue' },
  haiku:  { label: 'Claude Haiku',  color: 'bg-emerald-500', badgeClass: 'badge-green' },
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

function CostBar({ data, maxTotal }: { data: CostHistoryEntry; maxTotal: number }) {
  const total = data.opus + data.sonnet + data.haiku
  const heightPct = maxTotal > 0 ? (total / maxTotal) * 100 : 0
  return (
    <div className="flex flex-col items-center gap-1 flex-1">
      <span className="text-[10px] text-slate-500">${total.toFixed(2)}</span>
      <div
        className="w-full rounded-t-sm overflow-hidden flex flex-col-reverse"
        style={{ height: `${Math.max(heightPct, 4)}%`, minHeight: '4px', maxHeight: '100%' }}
      >
        <div className="bg-emerald-500" style={{ flex: data.haiku }} />
        <div className="bg-blue-500"   style={{ flex: data.sonnet }} />
        <div className="bg-purple-500" style={{ flex: data.opus }} />
      </div>
      <span className="text-[10px] text-slate-600">{data.date}</span>
    </div>
  )
}

// ─── Page ─────────────────────────────────────────────────────────────────────

export function Metrics() {
  const [modelMetrics, setModelMetrics] = useState<ModelMetricsData[]>([])
  const [costHistory, setCostHistory] = useState<CostHistoryEntry[]>([])
  const [skillEntries, setSkillEntries] = useState<SkillMatrixEntry[]>([])
  const [memoryStats, setMemoryStats] = useState<MemoryStats | null>(null)
  const [loading, setLoading] = useState(true)
  const [skillsLoading, setSkillsLoading] = useState(true)
  const [memoryLoading, setMemoryLoading] = useState(true)
  const [skillsError, setSkillsError] = useState<string | null>(null)
  const [memoryError, setMemoryError] = useState<string | null>(null)

  useEffect(() => {
    fetchModelMetrics()
      .then((data) => {
        setModelMetrics(data.models || [])
        setCostHistory(data.costHistory || [])
      })
      .catch(() => {})
      .finally(() => setLoading(false))
  }, [])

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

  const skillMatrix = buildSkillMatrix(skillEntries)
  const skillAgentIds = Array.from(new Set(skillEntries.map((e) => e.agentId)))
  const memoryTiers = memoryStats ? buildMemoryTiers(memoryStats) : []
  const totalMemoryEntries = memoryStats?.total_entries ?? 0

  const totalCost = modelMetrics.reduce((s, m) => s + m.totalCost, 0)
  const totalTasks = modelMetrics.reduce((s, m) => s + m.totalTasks, 0)
  const avgSuccess = modelMetrics.length > 0
    ? modelMetrics.reduce((s, m) => s + m.successRate, 0) / modelMetrics.length
    : 0
  const totalTokens = modelMetrics.reduce((s, m) => s + m.totalTokens, 0)

  const costHistoryMaxTotal = costHistory.length > 0
    ? Math.max(...costHistory.map((d) => d.opus + d.sonnet + d.haiku))
    : 1

  if (loading) {
    return (
      <div className="p-6 flex items-center justify-center h-full">
        <Loader2 size={24} className="animate-spin text-slate-500" />
      </div>
    )
  }

  return (
    <div className="p-4 md:p-6 space-y-6 animate-fade-in">
      {/* Header */}
      <div className="pl-10 md:pl-0">
        <h1 className="text-xl md:text-2xl font-bold text-slate-100">Metrics</h1>
        <p className="text-sm text-slate-400 mt-0.5">Live agent performance data</p>
      </div>

      {/* Summary row */}
      <div className="grid grid-cols-2 xl:grid-cols-4 gap-4">
        {[
          { label: 'Total Tasks',    value: totalTasks,                          sub: 'across all models', icon: Award,      color: 'text-blue-400' },
          { label: 'Avg Success',    value: `${avgSuccess.toFixed(1)}%`,         sub: 'across models',     icon: TrendingUp, color: 'text-emerald-400' },
          { label: 'Total Cost',     value: `$${totalCost.toFixed(2)}`,          sub: 'all time',          icon: DollarSign, color: 'text-yellow-400' },
          { label: 'Memory Entries', value: memoryLoading ? '...' : totalMemoryEntries, sub: 'across all tiers', icon: Database, color: 'text-purple-400' },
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

      {/* Model performance table */}
      <div className="card">
        <h2 className="section-title flex items-center gap-2 mb-4">
          <Cpu size={16} className="text-blue-400" />
          Model Performance Comparison
        </h2>
        {modelMetrics.length === 0 ? (
          <p className="text-slate-500 text-sm">No model performance data yet.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="text-left text-xs text-slate-500 uppercase tracking-wide border-b border-slate-700">
                  <th className="pb-3 pr-4 font-medium">Model</th>
                  <th className="pb-3 pr-4 font-medium text-right">Tasks Done</th>
                  <th className="pb-3 pr-4 font-medium text-right">Success Rate</th>
                  <th className="pb-3 pr-4 font-medium text-right">Avg Response</th>
                  <th className="pb-3 pr-4 font-medium text-right">Total Tokens</th>
                  <th className="pb-3 font-medium text-right">Cost</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-700/60">
                {modelMetrics.map((row) => {
                  const display = MODEL_DISPLAY[row.model] || { label: row.model, color: 'bg-slate-500', badgeClass: '' }
                  return (
                    <tr key={row.model} className="group hover:bg-slate-700/20 transition-colors">
                      <td className="py-3 pr-4">
                        <div className="flex items-center gap-2">
                          <span className={`w-2 h-2 rounded-full ${display.color}`} />
                          <span className="font-medium text-slate-200">{display.label}</span>
                        </div>
                      </td>
                      <td className="py-3 pr-4 text-right font-mono text-slate-300">{row.totalTasks}</td>
                      <td className="py-3 pr-4 text-right">
                        <div className="inline-flex items-center gap-2">
                          <div className="w-16 h-1.5 bg-slate-700 rounded-full overflow-hidden">
                            <div className={`h-full ${display.color} rounded-full`} style={{ width: `${row.successRate}%` }} />
                          </div>
                          <span className="font-mono text-slate-300">{row.successRate}%</span>
                        </div>
                      </td>
                      <td className="py-3 pr-4 text-right font-mono text-slate-400">
                        {row.avgLatencyMs >= 1000 ? `${(row.avgLatencyMs / 1000).toFixed(1)}s` : `${row.avgLatencyMs}ms`}
                      </td>
                      <td className="py-3 pr-4 text-right font-mono text-slate-400">
                        {row.totalTokens >= 1000 ? `${(row.totalTokens / 1000).toFixed(0)}K` : row.totalTokens}
                      </td>
                      <td className="py-3 text-right font-mono text-slate-300">${row.totalCost.toFixed(2)}</td>
                    </tr>
                  )
                })}
              </tbody>
              <tfoot className="border-t border-slate-700">
                <tr className="text-slate-400 text-xs">
                  <td className="pt-2.5 pr-4 font-semibold text-slate-300">Total</td>
                  <td className="pt-2.5 pr-4 text-right font-mono font-semibold text-slate-200">{totalTasks}</td>
                  <td className="pt-2.5 pr-4 text-right font-mono text-slate-400">{avgSuccess.toFixed(1)}% avg</td>
                  <td className="pt-2.5 pr-4" />
                  <td className="pt-2.5 pr-4 text-right font-mono text-slate-400">
                    {totalTokens >= 1000 ? `${(totalTokens / 1000).toFixed(0)}K` : totalTokens}
                  </td>
                  <td className="pt-2.5 text-right font-mono font-semibold text-slate-200">${totalCost.toFixed(2)}</td>
                </tr>
              </tfoot>
            </table>
          </div>
        )}
      </div>

      {/* Skill heatmap + Memory stats */}
      <div className="grid grid-cols-1 xl:grid-cols-2 gap-4">
        {/* Skill heatmap */}
        <div className="card">
          <h2 className="section-title flex items-center gap-2 mb-4">
            <TrendingUp size={16} className="text-blue-400" />
            Skill Heatmap
          </h2>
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
              { label: '90+',  cls: 'bg-emerald-500/80' },
              { label: '75+',  cls: 'bg-blue-500/70' },
              { label: '60+',  cls: 'bg-yellow-500/60' },
              { label: '40+',  cls: 'bg-orange-500/50' },
              { label: '<40',  cls: 'bg-red-500/40' },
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

      {/* Cost chart */}
      <div className="card">
        <div className="flex items-center justify-between mb-4">
          <h2 className="section-title flex items-center gap-2">
            <DollarSign size={16} className="text-yellow-400" />
            Cost Tracking
          </h2>
          <div className="flex items-center gap-3">
            {[
              { label: 'Opus',   cls: 'bg-purple-500' },
              { label: 'Sonnet', cls: 'bg-blue-500' },
              { label: 'Haiku',  cls: 'bg-emerald-500' },
            ].map(({ label, cls }) => (
              <div key={label} className="flex items-center gap-1.5 text-xs text-slate-400">
                <div className={`w-2.5 h-2.5 rounded-sm ${cls}`} />
                {label}
              </div>
            ))}
          </div>
        </div>
        {costHistory.length === 0 ? (
          <p className="text-slate-500 text-sm text-center py-8">No cost data recorded yet.</p>
        ) : (
          <>
            <div className="h-32 flex items-end gap-1.5">
              {costHistory.map((d) => (
                <CostBar key={d.date} data={d} maxTotal={costHistoryMaxTotal} />
              ))}
            </div>
            <div className="mt-3 pt-3 border-t border-slate-700/60 flex justify-between text-xs text-slate-500">
              <span>Total: ${costHistory.reduce((s, d) => s + d.opus + d.sonnet + d.haiku, 0).toFixed(2)}</span>
              <span>Daily avg: ${(costHistory.reduce((s, d) => s + d.opus + d.sonnet + d.haiku, 0) / costHistory.length).toFixed(2)}</span>
            </div>
          </>
        )}
      </div>
    </div>
  )
}
