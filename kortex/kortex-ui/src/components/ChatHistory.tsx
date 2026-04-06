import { useState, useEffect, useRef } from 'react'
import { api } from '../api/client'
import { ChatMessageResponse } from '../types'
import { User, Bot, Trash2, Clock } from 'lucide-react'

export function ChatHistory() {
  const [messages, setMessages] = useState<ChatMessageResponse[]>([])
  const scrollRef = useRef<HTMLDivElement>(null)

  const fetchHistory = async () => {
    try {
      const response: any = await api.getChatHistory()
      if (response && response.messages) {
        setMessages(response.messages)
      }
    } catch (err) {
      console.error('Failed to fetch chat history', err)
    }
  }

  useEffect(() => {
    fetchHistory()
    const interval = setInterval(fetchHistory, 5000) // Poll every 5 seconds
    return () => clearInterval(interval)
  }, [])

  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight
    }
  }, [messages])

  const clearHistory = async () => {
    if (!confirm('Are you sure you want to clear the chat history?')) return
    try {
      await api.clearChatHistory()
      setMessages([])
    } catch (err) {
      console.error('Failed to clear history', err)
    }
  }

  return (
    <div className="flex flex-col h-full bg-black/20 rounded-lg border border-white/5 overflow-hidden backdrop-blur-sm">
      <div className="flex items-center justify-between p-3 border-b border-white/5 bg-white/5">
        <div className="flex items-center gap-2 text-cyan-400">
          <Bot size={18} />
          <span className="text-sm font-semibold uppercase tracking-wider">Assistant Log</span>
        </div>
        <button 
          onClick={clearHistory}
          className="p-1.5 rounded-md hover:bg-red-500/20 hover:text-red-400 text-gray-400 transition-all"
          title="Clear History"
        >
          <Trash2 size={16} />
        </button>
      </div>

      <div 
        ref={scrollRef}
        className="flex-1 overflow-y-auto p-4 space-y-4 scroll-smooth custom-scrollbar"
      >
        {messages.length === 0 ? (
          <div className="flex flex-col items-center justify-center h-full text-gray-500 space-y-2 opacity-50">
            <Clock size={32} />
            <p className="text-xs italic">No recent activity found. Click kortex.bat to start chatting!</p>
          </div>
        ) : (
          messages.map((msg) => (
            <div 
              key={msg.id} 
              className={`flex gap-3 ${msg.role === 'user' ? 'flex-row-reverse' : ''}`}
            >
              <div className={`p-2 rounded-lg h-fit ${msg.role === 'user' ? 'bg-cyan-500/20 text-cyan-400' : 'bg-purple-500/20 text-purple-400'}`}>
                {msg.role === 'user' ? <User size={16} /> : <Bot size={16} />}
              </div>
              <div className={`flex flex-col max-w-[85%] ${msg.role === 'user' ? 'items-end' : ''}`}>
                <div className={`px-3 py-2 rounded-2xl text-sm leading-relaxed ${
                  msg.role === 'user' 
                    ? 'bg-cyan-600/20 text-cyan-100 rounded-tr-none border border-cyan-500/10' 
                    : 'bg-white/5 text-gray-200 rounded-tl-none border border-white/5'
                }`}>
                  {msg.content}
                </div>
                <span className="text-[10px] text-gray-500 mt-1 px-1">
                  {new Date(msg.timestamp).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
                </span>
              </div>
            </div>
          ))
        )}
      </div>
    </div>
  )
}
