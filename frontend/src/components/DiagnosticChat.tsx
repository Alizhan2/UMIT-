import { useEffect, useRef, useState } from 'react'
import { Send, Bot, User, Loader2, X, MessageCircle } from 'lucide-react'
import clsx from 'clsx'
import { chatApi } from '../api/client'
import type { ChatMessage } from '../types'

interface DiagnosticChatProps {
  diagnosticId: string
  riskLevel: string
}

const QUICK_REPLIES = [
  'Что делать дальше?',
  'Объясни отклонения',
  'Каков прогноз?',
]

export const DiagnosticChat: React.FC<DiagnosticChatProps> = ({ diagnosticId, riskLevel }) => {
  const [open, setOpen] = useState(false)
  const [messages, setMessages] = useState<ChatMessage[]>([])
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(false)
  const bottomRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    if (open && messages.length === 0) {
      chatApi.getMessages(diagnosticId).then(setMessages)
    }
  }, [open, diagnosticId])

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  const send = async (text: string) => {
    if (!text.trim() || loading) return
    setInput('')
    setLoading(true)

    // Optimistic user message
    const userMsg: ChatMessage = {
      id: `temp-${Date.now()}`,
      role: 'user',
      content: text,
      created_at: new Date().toISOString(),
    }
    setMessages((m) => [...m, userMsg])

    try {
      const aiMsg = await chatApi.sendMessage(diagnosticId, text)
      setMessages((m) => [...m, aiMsg])
    } finally {
      setLoading(false)
    }
  }

  const borderColor = riskLevel === 'HIGH' ? 'border-red-500/40' :
    riskLevel === 'MEDIUM' ? 'border-amber-500/40' : 'border-emerald-500/40'

  return (
    <>
      {/* Float button */}
      {!open && (
        <button
          onClick={() => setOpen(true)}
          className={clsx(
            'fixed bottom-6 right-6 flex items-center gap-2 px-4 py-3 rounded-2xl text-sm font-medium text-white shadow-xl transition-all z-40',
            riskLevel === 'HIGH'
              ? 'bg-red-600 hover:bg-red-500 shadow-glow-red'
              : 'bg-primary-600 hover:bg-primary-500 shadow-glow-blue'
          )}
        >
          <MessageCircle size={18} />
          Спросить AI
        </button>
      )}

      {/* Chat panel */}
      {open && (
        <div className={clsx(
          'fixed bottom-6 right-6 w-96 h-[520px] bg-surface-800 border rounded-2xl flex flex-col shadow-2xl z-40 animate-slide-up',
          borderColor
        )}>
          {/* Header */}
          <div className="flex items-center justify-between px-4 py-3 border-b border-surface-700">
            <div className="flex items-center gap-2.5">
              <div className="w-7 h-7 rounded-lg bg-primary-600 flex items-center justify-center">
                <Bot size={14} className="text-white" />
              </div>
              <div>
                <p className="text-white text-sm font-semibold">Umit AI Ассистент</p>
                <p className="text-surface-600 text-xs">Контекст: текущий диагноз</p>
              </div>
            </div>
            <button
              onClick={() => setOpen(false)}
              className="p-1.5 rounded-lg text-surface-600 hover:text-white hover:bg-surface-700 transition-colors"
            >
              <X size={15} />
            </button>
          </div>

          {/* Messages */}
          <div className="flex-1 overflow-y-auto px-4 py-3 space-y-3">
            {messages.length === 0 && !loading && (
              <div className="flex flex-col items-center justify-center h-full text-center">
                <Bot className="w-10 h-10 text-surface-600 mb-2" />
                <p className="text-surface-600 text-sm">Задайте вопрос по результатам диагностики</p>
                <p className="text-surface-700 text-xs mt-1">Контекст анализа загружен</p>
              </div>
            )}

            {messages.map((msg) => (
              <div
                key={msg.id}
                className={clsx('flex gap-2.5', msg.role === 'user' ? 'flex-row-reverse' : 'flex-row')}
              >
                <div className={clsx(
                  'w-6 h-6 rounded-lg flex items-center justify-center shrink-0 mt-0.5',
                  msg.role === 'user' ? 'bg-primary-600' : 'bg-surface-700'
                )}>
                  {msg.role === 'user'
                    ? <User size={12} className="text-white" />
                    : <Bot size={12} className="text-primary-400" />}
                </div>
                <div className={clsx(
                  'max-w-[80%] rounded-xl px-3 py-2 text-sm leading-relaxed',
                  msg.role === 'user'
                    ? 'bg-primary-600 text-white'
                    : 'bg-surface-700 text-white/90'
                )}>
                  {msg.content}
                </div>
              </div>
            ))}

            {loading && (
              <div className="flex gap-2.5">
                <div className="w-6 h-6 rounded-lg bg-surface-700 flex items-center justify-center shrink-0">
                  <Bot size={12} className="text-primary-400" />
                </div>
                <div className="bg-surface-700 rounded-xl px-3 py-2.5 flex items-center gap-1.5">
                  <span className="w-1.5 h-1.5 rounded-full bg-surface-500 animate-bounce" style={{ animationDelay: '0ms' }} />
                  <span className="w-1.5 h-1.5 rounded-full bg-surface-500 animate-bounce" style={{ animationDelay: '150ms' }} />
                  <span className="w-1.5 h-1.5 rounded-full bg-surface-500 animate-bounce" style={{ animationDelay: '300ms' }} />
                </div>
              </div>
            )}
            <div ref={bottomRef} />
          </div>

          {/* Quick replies */}
          {messages.length === 0 && (
            <div className="px-4 pb-2 flex flex-wrap gap-1.5">
              {QUICK_REPLIES.map((q) => (
                <button
                  key={q}
                  onClick={() => send(q)}
                  className="text-xs px-2.5 py-1 bg-surface-700 hover:bg-surface-600 text-white rounded-lg transition-colors"
                >
                  {q}
                </button>
              ))}
            </div>
          )}

          {/* Input */}
          <div className="px-3 pb-3 pt-2 border-t border-surface-700">
            <div className="flex gap-2">
              <input
                value={input}
                onChange={(e) => setInput(e.target.value)}
                onKeyDown={(e) => e.key === 'Enter' && !e.shiftKey && send(input)}
                placeholder="Введите вопрос..."
                disabled={loading}
                className="flex-1 bg-surface-700 border border-surface-600 text-white text-sm rounded-xl px-3 py-2 focus:outline-none focus:border-primary-500 transition-colors placeholder:text-surface-600 disabled:opacity-50"
              />
              <button
                onClick={() => send(input)}
                disabled={!input.trim() || loading}
                className="p-2 bg-primary-600 hover:bg-primary-500 disabled:opacity-40 text-white rounded-xl transition-colors"
              >
                {loading ? <Loader2 size={16} className="animate-spin" /> : <Send size={16} />}
              </button>
            </div>
          </div>
        </div>
      )}
    </>
  )
}
