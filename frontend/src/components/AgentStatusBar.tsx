import { useState, useEffect, useCallback } from 'react'
import { Bot, Circle } from 'lucide-react'
import { useWebSocket } from '@/hooks/useWebSocket'
import type { WebSocketMessage } from '@/types'

interface AgentInfo {
  id: string
  name: string
  model: string
  status: string  // idle, active, offline
  isLive: boolean
  lastAction: string | null
  secondsSinceHeartbeat: number
}

const MODEL_COLORS: Record<string, string> = {
  opus: 'text-purple-400',
  sonnet: 'text-blue-400',
  haiku: 'text-emerald-400',
}

const STATUS_DOT: Record<string, string> = {
  active: 'text-green-400 animate-pulse',
  idle: 'text-yellow-400',
  offline: 'text-slate-600',
}

export function AgentStatusBar() {
  const [agents, setAgents] = useState<AgentInfo[]>([])

  const fetchAgents = useCallback(async () => {
    try {
      const resp = await fetch('/api/agents/')
      if (resp.ok) {
        const data = await resp.json()
        setAgents(data.items || [])
      }
    } catch {
      // silent
    }
  }, [])

  // Initial load + poll every 5s
  useEffect(() => {
    fetchAgents()
    const interval = setInterval(fetchAgents, 5000)
    return () => clearInterval(interval)
  }, [fetchAgents])

  // Also listen to WebSocket for instant updates
  const wsUrl = typeof window !== 'undefined'
    ? `${window.location.protocol === 'https:' ? 'wss:' : 'ws:'}//${window.location.host}/ws`
    : null
  useWebSocket(wsUrl, {
    onMessage: useCallback((msg: WebSocketMessage) => {
      if (msg.type === 'agent_status') {
        const updated = msg.payload as AgentInfo
        setAgents((prev) => {
          const idx = prev.findIndex((a) => a.id === updated.id)
          if (idx >= 0) {
            const next = [...prev]
            next[idx] = updated
            return next
          }
          return [...prev, updated]
        })
      }
    }, []),
  })

  const liveAgents = agents.filter((a) => a.isLive)
  const offlineAgents = agents.filter((a) => !a.isLive)

  if (agents.length === 0) return null

  return (
    <div className="flex items-center gap-3 pl-12 md:pl-4 pr-4 py-1.5 bg-slate-900/90 border-b border-slate-800 text-xs overflow-x-auto">
      <div className="flex items-center gap-1.5 text-slate-500 shrink-0">
        <Bot size={12} />
        <span className="font-medium">Agents</span>
        <span className="text-slate-600">({liveAgents.length} live)</span>
      </div>

      <div className="h-3 w-px bg-slate-700 shrink-0" />

      <div className="flex items-center gap-3 overflow-x-auto">
        {liveAgents.map((agent) => (
          <div
            key={agent.id}
            className="flex items-center gap-1.5 shrink-0 group relative"
          >
            <Circle size={6} className={`fill-current ${STATUS_DOT[agent.status] || STATUS_DOT.offline}`} />
            <span className={`font-medium ${MODEL_COLORS[agent.model] || 'text-slate-300'}`}>
              {agent.name}
            </span>
            {agent.status === 'active' && agent.lastAction && (
              <span className="text-slate-500 max-w-[180px] truncate">
                — {agent.lastAction}
              </span>
            )}
            {agent.status === 'idle' && (
              <span className="text-slate-600">idle</span>
            )}

            {/* Tooltip on hover */}
            <div className="absolute left-0 top-full mt-1 hidden group-hover:block z-50 bg-slate-800 border border-slate-700 rounded-lg px-3 py-2 shadow-xl w-56">
              <p className="font-medium text-slate-200">{agent.name}</p>
              <p className="text-slate-500 mt-0.5">Model: {agent.model}</p>
              <p className="text-slate-500">Status: {agent.status}</p>
              {agent.lastAction && (
                <p className="text-slate-400 mt-1">{agent.lastAction}</p>
              )}
              <p className="text-slate-600 mt-1">Heartbeat: {agent.secondsSinceHeartbeat}s ago</p>
            </div>
          </div>
        ))}

        {offlineAgents.length > 0 && (
          <>
            <div className="h-3 w-px bg-slate-800 shrink-0" />
            {offlineAgents.map((agent) => (
              <div key={agent.id} className="flex items-center gap-1.5 shrink-0 opacity-40">
                <Circle size={6} className="fill-current text-slate-600" />
                <span className="text-slate-500">{agent.name}</span>
                <span className="text-slate-700">offline</span>
              </div>
            ))}
          </>
        )}
      </div>
    </div>
  )
}
