import { useState, useEffect } from 'react'
import { Database, Search, Loader2, Plus, Trash2, X } from 'lucide-react'
import { fetchMemoryStats, searchMemory, createMemory, deleteMemory } from '@/utils/api'
import type { MemoryStats, MemorySearchResult } from '@/utils/api'

const TYPE_COLORS: Record<string, string> = {
  short_term: 'bg-yellow-500/20 text-yellow-400 border-yellow-500/30',
  long_term: 'bg-blue-500/20 text-blue-400 border-blue-500/30',
  episodic: 'bg-emerald-500/20 text-emerald-400 border-emerald-500/30',
  semantic: 'bg-purple-500/20 text-purple-400 border-purple-500/30',
}

const TYPE_LABELS: Record<string, string> = {
  short_term: 'Short-term',
  long_term: 'Long-term',
  episodic: 'Episodic',
  semantic: 'Semantic',
}

export function Memory() {
  const [query, setQuery] = useState('')
  const [typeFilter, setTypeFilter] = useState('all')
  const [topK, setTopK] = useState(10)
  const [results, setResults] = useState<MemorySearchResult[]>([])
  const [stats, setStats] = useState<MemoryStats | null>(null)
  const [loading, setLoading] = useState(false)
  const [searched, setSearched] = useState(false)

  // Add memory form state
  const [showAddForm, setShowAddForm] = useState(false)
  const [newContent, setNewContent] = useState('')
  const [newType, setNewType] = useState('short_term')
  const [creating, setCreating] = useState(false)
  const [createError, setCreateError] = useState<string | null>(null)

  // Delete state
  const [deletingId, setDeletingId] = useState<string | null>(null)

  function refreshStats() {
    fetchMemoryStats()
      .then(setStats)
      .catch(() => {/* ignore */})
  }

  useEffect(() => {
    refreshStats()
  }, [])

  async function handleSearch() {
    if (!query.trim()) return
    setLoading(true)
    setSearched(true)
    try {
      const type = typeFilter === 'all' ? undefined : typeFilter
      const data = await searchMemory(query.trim(), type, topK)
      setResults(data)
    } catch {
      setResults([])
    } finally {
      setLoading(false)
    }
  }

  function handleKeyDown(e: React.KeyboardEvent<HTMLInputElement>) {
    if (e.key === 'Enter') handleSearch()
  }

  async function handleCreate() {
    if (!newContent.trim()) return
    setCreating(true)
    setCreateError(null)
    try {
      await createMemory({ content: newContent.trim(), memory_type: newType })
      setNewContent('')
      setNewType('short_term')
      setShowAddForm(false)
      refreshStats()
    } catch {
      setCreateError('Failed to create memory entry. Please try again.')
    } finally {
      setCreating(false)
    }
  }

  async function handleDelete(id: string) {
    if (!window.confirm('Delete this memory entry? This cannot be undone.')) return
    setDeletingId(id)
    try {
      await deleteMemory(id)
      setResults((prev) => prev.filter((r) => r.id !== id))
      refreshStats()
    } catch {
      // ignore — entry may already be gone
    } finally {
      setDeletingId(null)
    }
  }

  return (
    <div className="p-6 space-y-6 animate-fade-in">
      {/* Header */}
      <div className="flex items-center gap-3">
        <Database size={22} className="text-blue-400" />
        <h1 className="section-title flex-1">Memory Browser</h1>
        <button
          onClick={() => { setShowAddForm((v) => !v); setCreateError(null) }}
          className="flex items-center gap-2 px-3 py-1.5 bg-blue-600 hover:bg-blue-500 text-white rounded-lg text-sm font-medium transition-colors"
        >
          <Plus size={15} />
          Add Memory
        </button>
      </div>

      {/* Add Memory Form */}
      {showAddForm && (
        <div className="card p-4 space-y-3 border border-blue-500/30">
          <div className="flex items-center justify-between">
            <p className="text-sm font-semibold text-slate-300">New Memory Entry</p>
            <button
              onClick={() => { setShowAddForm(false); setCreateError(null) }}
              className="text-slate-500 hover:text-slate-300 transition-colors"
            >
              <X size={16} />
            </button>
          </div>

          <textarea
            className="input-field w-full resize-none text-sm"
            rows={3}
            placeholder="Memory content..."
            value={newContent}
            onChange={(e) => setNewContent(e.target.value)}
          />

          <div className="flex items-center gap-3 flex-wrap">
            <div className="flex items-center gap-2">
              <label className="text-xs text-slate-400">Type</label>
              <select
                className="input-field text-sm py-1"
                value={newType}
                onChange={(e) => setNewType(e.target.value)}
              >
                <option value="short_term">Short-term</option>
                <option value="long_term">Long-term</option>
                <option value="episodic">Episodic</option>
                <option value="semantic">Semantic</option>
              </select>
            </div>

            <button
              onClick={handleCreate}
              disabled={creating || !newContent.trim()}
              className="ml-auto flex items-center gap-2 px-4 py-1.5 bg-blue-600 hover:bg-blue-500 disabled:opacity-50 disabled:cursor-not-allowed text-white rounded-lg text-sm font-medium transition-colors"
            >
              {creating ? <Loader2 size={14} className="animate-spin" /> : <Plus size={14} />}
              {creating ? 'Saving...' : 'Save'}
            </button>
          </div>

          {createError && (
            <p className="text-xs text-red-400">{createError}</p>
          )}
        </div>
      )}

      {/* Stats */}
      {stats && (
        <div className="card p-4">
          <p className="text-xs font-semibold uppercase tracking-widest text-slate-500 mb-3">Stats</p>
          <div className="flex flex-wrap gap-6">
            <div>
              <p className="text-2xl font-bold text-slate-100">{stats.total_entries}</p>
              <p className="text-xs text-slate-500">Total entries</p>
            </div>
            <div>
              <p className="text-2xl font-bold text-slate-100">{(stats.avg_relevance * 100).toFixed(0)}%</p>
              <p className="text-xs text-slate-500">Avg relevance</p>
            </div>
            <div>
              <p className="text-2xl font-bold text-slate-100">{(stats.storage_efficiency * 100).toFixed(0)}%</p>
              <p className="text-xs text-slate-500">Storage efficiency</p>
            </div>
            {Object.entries(stats.by_type).map(([type, count]) => (
              <div key={type}>
                <p className="text-2xl font-bold text-slate-100">{count}</p>
                <p className="text-xs text-slate-500">{TYPE_LABELS[type] ?? type}</p>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Search controls */}
      <div className="card p-4 space-y-3">
        <div className="flex gap-2">
          <input
            type="text"
            className="input-field flex-1"
            placeholder="Search memory..."
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            onKeyDown={handleKeyDown}
          />
          <button
            onClick={handleSearch}
            disabled={loading || !query.trim()}
            className="flex items-center gap-2 px-4 py-2 bg-blue-600 hover:bg-blue-500 disabled:opacity-50 disabled:cursor-not-allowed text-white rounded-lg text-sm font-medium transition-colors"
          >
            {loading ? <Loader2 size={15} className="animate-spin" /> : <Search size={15} />}
            Search
          </button>
        </div>

        <div className="flex gap-3 flex-wrap">
          <div className="flex items-center gap-2">
            <label className="text-xs text-slate-400">Type</label>
            <select
              className="input-field text-sm py-1"
              value={typeFilter}
              onChange={(e) => setTypeFilter(e.target.value)}
            >
              <option value="all">All</option>
              <option value="short_term">Short-term</option>
              <option value="long_term">Long-term</option>
              <option value="episodic">Episodic</option>
              <option value="semantic">Semantic</option>
            </select>
          </div>

          <div className="flex items-center gap-2">
            <label className="text-xs text-slate-400">Top K</label>
            <select
              className="input-field text-sm py-1"
              value={topK}
              onChange={(e) => setTopK(Number(e.target.value))}
            >
              <option value={5}>5</option>
              <option value={10}>10</option>
              <option value={20}>20</option>
            </select>
          </div>

          {searched && !loading && (
            <span className="ml-auto text-xs text-slate-500 self-center">
              {results.length} result{results.length !== 1 ? 's' : ''}
            </span>
          )}
        </div>
      </div>

      {/* Results */}
      {loading && (
        <div className="flex items-center justify-center py-12 text-slate-500">
          <Loader2 size={20} className="animate-spin mr-2" />
          Searching...
        </div>
      )}

      {!loading && searched && results.length === 0 && (
        <div className="card p-8 text-center text-slate-500">
          <Database size={32} className="mx-auto mb-2 opacity-40" />
          <p>No results found for &ldquo;{query}&rdquo;</p>
        </div>
      )}

      {!loading && results.length > 0 && (
        <div className="space-y-2">
          {results.map((entry) => (
            <div key={entry.id} className="card p-4 space-y-2">
              <div className="flex items-center gap-2 flex-wrap">
                <span
                  className={`text-[10px] font-semibold uppercase tracking-wider border px-1.5 py-0.5 rounded ${TYPE_COLORS[entry.type] ?? 'bg-slate-500/20 text-slate-400 border-slate-500/30'}`}
                >
                  {TYPE_LABELS[entry.type] ?? entry.type}
                </span>
                <span className="text-xs text-slate-500">
                  Score: <span className="text-slate-300 font-medium">{(entry.score * 100).toFixed(1)}%</span>
                </span>
                <span className="ml-auto text-xs text-slate-600">
                  {new Date(entry.timestamp).toLocaleString()}
                </span>
                <button
                  onClick={() => handleDelete(entry.id)}
                  disabled={deletingId === entry.id}
                  title="Delete memory entry"
                  className="p-1 text-slate-600 hover:text-red-400 disabled:opacity-40 transition-colors rounded"
                >
                  {deletingId === entry.id
                    ? <Loader2 size={14} className="animate-spin" />
                    : <Trash2 size={14} />
                  }
                </button>
              </div>
              <p className="text-sm text-slate-300 leading-relaxed">{entry.content}</p>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
