import { useCallback, useRef } from 'react'
import { useWebSocket } from './useWebSocket'
import { useTaskStore } from '@/stores/taskStore'
import { useSprintStore } from '@/stores/sprintStore'

/**
 * Connects to the backend WebSocket and applies granular updates
 * for tasks (single-task fetch) and full re-fetch for sprints.
 * Includes throttling to prevent infinite re-fetch loops.
 */
export function useRealtimeSync() {
  const fetchTasks = useTaskStore((s) => s.fetchTasks)
  const patchTaskFromServer = useTaskStore((s) => s.patchTaskFromServer)
  const removeTaskLocally = useTaskStore((s) => s.removeTaskLocally)
  const fetchSprints = useSprintStore((s) => s.fetchSprints)
  const sprintTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null)
  const taskFetchTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null)
  const lastTaskFetchRef = useRef(0)

  const throttledFetchTasks = useCallback(() => {
    const now = Date.now()
    // Don't fetch more than once per 2 seconds
    if (now - lastTaskFetchRef.current < 2000) {
      // Schedule a delayed fetch if not already scheduled
      if (!taskFetchTimerRef.current) {
        taskFetchTimerRef.current = setTimeout(() => {
          taskFetchTimerRef.current = null
          lastTaskFetchRef.current = Date.now()
          fetchTasks()
        }, 2000)
      }
      return
    }
    lastTaskFetchRef.current = now
    fetchTasks()
  }, [fetchTasks])

  const onMessage = useCallback(
    (msg: { type: string; action?: string; id?: string }) => {
      if (msg.type === 'task_update') {
        const { action, id } = msg
        if (action === 'deleted' && id) {
          removeTaskLocally(id)
        } else if (action === 'bulk_updated') {
          throttledFetchTasks()
        } else if (id) {
          patchTaskFromServer(id)
        } else {
          throttledFetchTasks()
        }
      } else if (msg.type === 'sprint_update') {
        if (sprintTimerRef.current) clearTimeout(sprintTimerRef.current)
        sprintTimerRef.current = setTimeout(() => fetchSprints(), 300)
      }
    },
    [throttledFetchTasks, patchTaskFromServer, removeTaskLocally, fetchSprints],
  )

  const wsUrl = `${window.location.protocol === 'https:' ? 'wss:' : 'ws:'}//${window.location.host}/ws`

  const { status } = useWebSocket(wsUrl, {
    onMessage: onMessage as (msg: unknown) => void,
  })

  return status
}
