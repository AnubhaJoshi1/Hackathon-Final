/** Main chat window — message list + input. */

import { useRef, useEffect } from 'react'
import { MessageBubble } from './MessageBubble'
import { ChatInput } from './ChatInput'
import { LoadingIndicator } from './LoadingIndicator'
import { DisplayMessage } from '../hooks/useChat'

interface ChatWindowProps {
  messages: DisplayMessage[]
  isLoading: boolean
  onSend: (message: string) => void
}

export function ChatWindow({ messages, isLoading, onSend }: ChatWindowProps) {
  const messagesEndRef = useRef<HTMLDivElement>(null)

  // Auto-scroll to bottom on new messages
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages, isLoading])

  return (
    <div className="flex flex-col h-full">
      {/* Messages area */}
      <div className="flex-1 overflow-y-auto">
        {messages.length === 0 ? (
          <div className="flex items-center justify-center h-full text-gray-400">
            <div className="text-center px-4">
              <h2 className="text-lg font-medium text-gray-600 mb-2">CMDB Insight</h2>
              <p className="text-sm max-w-md">
                Ask me about your technology landscape — licenses, contracts, vendors,
                applications, and cost optimisation opportunities.
              </p>
              <div className="mt-4 space-y-2 text-xs text-gray-400">
                <p>Try: "What's our exposure to Oracle?"</p>
                <p>Try: "Show me non-compliant licenses"</p>
                <p>Try: "Which contracts expire in the next 90 days?"</p>
              </div>
            </div>
          </div>
        ) : (
          <div className="py-4">
            {messages.map(msg => (
              <MessageBubble key={msg.id} message={msg} />
            ))}
            {isLoading && <LoadingIndicator />}
            <div ref={messagesEndRef} />
          </div>
        )}
      </div>

      {/* Input area */}
      <ChatInput onSend={onSend} disabled={isLoading} />
    </div>
  )
}
