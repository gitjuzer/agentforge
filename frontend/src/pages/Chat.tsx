import { useState, useRef, useEffect, useCallback } from 'react'
import { Send, Bot, User, ChevronDown, Loader2, Copy, Check, RefreshCw } from 'lucide-react'
import { useWebSocket } from '@/hooks/useWebSocket'
import { fetchChatMessages, postChatMessage } from '@/utils/api'
import { useAuthStore } from '@/stores/authStore'
import type { ModelName, WebSocketMessage } from '@/types'

// ─── Model options ────────────────────────────────────────────────────────────

const MODEL_OPTIONS: { value: ModelName; label: string; desc: string; badge: string }[] = [
  { value: 'auto',   label: 'Auto',          desc: 'Smart routing',        badge: 'bg-slate-600/50 text-slate-300 border-slate-600' },
  { value: 'opus',   label: 'Claude Opus',   desc: 'Most capable',         badge: 'bg-purple-500/20 text-purple-300 border-purple-500/30' },
  { value: 'sonnet', label: 'Claude Sonnet', desc: 'Balanced performance', badge: 'bg-blue-500/20 text-blue-300 border-blue-500/30' },
  { value: 'haiku',  label: 'Claude Haiku',  desc: 'Fast & lightweight',   badge: 'bg-emerald-500/20 text-emerald-300 border-emerald-500/30' },
]

// ─── Types ────────────────────────────────────────────────────────────────────

interface PersistentMessage {
  id: string
  role: string
  content: string
  model?: string
  authorNickname?: string
  timestamp: string
  tokens?: { input: number; output: number }
}

// ─── Message bubble ───────────────────────────────────────────────────────────

function MessageBubble({ msg }: { msg: PersistentMessage }) {
  const [copied, setCopied] = useState(false)

  const handleCopy = async () => {
    await navigator.clipboard.writeText(msg.content)
    setCopied(true)
    setTimeout(() => setCopied(false), 1500)
  }

  const modelMeta = MODEL_OPTIONS.find((m) => m.value === msg.model)

  const renderContent = (text: string) =>
    text.split('\n').map((line, i) => {
      const parts = line.split(/(\*\*[^*]+\*\*)/)
      return (
        <span key={i}>
          {parts.map((part, j) =>
            part.startsWith('**') && part.endsWith('**')
              ? <strong key={j} className="font-semibold text-slate-200">{part.slice(2, -2)}</strong>
              : <span key={j}>{part}</span>
          )}
          {i < text.split('\n').length - 1 && <br />}
        </span>
      )
    })

  if (msg.role === 'system') {
    return (
      <div className="flex justify-center my-2">
        <span className="text-xs text-slate-600 bg-slate-800 border border-slate-700 px-3 py-1 rounded-full">
          {msg.content}
        </span>
      </div>
    )
  }

  const isUser = msg.role === 'user'

  return (
    <div className={`flex gap-3 group ${isUser ? 'flex-row-reverse' : 'flex-row'}`}>
      <div className={`w-7 h-7 rounded-full shrink-0 flex items-center justify-center mt-0.5 ${
        isUser ? 'bg-blue-600' : 'bg-slate-700 border border-slate-600'
      }`}>
        {isUser ? <User size={13} className="text-white" /> : <Bot size={13} className="text-slate-300" />}
      </div>

      <div className={`max-w-[75%] space-y-1 ${isUser ? 'items-end' : 'items-start'} flex flex-col`}>
        {!isUser && (
          <div className="flex items-center gap-1.5">
            {modelMeta && (
              <span className={`inline-flex items-center text-[10px] px-1.5 py-0.5 rounded border ${modelMeta.badge}`}>
                {modelMeta.label}
              </span>
            )}
            {msg.authorNickname && (
              <span className="text-[10px] text-slate-500">{msg.authorNickname}</span>
            )}
          </div>
        )}
        {isUser && msg.authorNickname && (
          <span className="text-[10px] text-slate-500">{msg.authorNickname}</span>
        )}

        <div className={`relative px-4 py-3 rounded-2xl text-sm leading-relaxed ${
          isUser
            ? 'bg-blue-600 text-white rounded-tr-sm'
            : 'bg-slate-800 border border-slate-700 text-slate-300 rounded-tl-sm'
        }`}>
          {renderContent(msg.content)}

          <button
            onClick={handleCopy}
            className="absolute -top-2 -right-2 opacity-0 group-hover:opacity-100 p-1 bg-slate-700 border border-slate-600 rounded-md transition-opacity"
          >
            {copied ? <Check size={10} className="text-emerald-400" /> : <Copy size={10} className="text-slate-400" />}
          </button>
        </div>

        <div className="flex items-center gap-2 text-[10px] text-slate-600 px-1">
          <span>{new Date(msg.timestamp).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}</span>
          {msg.tokens && msg.tokens.input > 0 && (
            <span>{msg.tokens.input}↑ {msg.tokens.output}↓ tok</span>
          )}
        </div>
      </div>
    </div>
  )
}

// ─── Typing indicator ─────────────────────────────────────────────────────────

function TypingIndicator() {
  return (
    <div className="flex gap-3">
      <div className="w-7 h-7 rounded-full shrink-0 flex items-center justify-center bg-slate-700 border border-slate-600 mt-0.5">
        <Bot size={13} className="text-slate-300" />
      </div>
      <div className="flex flex-col gap-1">
        <div className="bg-slate-800 border border-slate-700 rounded-2xl rounded-tl-sm px-4 py-3">
          <div className="flex gap-1 items-center h-4">
            {[0, 1, 2].map((i) => (
              <span
                key={i}
                className="w-1.5 h-1.5 rounded-full bg-slate-500 animate-bounce"
                style={{ animationDelay: `${i * 0.15}s` }}
              />
            ))}
          </div>
        </div>
      </div>
    </div>
  )
}

// ─── Page ─────────────────────────────────────────────────────────────────────

export function Chat() {
  const [messages, setMessages] = useState<PersistentMessage[]>([])
  const [input, setInput] = useState('')
  const [selectedModel, setSelectedModel] = useState<ModelName>('auto')
  const [showModelPicker, setShowModelPicker] = useState(false)
  const [isTyping, setIsTyping] = useState(false)
  const [loading, setLoading] = useState(true)
  const bottomRef = useRef<HTMLDivElement>(null)
  const inputRef = useRef<HTMLTextAreaElement>(null)
  const user = useAuthStore((s) => s.user)

  // Load messages from API on mount
  const loadMessages = useCallback(async () => {
    try {
      const msgs = await fetchChatMessages()
      setMessages(msgs.map(m => ({
        id: m.id,
        role: m.role,
        content: m.content,
        model: m.model,
        authorNickname: m.authorNickname,
        timestamp: m.timestamp,
        tokens: m.tokens,
      })))
    } catch {
      // If API fails, start with empty
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => { loadMessages() }, [loadMessages])

  // Listen for WebSocket messages to receive new chat messages
  const wsUrl = typeof window !== 'undefined'
    ? `${window.location.protocol === 'https:' ? 'wss:' : 'ws:'}//${window.location.host}/ws`
    : null
  useWebSocket(wsUrl, {
    onMessage: useCallback((msg: WebSocketMessage) => {
      if (msg.type === 'chat_message') {
        const payload = msg.payload as PersistentMessage
        setMessages((prev) => {
          // Avoid duplicates — check both server ID and content match for local messages
          if (prev.some(m => m.id === payload.id)) return prev
          if (payload.role === 'user' && prev.some(m => m.id.startsWith('local-') && m.content === payload.content)) {
            // Replace local placeholder with server version
            return prev.map(m => m.id.startsWith('local-') && m.content === payload.content ? payload : m)
          }
          return [...prev, payload]
        })
        // Only clear typing indicator for assistant messages
        if (payload.role !== 'user') {
          setIsTyping(false)
        }
      }
    }, []),
  })

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages, isTyping])

  const handleSend = async () => {
    const text = input.trim()
    if (!text) return

    const userMsg: PersistentMessage = {
      id: `local-${Date.now()}`,
      role: 'user',
      content: text,
      timestamp: new Date().toISOString(),
      authorNickname: user?.nickname || user?.displayName || 'User',
    }

    setInput('')
    setIsTyping(true)
    setMessages((prev) => [...prev, userMsg])

    try {
      // Post user message to backend (persisted + broadcast)
      const resp = await postChatMessage({
        role: 'user',
        content: text,
        model: selectedModel,
        author_id: user?.id,
        author_nickname: user?.nickname || user?.displayName || 'User',
      })
      // Update the local message with server-assigned ID
      setMessages((prev) => prev.map(m => m.id === userMsg.id ? { ...m, id: resp.id } : m))
    } catch {
      // Message already in UI — just log
    }

    // The response will come via WebSocket from the subagent
    // Auto-clear typing after 30s timeout
    setTimeout(() => setIsTyping(false), 30000)
  }

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      handleSend()
    }
  }

  const currentModelMeta = MODEL_OPTIONS.find((m) => m.value === selectedModel)!

  return (
    <div className="flex flex-col h-screen animate-fade-in">
      {/* Header */}
      <div className="flex items-center justify-between px-4 md:px-6 py-3.5 border-b border-slate-700/80 bg-slate-900/80 backdrop-blur-sm shrink-0">
        <div className="pl-10 md:pl-0">
          <h1 className="text-lg md:text-xl font-bold text-slate-100">Agent Chat</h1>
          <p className="text-xs text-slate-500">Persistent chat with AgentForge agents</p>
        </div>
        <div className="flex items-center gap-3">
          <button
            onClick={loadMessages}
            className="p-1.5 text-slate-500 hover:text-slate-300 transition-colors"
            title="Refresh messages"
          >
            <RefreshCw size={14} />
          </button>
          <div className="text-xs text-slate-600">
            {messages.length} messages
          </div>
        </div>
      </div>

      {/* Messages */}
      <div className="flex-1 overflow-y-auto px-3 md:px-6 py-4 space-y-4">
        {loading ? (
          <div className="flex justify-center py-12">
            <Loader2 size={24} className="animate-spin text-slate-500" />
          </div>
        ) : messages.length === 0 ? (
          <div className="flex justify-center py-12 text-slate-600 text-sm">
            No messages yet. Start a conversation!
          </div>
        ) : (
          messages.map((msg) => (
            <MessageBubble key={msg.id} msg={msg} />
          ))
        )}
        {isTyping && <TypingIndicator />}
        <div ref={bottomRef} />
      </div>

      {/* Input area */}
      <div className="shrink-0 px-3 md:px-6 py-3 md:py-4 border-t border-slate-700/80 bg-slate-900/80 backdrop-blur-sm">
        <div className="flex items-end gap-3 bg-slate-800 border border-slate-700 rounded-2xl p-2 focus-within:border-blue-500 transition-colors">
          {/* Model selector */}
          <div className="relative">
            <button
              onClick={() => setShowModelPicker(!showModelPicker)}
              className={`flex items-center gap-1.5 text-xs px-2.5 py-1.5 rounded-xl border transition-colors ${currentModelMeta.badge} hover:opacity-80`}
            >
              {currentModelMeta.label}
              <ChevronDown size={11} className={showModelPicker ? 'rotate-180' : ''} />
            </button>

            {showModelPicker && (
              <div className="absolute bottom-full left-0 mb-2 w-52 bg-slate-800 border border-slate-700 rounded-xl shadow-2xl overflow-hidden z-10 animate-fade-in">
                {MODEL_OPTIONS.map((opt) => (
                  <button
                    key={opt.value}
                    onClick={() => { setSelectedModel(opt.value); setShowModelPicker(false) }}
                    className={`w-full flex items-center justify-between px-3 py-2.5 text-left hover:bg-slate-700 transition-colors ${
                      selectedModel === opt.value ? 'bg-slate-700' : ''
                    }`}
                  >
                    <div>
                      <p className="text-xs font-medium text-slate-200">{opt.label}</p>
                      <p className="text-[10px] text-slate-500">{opt.desc}</p>
                    </div>
                    {selectedModel === opt.value && (
                      <span className="w-1.5 h-1.5 rounded-full bg-blue-500" />
                    )}
                  </button>
                ))}
              </div>
            )}
          </div>

          {/* Text input */}
          <textarea
            ref={inputRef}
            className="flex-1 bg-transparent text-sm text-slate-200 placeholder-slate-500 resize-none focus:outline-none leading-relaxed min-h-[36px] max-h-[120px]"
            placeholder="Ask the agent anything... (Enter to send, Shift+Enter for newline)"
            rows={1}
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={handleKeyDown}
          />

          {/* Send button */}
          <button
            onClick={handleSend}
            disabled={!input.trim() || isTyping}
            className="btn-primary h-9 w-9 p-0 justify-center rounded-xl disabled:opacity-40"
            title="Send (Enter)"
          >
            {isTyping
              ? <Loader2 size={15} className="animate-spin" />
              : <Send size={15} />
            }
          </button>
        </div>
        <p className="text-[10px] text-slate-600 mt-2 text-center">
          Messages are persistent and processed by AI agents
        </p>
      </div>
    </div>
  )
}
