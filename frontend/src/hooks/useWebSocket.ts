import { useEffect, useRef, useCallback, useState } from 'react'
import type { WebSocketMessage } from '@/types'

type ConnectionStatus = 'connecting' | 'connected' | 'disconnected' | 'error'

interface UseWebSocketOptions {
  /** Called whenever a parsed message arrives */
  onMessage?: (msg: WebSocketMessage) => void
  /** Called on successful open */
  onOpen?: (event: Event) => void
  /** Called when the socket closes */
  onClose?: (event: CloseEvent) => void
  /** Called on error */
  onError?: (event: Event) => void
  /** Whether to attempt automatic reconnection. Default: true */
  autoReconnect?: boolean
  /** Initial reconnect delay in ms. Default: 1000 */
  reconnectDelay?: number
  /** Maximum reconnect delay in ms (exponential backoff cap). Default: 30000 */
  maxReconnectDelay?: number
  /** Max number of reconnect attempts. Default: Infinity */
  maxRetries?: number
  /** Interval for keepalive ping in ms. 0 = disabled. Default: 25000 */
  pingInterval?: number
}

interface UseWebSocketReturn {
  status: ConnectionStatus
  retryCount: number
  send: (data: WebSocketMessage | string) => void
  disconnect: () => void
  reconnect: () => void
}

export function useWebSocket(
  url: string | null,
  options: UseWebSocketOptions = {}
): UseWebSocketReturn {
  const {
    onMessage,
    onOpen,
    onClose,
    onError,
    autoReconnect = true,
    reconnectDelay = 1000,
    maxReconnectDelay = 30_000,
    maxRetries = Infinity,
    pingInterval = 25_000,
  } = options

  const [status, setStatus] = useState<ConnectionStatus>('disconnected')
  const [retryCount, setRetryCount] = useState(0)

  const socketRef = useRef<WebSocket | null>(null)
  const retryCountRef = useRef(0)
  const reconnectTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null)
  const pingTimerRef = useRef<ReturnType<typeof setInterval> | null>(null)
  const manualCloseRef = useRef(false)
  const urlRef = useRef(url)
  urlRef.current = url

  // Stable option refs (avoid re-running effect on every render)
  const onMessageRef = useRef(onMessage)
  const onOpenRef = useRef(onOpen)
  const onCloseRef = useRef(onClose)
  const onErrorRef = useRef(onError)
  onMessageRef.current = onMessage
  onOpenRef.current = onOpen
  onCloseRef.current = onClose
  onErrorRef.current = onError

  const clearTimers = useCallback(() => {
    if (reconnectTimerRef.current) clearTimeout(reconnectTimerRef.current)
    if (pingTimerRef.current) clearInterval(pingTimerRef.current)
    reconnectTimerRef.current = null
    pingTimerRef.current = null
  }, [])

  const connect = useCallback(() => {
    if (!urlRef.current) return
    if (socketRef.current?.readyState === WebSocket.OPEN) return

    setStatus('connecting')

    try {
      const ws = new WebSocket(urlRef.current)
      socketRef.current = ws

      ws.onopen = (event) => {
        setStatus('connected')
        retryCountRef.current = 0
        setRetryCount(0)

        if (pingInterval > 0) {
          pingTimerRef.current = setInterval(() => {
            if (ws.readyState === WebSocket.OPEN) {
              ws.send(JSON.stringify({ type: 'ping', payload: null, timestamp: new Date().toISOString() }))
            }
          }, pingInterval)
        }

        onOpenRef.current?.(event)
      }

      ws.onmessage = (event) => {
        try {
          const msg = JSON.parse(event.data as string) as WebSocketMessage
          // Silently ignore pong frames
          if ((msg as { type: string }).type === 'pong') return
          onMessageRef.current?.(msg)
        } catch {
          // Non-JSON frames are ignored
        }
      }

      ws.onclose = (event) => {
        clearTimers()
        setStatus('disconnected')
        onCloseRef.current?.(event)

        if (!manualCloseRef.current && autoReconnect && retryCountRef.current < maxRetries) {
          // Exponential backoff with full jitter
          const attempt = retryCountRef.current
          const base = Math.min(reconnectDelay * 2 ** attempt, maxReconnectDelay)
          const delay = base * (0.5 + 0.5 * Math.random())

          retryCountRef.current += 1
          setRetryCount(retryCountRef.current)

          reconnectTimerRef.current = setTimeout(() => {
            if (!manualCloseRef.current) connect()
          }, delay)
        }
      }

      ws.onerror = (event) => {
        setStatus('error')
        onErrorRef.current?.(event)
      }
    } catch (err) {
      setStatus('error')
      console.error('[useWebSocket] Failed to create WebSocket:', err)
    }
  }, [autoReconnect, clearTimers, maxReconnectDelay, maxRetries, pingInterval, reconnectDelay])

  const disconnect = useCallback(() => {
    manualCloseRef.current = true
    clearTimers()
    if (socketRef.current) {
      socketRef.current.close(1000, 'Client disconnect')
      socketRef.current = null
    }
    setStatus('disconnected')
  }, [clearTimers])

  const reconnect = useCallback(() => {
    manualCloseRef.current = false
    retryCountRef.current = 0
    setRetryCount(0)
    disconnect()
    // Small delay to allow the close handshake to complete
    setTimeout(() => {
      manualCloseRef.current = false
      connect()
    }, 100)
  }, [connect, disconnect])

  const send = useCallback((data: WebSocketMessage | string) => {
    if (socketRef.current?.readyState !== WebSocket.OPEN) {
      console.warn('[useWebSocket] Attempted send while not connected')
      return
    }
    const payload = typeof data === 'string' ? data : JSON.stringify(data)
    socketRef.current.send(payload)
  }, [])

  // Connect when the URL changes (or on mount)
  useEffect(() => {
    if (!url) return
    manualCloseRef.current = false
    connect()
    return () => {
      manualCloseRef.current = true
      clearTimers()
      socketRef.current?.close(1000, 'Component unmount')
      socketRef.current = null
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [url])

  return { status, retryCount, send, disconnect, reconnect }
}
