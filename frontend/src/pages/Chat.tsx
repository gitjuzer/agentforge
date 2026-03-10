import { useState, useRef, useEffect, useCallback } from 'react'
import { Send, Bot, User, ChevronDown, Wifi, WifiOff, Loader2, Copy, Check } from 'lucide-react'
import { useWebSocket } from '@/hooks/useWebSocket'
import type { ChatMessage, ModelName, WebSocketMessage } from '@/types'

// ─── Model options ────────────────────────────────────────────────────────────

const MODEL_OPTIONS: { value: ModelName; label: string; desc: string; badge: string }[] = [
  { value: 'auto',   label: 'Auto',          desc: 'Smart routing',        badge: 'bg-slate-600/50 text-slate-300 border-slate-600' },
  { value: 'opus',   label: 'Claude Opus',   desc: 'Most capable',         badge: 'bg-purple-500/20 text-purple-300 border-purple-500/30' },
  { value: 'sonnet', label: 'Claude Sonnet', desc: 'Balanced performance', badge: 'bg-blue-500/20 text-blue-300 border-blue-500/30' },
  { value: 'haiku',  label: 'Claude Haiku',  desc: 'Fast & lightweight',   badge: 'bg-emerald-500/20 text-emerald-300 border-emerald-500/30' },
]

// ─── Placeholder history ──────────────────────────────────────────────────────

const INITIAL_MESSAGES: ChatMessage[] = [
  {
    id: 'm0',
    role: 'system',
    content: 'AgentForge session started. Ask me to create tasks, run analysis, or help with code.',
    timestamp: new Date(Date.now() - 300_000).toISOString(),
  },
  {
    id: 'm1',
    role: 'user',
    content: 'What tasks are currently in progress?',
    timestamp: new Date(Date.now() - 240_000).toISOString(),
  },
  {
    id: 'm2',
    role: 'agent',
    model: 'sonnet',
    content: 'There are **2 tasks in progress**:\n\n1. **Memory tier consolidation** — Building the working → episodic → semantic memory pipeline (5 pts, high priority)\n2. **WebSocket reconnection strategy** — Exponential backoff with jitter for real-time comms (3 pts, high priority)\n\nWould you like me to provide a status update or take any action on these tasks?',
    timestamp: new Date(Date.now() - 235_000).toISOString(),
    tokens: { input: 312, output: 89 },
  },
]

// ─── Message bubble ───────────────────────────────────────────────────────────

function MessageBubble({ msg }: { msg: ChatMessage }) {
  const [copied, setCopied] = useState(false)

  const handleCopy = async () => {
    await navigator.clipboard.writeText(msg.content)
    setCopied(true)
    setTimeout(() => setCopied(false), 1500)
  }

  const modelMeta = MODEL_OPTIONS.find((m) => m.value === msg.model)

  // Simple markdown-ish renderer (bold only, no heavy deps)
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
      {/* Avatar */}
      <div className={`w-7 h-7 rounded-full shrink-0 flex items-center justify-center mt-0.5 ${
        isUser ? 'bg-blue-600' : 'bg-slate-700 border border-slate-600'
      }`}>
        {isUser ? <User size={13} className="text-white" /> : <Bot size={13} className="text-slate-300" />}
      </div>

      {/* Bubble */}
      <div className={`max-w-[75%] space-y-1 ${isUser ? 'items-end' : 'items-start'} flex flex-col`}>
        {/* Model label */}
        {!isUser && modelMeta && (
          <span className={`inline-flex items-center text-[10px] px-1.5 py-0.5 rounded border ${modelMeta.badge}`}>
            {modelMeta.label}
          </span>
        )}

        <div className={`relative px-4 py-3 rounded-2xl text-sm leading-relaxed ${
          isUser
            ? 'bg-blue-600 text-white rounded-tr-sm'
            : 'bg-slate-800 border border-slate-700 text-slate-300 rounded-tl-sm'
        }`}>
          {renderContent(msg.content)}

          {/* Copy button */}
          <button
            onClick={handleCopy}
            className="absolute -top-2 -right-2 opacity-0 group-hover:opacity-100 p-1 bg-slate-700 border border-slate-600 rounded-md transition-opacity"
          >
            {copied ? <Check size={10} className="text-emerald-400" /> : <Copy size={10} className="text-slate-400" />}
          </button>
        </div>

        {/* Metadata */}
        <div className="flex items-center gap-2 text-[10px] text-slate-600 px-1">
          <span>{new Date(msg.timestamp).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}</span>
          {msg.tokens && (
            <span>{msg.tokens.input}↑ {msg.tokens.output}↓ tok</span>
          )}
        </div>
      </div>
    </div>
  )
}

// ─── Typing indicator ─────────────────────────────────────────────────────────

function TypingIndicator({ model }: { model: ModelName }) {
  const meta = MODEL_OPTIONS.find((m) => m.value === model)
  return (
    <div className="flex gap-3">
      <div className="w-7 h-7 rounded-full shrink-0 flex items-center justify-center bg-slate-700 border border-slate-600 mt-0.5">
        <Bot size={13} className="text-slate-300" />
      </div>
      <div className="flex flex-col gap-1">
        {meta && (
          <span className={`inline-flex items-center text-[10px] px-1.5 py-0.5 rounded border w-fit ${meta.badge}`}>
            {meta.label}
          </span>
        )}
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
  const [messages, setMessages] = useState<ChatMessage[]>(INITIAL_MESSAGES)
  const [input, setInput] = useState('')
  const [selectedModel, setSelectedModel] = useState<ModelName>('auto')
  const [showModelPicker, setShowModelPicker] = useState(false)
  const [isTyping, setIsTyping] = useState(false)
  const bottomRef = useRef<HTMLDivElement>(null)
  const inputRef = useRef<HTMLTextAreaElement>(null)

  // WebSocket (connects to /ws/chat — proxied to backend)
  const wsUrl = typeof window !== 'undefined' ? `ws://${window.location.host}/ws/chat` : null
  const { status: wsStatus, send } = useWebSocket(wsUrl, {
    onMessage: useCallback((msg: WebSocketMessage) => {
      if (msg.type === 'chat_message') {
        const payload = msg.payload as ChatMessage
        setMessages((prev) => [...prev, payload])
        setIsTyping(false)
      }
    }, []),
  })

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages, isTyping])

  const handleSend = () => {
    const text = input.trim()
    if (!text) return

    const userMsg: ChatMessage = {
      id: `m-${Date.now()}`,
      role: 'user',
      content: text,
      timestamp: new Date().toISOString(),
    }

    setMessages((prev) => [...prev, userMsg])
    setInput('')
    setIsTyping(true)

    // Send over WebSocket if connected, otherwise simulate response
    if (wsStatus === 'connected') {
      send({
        type: 'chat_message',
        payload: { content: text, model: selectedModel },
        timestamp: new Date().toISOString(),
      })
    } else {
      // Simulate agent response when backend is offline
      setTimeout(() => {
        const simulatedReply: ChatMessage = {
          id: `m-${Date.now() + 1}`,
          role: 'agent',
          model: selectedModel === 'auto' ? 'sonnet' : selectedModel,
          content: `[Offline mode] I received your message: "${text}"\n\nThe backend is not connected. Start the AgentForge server to enable live responses.`,
          timestamp: new Date().toISOString(),
          tokens: { input: text.split(' ').length * 2, output: 32 },
        }
        setMessages((prev) => [...prev, simulatedReply])
        setIsTyping(false)
      }, 1200)
    }
  }

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      handleSend()
    }
  }

  const currentModelMeta = MODEL_OPTIONS.find((m) => m.value === selectedModel)!

  const StatusDot = () => (
    <span className={`w-2 h-2 rounded-full ${
      wsStatus === 'connected'    ? 'bg-emerald-500' :
      wsStatus === 'connecting'   ? 'bg-yellow-500 animate-pulse' :
      wsStatus === 'error'        ? 'bg-red-500' :
                                    'bg-slate-600'
    }`} />
  )

  return (
    <div className="flex flex-col h-screen animate-fade-in">
      {/* Header */}
      <div className="flex items-center justify-between px-6 py-3.5 border-b border-slate-700/80 bg-slate-900/80 backdrop-blur-sm shrink-0">
        <div>
          <h1 className="text-xl font-bold text-slate-100">Agent Chat</h1>
          <p className="text-xs text-slate-500">Interact with AgentForge agents</p>
        </div>
        <div className="flex items-center gap-3">
          <div className="flex items-center gap-1.5 text-xs text-slate-500">
            <StatusDot />
            {wsStatus === 'connected'  && <span className="text-emerald-400">Connected</span>}
            {wsStatus === 'connecting' && <span className="text-yellow-400 flex items-center gap-1"><Loader2 size={10} className="animate-spin" /> Connecting</span>}
            {wsStatus === 'error'      && <span className="text-red-400 flex items-center gap-1"><WifiOff size={10} /> Error</span>}
            {wsStatus === 'disconnected' && <span className="text-slate-500 flex items-center gap-1"><Wifi size={10} /> Offline</span>}
          </div>
          <div className="text-xs text-slate-600">
            {messages.filter((m) => m.role !== 'system').length} messages
          </div>
        </div>
      </div>

      {/* Messages */}
      <div className="flex-1 overflow-y-auto px-6 py-4 space-y-4">
        {messages.map((msg) => (
          <MessageBubble key={msg.id} msg={msg} />
        ))}
        {isTyping && <TypingIndicator model={selectedModel === 'auto' ? 'sonnet' : selectedModel} />}
        <div ref={bottomRef} />
      </div>

      {/* Input area */}
      <div className="shrink-0 px-6 py-4 border-t border-slate-700/80 bg-slate-900/80 backdrop-blur-sm">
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
            placeholder="Ask the agent anything… (Enter to send, Shift+Enter for newline)"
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
          Messages are processed by AI agents · Responses may not always be accurate
        </p>
      </div>
    </div>
  )
}
