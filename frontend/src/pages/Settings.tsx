import { useState, useEffect } from 'react'
import {
  Cpu, Database, ShieldCheck, Key, Save, Eye, EyeOff,
  ToggleLeft, ToggleRight, AlertCircle, CheckCircle, Loader,
} from 'lucide-react'
import type { ModelName } from '@/types'
import { fetchSettings, saveSettings, clearAllMemory } from '@/utils/api'
import { useAuthStore } from '@/stores/authStore'

// ─── Default state ────────────────────────────────────────────────────────────

interface ModelConfigState {
  model: ModelName
  label: string
  enabled: boolean
  maxCostPerTask: number
  maxTokens: number
}

const DEFAULT_MODEL_CONFIGS: ModelConfigState[] = [
  { model: 'opus',   label: 'Claude Opus 4',   enabled: true,  maxCostPerTask: 1.00, maxTokens: 100_000 },
  { model: 'sonnet', label: 'Claude Sonnet 4',  enabled: true,  maxCostPerTask: 0.25, maxTokens: 200_000 },
  { model: 'haiku',  label: 'Claude Haiku 3.5', enabled: true,  maxCostPerTask: 0.05, maxTokens: 200_000 },
  { model: 'auto',   label: 'Auto (Skill Router)', enabled: true, maxCostPerTask: 0.50, maxTokens: 200_000 },
]

// ─── Section wrapper ──────────────────────────────────────────────────────────

function Section({ icon: Icon, title, desc, children, iconClass = 'text-blue-400' }: {
  icon: React.ComponentType<{ size?: number | string; className?: string }>
  title: string
  desc?: string
  children: React.ReactNode
  iconClass?: string
}) {
  return (
    <div className="card space-y-4">
      <div className="flex items-start gap-3 pb-3 border-b border-slate-700/60">
        <div className={`p-2 rounded-lg bg-slate-700/60 ${iconClass} mt-0.5`}>
          <Icon size={16} />
        </div>
        <div>
          <h2 className="section-title">{title}</h2>
          {desc && <p className="section-subtitle mt-0.5">{desc}</p>}
        </div>
      </div>
      {children}
    </div>
  )
}

// ─── Toggle component ─────────────────────────────────────────────────────────

function Toggle({ checked, onChange, label, disabled }: { checked: boolean; onChange: (v: boolean) => void; label?: string; disabled?: boolean }) {
  return (
    <button
      type="button"
      onClick={() => !disabled && onChange(!checked)}
      className={`flex items-center gap-2 focus:outline-none ${disabled ? 'opacity-50 cursor-not-allowed' : ''}`}
      aria-checked={checked}
      role="switch"
      disabled={disabled}
    >
      {checked
        ? <ToggleRight size={22} className="text-blue-400" />
        : <ToggleLeft size={22} className="text-slate-600" />
      }
      {label && <span className="text-sm text-slate-400">{label}</span>}
    </button>
  )
}

// ─── Page ─────────────────────────────────────────────────────────────────────

export function Settings() {
  const { hasRole } = useAuthStore()
  const isAdmin = hasRole('admin')

  const [models, setModels] = useState<ModelConfigState[]>(DEFAULT_MODEL_CONFIGS)
  const [apiKey, setApiKey] = useState('')
  const [showKey, setShowKey] = useState(false)
  const [backendUrl, setBackendUrl] = useState('http://localhost:3001')

  // Memory policy
  const [workingTtl, setWorkingTtl] = useState(24)
  const [episodicMax, setEpisodicMax] = useState(500)
  const [semanticEnabled, setSemanticEnabled] = useState(true)
  const [autoConsolidate, setAutoConsolidate] = useState(true)

  // Approval gate
  const [approvalCostThreshold, setApprovalCostThreshold] = useState(0.50)
  const [approvalDeploy, setApprovalDeploy] = useState(true)
  const [approvalExternal, setApprovalExternal] = useState(true)
  const [autoApproveKnown, setAutoApproveKnown] = useState(false)

  // API state
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [saveSuccess, setSaveSuccess] = useState(false)
  const [saveError, setSaveError] = useState<string | null>(null)

  useEffect(() => {
    fetchSettings()
      .then((data) => {
        // Merge API model configs with local labels
        setModels((prev) =>
          prev.map((m) => {
            const remote = data.modelConfigs.find((c) => c.model === m.model)
            return remote ? { ...m, enabled: remote.enabled, maxCostPerTask: remote.maxCostPerTask, maxTokens: remote.maxTokens } : m
          }),
        )
        setWorkingTtl(data.memoryPolicy.workingMemoryTtlHours)
        setEpisodicMax(data.memoryPolicy.episodicMemoryMaxEntries)
        setSemanticEnabled(data.memoryPolicy.semanticMemoryEnabled)
        setAutoConsolidate(data.memoryPolicy.autoConsolidation)
        setApprovalCostThreshold(data.approvalGate.requireApprovalAboveCost)
        setApprovalDeploy(data.approvalGate.requireApprovalForDeploy)
        setApprovalExternal(data.approvalGate.requireApprovalForExternal)
        setAutoApproveKnown(data.approvalGate.autoApproveKnownPatterns)
      })
      .catch((err) => {
        console.warn('Failed to load settings, using defaults:', err)
      })
      .finally(() => setLoading(false))
  }, [])

  const handleSave = async () => {
    setSaving(true)
    setSaveSuccess(false)
    setSaveError(null)
    try {
      await saveSettings({
        modelConfigs: models.map((m) => ({
          model: m.model,
          enabled: m.enabled,
          maxCostPerTask: m.maxCostPerTask,
          maxTokens: m.maxTokens,
        })),
        memoryPolicy: {
          workingMemoryTtlHours: workingTtl,
          episodicMemoryMaxEntries: episodicMax,
          semanticMemoryEnabled: semanticEnabled,
          autoConsolidation: autoConsolidate,
        },
        approvalGate: {
          requireApprovalAboveCost: approvalCostThreshold,
          requireApprovalForDeploy: approvalDeploy,
          requireApprovalForExternal: approvalExternal,
          autoApproveKnownPatterns: autoApproveKnown,
        },
      })
      setSaveSuccess(true)
      setTimeout(() => setSaveSuccess(false), 3000)
    } catch (err) {
      setSaveError(err instanceof Error ? err.message : 'Save failed')
    } finally {
      setSaving(false)
    }
  }

  const updateModel = (index: number, field: keyof ModelConfigState, value: unknown) => {
    setModels((prev) => prev.map((m, i) => i === index ? { ...m, [field]: value } : m))
  }

  return (
    <div className="p-4 md:p-6 space-y-6 animate-fade-in max-w-3xl">
      {/* Role banner */}
      {!isAdmin && (
        <div className="flex items-center gap-2 px-4 py-3 rounded-xl bg-yellow-500/10 border border-yellow-500/30 text-yellow-400 text-sm">
          <AlertCircle size={15} className="shrink-0" />
          <span>Read-only — only admins can save settings.</span>
        </div>
      )}

      {/* Save feedback */}
      {saveSuccess && (
        <div className="flex items-center gap-2 px-4 py-3 rounded-xl bg-emerald-500/10 border border-emerald-500/30 text-emerald-400 text-sm">
          <CheckCircle size={15} className="shrink-0" />
          <span>Settings saved successfully.</span>
        </div>
      )}
      {saveError && (
        <div className="flex items-center gap-2 px-4 py-3 rounded-xl bg-red-500/10 border border-red-500/30 text-red-400 text-sm">
          <AlertCircle size={15} className="shrink-0" />
          <span>{saveError}</span>
        </div>
      )}

      {/* Header */}
      <div className="flex items-center justify-between">
        <div className="pl-10 md:pl-0">
          <h1 className="text-xl md:text-2xl font-bold text-slate-100">Settings</h1>
          <p className="text-sm text-slate-400 mt-0.5">
            {loading ? 'Loading…' : 'Configure models, memory, and gates'}
          </p>
        </div>
        <button
          onClick={handleSave}
          disabled={!isAdmin || saving || loading}
          className={`btn-primary gap-2 ${(!isAdmin || saving || loading) ? 'opacity-40 cursor-not-allowed' : ''}`}
          title={!isAdmin ? 'Admin only' : undefined}
        >
          {saving ? <Loader size={15} className="animate-spin" /> : <Save size={15} />}
          {saving ? 'Saving…' : 'Save Changes'}
        </button>
      </div>

      {/* API Key */}
      <Section icon={Key} title="API Configuration" desc="Backend connection and authentication">
        <div className="space-y-4">
          <div>
            <label className="block text-xs font-medium text-slate-400 mb-1.5">Anthropic API Key</label>
            <div className="relative">
              <input
                type={showKey ? 'text' : 'password'}
                className="input-field pr-10 font-mono text-xs"
                placeholder="sk-ant-…"
                value={apiKey}
                onChange={(e) => setApiKey(e.target.value)}
                disabled={!isAdmin}
              />
              <button
                type="button"
                onClick={() => setShowKey(!showKey)}
                className="absolute right-2.5 top-1/2 -translate-y-1/2 text-slate-500 hover:text-slate-300"
              >
                {showKey ? <EyeOff size={15} /> : <Eye size={15} />}
              </button>
            </div>
            <p className="text-[10px] text-slate-600 mt-1">
              Stored securely in environment variables. Never committed to version control.
            </p>
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-400 mb-1.5">Backend URL</label>
            <input
              className="input-field font-mono text-xs"
              value={backendUrl}
              onChange={(e) => setBackendUrl(e.target.value)}
              disabled={!isAdmin}
            />
          </div>
        </div>
      </Section>

      {/* Model config */}
      <Section icon={Cpu} title="Model Configuration" desc="Enable models and set cost/token limits" iconClass="text-purple-400">
        <div className="space-y-3">
          {models.map((model, i) => (
            <div key={model.model} className="p-3.5 rounded-xl bg-slate-700/40 border border-slate-700 space-y-3">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <Toggle
                    checked={model.enabled}
                    onChange={(v) => updateModel(i, 'enabled', v)}
                    disabled={!isAdmin}
                  />
                  <span className="text-sm font-medium text-slate-200">{model.label}</span>
                </div>
                <span className={`badge text-[10px] ${model.enabled ? 'badge-green' : 'badge-slate'}`}>
                  {model.enabled ? 'Enabled' : 'Disabled'}
                </span>
              </div>

              {model.enabled && (
                <div className="grid grid-cols-2 gap-3 pt-1">
                  <div>
                    <label className="block text-[11px] font-medium text-slate-500 mb-1">
                      Max cost per task ($)
                    </label>
                    <input
                      type="number" step="0.05" min="0"
                      className="input-field text-xs h-8 font-mono"
                      value={model.maxCostPerTask}
                      onChange={(e) => updateModel(i, 'maxCostPerTask', parseFloat(e.target.value))}
                      disabled={!isAdmin}
                    />
                  </div>
                  <div>
                    <label className="block text-[11px] font-medium text-slate-500 mb-1">
                      Max tokens per task
                    </label>
                    <input
                      type="number" step="1000" min="1000"
                      className="input-field text-xs h-8 font-mono"
                      value={model.maxTokens}
                      onChange={(e) => updateModel(i, 'maxTokens', parseInt(e.target.value))}
                      disabled={!isAdmin}
                    />
                  </div>
                </div>
              )}
            </div>
          ))}
        </div>
      </Section>

      {/* Memory policy */}
      <Section icon={Database} title="Memory Policies" desc="Control how agent memory is stored and consolidated" iconClass="text-yellow-400">
        <div className="grid grid-cols-2 gap-4">
          <div>
            <label className="block text-xs font-medium text-slate-400 mb-1.5">
              Working memory TTL (hours)
            </label>
            <input
              type="number" min="1" max="168"
              className="input-field text-xs font-mono"
              value={workingTtl}
              onChange={(e) => setWorkingTtl(parseInt(e.target.value))}
              disabled={!isAdmin}
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-400 mb-1.5">
              Episodic memory max entries
            </label>
            <input
              type="number" min="100" step="100"
              className="input-field text-xs font-mono"
              value={episodicMax}
              onChange={(e) => setEpisodicMax(parseInt(e.target.value))}
              disabled={!isAdmin}
            />
          </div>
        </div>
        <div className="space-y-3 pt-2">
          <div className="flex items-center justify-between py-2 border-b border-slate-700/50">
            <div>
              <p className="text-sm text-slate-300">Semantic memory</p>
              <p className="text-xs text-slate-500">Enable vector-embedding memory for long-term recall</p>
            </div>
            <Toggle checked={semanticEnabled} onChange={setSemanticEnabled} disabled={!isAdmin} />
          </div>
          <div className="flex items-center justify-between py-2">
            <div>
              <p className="text-sm text-slate-300">Auto-consolidation</p>
              <p className="text-xs text-slate-500">Automatically move working → episodic → semantic</p>
            </div>
            <Toggle checked={autoConsolidate} onChange={setAutoConsolidate} disabled={!isAdmin} />
          </div>
        </div>
      </Section>

      {/* Approval gate */}
      <Section icon={ShieldCheck} title="Approval Gates" desc="Human-in-the-loop checkpoints for high-impact actions" iconClass="text-emerald-400">
        <div className="space-y-3">
          <div>
            <label className="block text-xs font-medium text-slate-400 mb-1.5">
              Require approval above cost ($)
            </label>
            <div className="flex items-center gap-2">
              <input
                type="number" step="0.10" min="0"
                className="input-field text-xs font-mono w-32"
                value={approvalCostThreshold}
                onChange={(e) => setApprovalCostThreshold(parseFloat(e.target.value))}
                disabled={!isAdmin}
              />
              <span className="text-xs text-slate-500">per task</span>
            </div>
          </div>

          <div className="space-y-2 pt-2">
            {[
              {
                label: 'Require approval for deployments',
                desc: 'Any task that triggers a deployment action',
                value: approvalDeploy,
                onChange: setApprovalDeploy,
              },
              {
                label: 'Require approval for external API calls',
                desc: 'Calls to third-party services or webhooks',
                value: approvalExternal,
                onChange: setApprovalExternal,
              },
              {
                label: 'Auto-approve known safe patterns',
                desc: 'Skip approval for pre-vetted operations',
                value: autoApproveKnown,
                onChange: setAutoApproveKnown,
              },
            ].map(({ label, desc, value, onChange }) => (
              <div key={label} className="flex items-center justify-between py-2.5 border-b border-slate-700/40 last:border-0">
                <div>
                  <p className="text-sm text-slate-300">{label}</p>
                  <p className="text-xs text-slate-500">{desc}</p>
                </div>
                <Toggle checked={value} onChange={onChange} disabled={!isAdmin} />
              </div>
            ))}
          </div>
        </div>
      </Section>

      {/* Danger zone */}
      <div className="card border-red-500/20 bg-red-500/5 space-y-3">
        <div className="flex items-center gap-2 text-red-400">
          <AlertCircle size={16} />
          <h2 className="text-sm font-semibold">Danger Zone</h2>
        </div>
        <div className="flex items-center justify-between py-2">
          <div>
            <p className="text-sm text-slate-300">Clear all memory</p>
            <p className="text-xs text-slate-500">Permanently delete all memory tiers. This cannot be undone.</p>
          </div>
          <button
            disabled={!isAdmin}
            onClick={async () => {
              if (!window.confirm('Are you sure you want to permanently delete ALL memory entries? This cannot be undone.')) return
              try {
                await clearAllMemory()
                alert('All memory entries cleared.')
              } catch {
                alert('Failed to clear memory.')
              }
            }}
            className="text-xs px-3 py-1.5 border border-red-500/40 text-red-400 hover:bg-red-500/10 rounded-lg transition-colors disabled:opacity-40 disabled:cursor-not-allowed"
          >
            Clear Memory
          </button>
        </div>
        <div className="flex items-center justify-between py-2 border-t border-slate-700/40">
          <div>
            <p className="text-sm text-slate-300">Reset all settings</p>
            <p className="text-xs text-slate-500">Restore factory defaults for all configuration.</p>
          </div>
          <button
            disabled={!isAdmin}
            onClick={async () => {
              if (!window.confirm('Are you sure you want to reset all settings to factory defaults?')) return
              try {
                await saveSettings({
                  modelConfigs: [
                    { model: 'opus', enabled: true, maxCostPerTask: 1.00, maxTokens: 100_000 },
                    { model: 'sonnet', enabled: true, maxCostPerTask: 0.25, maxTokens: 200_000 },
                    { model: 'haiku', enabled: true, maxCostPerTask: 0.05, maxTokens: 200_000 },
                    { model: 'auto', enabled: true, maxCostPerTask: 0.50, maxTokens: 200_000 },
                  ],
                  memoryPolicy: { workingMemoryTtlHours: 24, episodicMemoryMaxEntries: 500, semanticMemoryEnabled: true, autoConsolidation: true },
                  approvalGate: { requireApprovalAboveCost: 0.50, requireApprovalForDeploy: true, requireApprovalForExternal: true, autoApproveKnownPatterns: false },
                })
                window.location.reload()
              } catch {
                alert('Failed to reset settings.')
              }
            }}
            className="text-xs px-3 py-1.5 border border-red-500/40 text-red-400 hover:bg-red-500/10 rounded-lg transition-colors disabled:opacity-40 disabled:cursor-not-allowed"
          >
            Reset Settings
          </button>
        </div>
      </div>

      {/* Bottom save */}
      <div className="flex justify-end pb-4">
        <button
          onClick={handleSave}
          disabled={!isAdmin || saving || loading}
          className={`btn-primary gap-2 ${(!isAdmin || saving || loading) ? 'opacity-40 cursor-not-allowed' : ''}`}
          title={!isAdmin ? 'Admin only' : undefined}
        >
          {saving ? <Loader size={15} className="animate-spin" /> : <Save size={15} />}
          {saving ? 'Saving…' : 'Save All Changes'}
        </button>
      </div>
    </div>
  )
}
