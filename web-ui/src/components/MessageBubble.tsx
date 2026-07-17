/** Individual message bubble for user or assistant. */

import { SourceBadges } from './SourceBadges'
import { DisplayMessage } from '../hooks/useChat'

interface MessageBubbleProps {
  message: DisplayMessage
}

export function MessageBubble({ message }: MessageBubbleProps) {
  const isUser = message.role === 'user'

  return (
    <div className={`flex items-start gap-3 px-4 py-3 ${isUser ? 'flex-row-reverse' : ''}`}>
      {/* Avatar */}
      <div
        className={`w-8 h-8 rounded-full flex items-center justify-center flex-shrink-0 ${
          isUser ? 'bg-green-100' : 'bg-blue-100'
        }`}
      >
        <span className={`text-sm font-medium ${isUser ? 'text-green-600' : 'text-blue-600'}`}>
          {isUser ? 'You' : 'AI'}
        </span>
      </div>

      {/* Message content */}
      <div className={`max-w-[75%] ${isUser ? 'text-right' : ''}`}>
        <div
          className={`rounded-lg px-4 py-3 ${
            isUser
              ? 'bg-green-50 border border-green-200'
              : message.isError
              ? 'bg-red-50 border border-red-200'
              : 'bg-gray-100 border border-gray-200'
          }`}
        >
          <p className={`text-sm whitespace-pre-wrap ${message.isError ? 'text-red-700' : 'text-gray-800'}`}>
            {message.content}
          </p>
        </div>

        {/* Source badges for assistant messages */}
        {!isUser && message.toolsUsed && <SourceBadges tools={message.toolsUsed} />}
      </div>
    </div>
  )
}
