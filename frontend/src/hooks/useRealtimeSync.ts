import { useCallback, useRef } from 'react'
import { useWebSocket } from './useWebSocket'
import { useTaskStore } from '@/stores/taskStore'
import { useSprintStore } from '@/stores/sprintStore'

/**
 * Connects to the backend WebSocket and applies granular updates
 * for tasks (single-task fetch) and full re-fetch for sprints.
 */
export function useRealtimeSync() {
  const fetchTasks = useTaskStore((s) => s.fetchTasks)
  const patchTaskFromServer = useTaskStore((s) => s.patchTaskFromServer)
  const removeTaskLocally = useTaskStore((s) => s.removeTaskLocally)
  const fetchSprints = useSprintStore((s) => s.fetchSprints)
  const sprintTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null)

  const onMessage = useCallback(
    (msg: { type: string; action?: string; id?: string }) => {
      if (msg.type === 'task_update') {
        const { action, id } = msg
        if (action === 'deleted' && id) {
          removeTaskLocally(id)
        } else if (action === 'bulk_updated') {
          // Bulk changes — full refetch is unavoidable
          fetchTasks()
        } else if (id) {
          // created, updated, moved — fetch just this one task
          patchTaskFromServer(id)
        } else {
          fetchTasks()
        }
      } else if (msg.type === 'sprint_update') {
        if (sprintTimerRef.current) clearTimeout(sprintTimerRef.current)
        sprintTimerRef.current = setTimeout(() => fetchSprints(), 300)
      }
    },
    [fetchTasks, patchTaskFromServer, removeTaskLocally, fetchSprints],
  )

  const wsUrl = `${window.location.protocol === 'https:' ? 'wss:' : 'ws:'}//${window.location.host}/ws`

  const { status } = useWebSocket(wsUrl, {
    onMessage: onMessage as (msg: unknown) => void,
  })

  return status
}
