import { useCallback, useRef } from 'react'
import { useWebSocket } from './useWebSocket'
import { useTaskStore } from '@/stores/taskStore'
import { useSprintStore } from '@/stores/sprintStore'

/**
 * Connects to the backend WebSocket and re-fetches task/sprint data
 * when mutation events are received. Debounces rapid-fire events.
 */
export function useRealtimeSync() {
  const fetchTasks = useTaskStore((s) => s.fetchTasks)
  const fetchSprints = useSprintStore((s) => s.fetchSprints)
  const timerRef = useRef<ReturnType<typeof setTimeout> | null>(null)

  const onMessage = useCallback(
    (msg: { type: string }) => {
      const t = msg.type
      if (t !== 'task_update' && t !== 'sprint_update') return

      // Debounce: collapse rapid events into a single re-fetch
      if (timerRef.current) clearTimeout(timerRef.current)
      timerRef.current = setTimeout(() => {
        fetchTasks()
        fetchSprints()
      }, 300)
    },
    [fetchTasks, fetchSprints],
  )

  const wsUrl = `${window.location.protocol === 'https:' ? 'wss:' : 'ws:'}//${window.location.host}/ws`

  const { status } = useWebSocket(wsUrl, {
    onMessage: onMessage as (msg: unknown) => void,
  })

  return status
}
