/** Chat state management hook. */

import { useState, useCallback, useRef, useEffect } from 'react'
import { sendMessage, ChatMessage, ChatResponse } from '../services/api'
import { config } from '../config'

export interface DisplayMessage {
  id: string
  role: 'user' | 'assistant'
  content: string
  toolsUsed?: string[]
  isError?: boolean
  timestamp: Date
}

export function useChat(token?: string) {
  const [messages, setMessages] = useState<DisplayMessage[]>([])
  const [isLoading, setIsLoading] = useState(false)
  const lastActivityRef = useRef<Date>(new Date())
  const timeoutRef = useRef<ReturnType<typeof setTimeout> | null>(null)

  // Session timeout: clear messages after inactivity
  useEffect(() => {
    const checkTimeout = () => {
      const now = new Date()
      const elapsed = (now.getTime() - lastActivityRef.current.getTime()) / 1000 / 60
      if (elapsed >= config.sessionTimeoutMinutes && messages.length > 0) {
        setMessages([])
      }
    }

    timeoutRef.current = setInterval(checkTimeout, 60000) // Check every minute
    return () => {
      if (timeoutRef.current) clearInterval(timeoutRef.current)
    }
  }, [messages.length])

  const send = useCallback(async (userMessage: string) => {
    if (!userMessage.trim() || isLoading) return

    lastActivityRef.current = new Date()

    // Add user message to display
    const userMsg: DisplayMessage = {
      id: crypto.randomUUID(),
      role: 'user',
      content: userMessage,
      timestamp: new Date(),
    }
    setMessages(prev => [...prev, userMsg])
    setIsLoading(true)

    // Build conversation history for API
    const history: ChatMessage[] = messages.map(m => ({
      role: m.role,
      content: m.content,
    }))

    try {
      const response: ChatResponse = await sendMessage(userMessage, history, token)

      const botMsg: DisplayMessage = {
        id: crypto.randomUUID(),
        role: 'assistant',
        content: response.response || response.message || 'No response received.',
        toolsUsed: response.tools_used,
        isError: !!response.error,
        timestamp: new Date(),
      }
      setMessages(prev => [...prev, botMsg])
    } catch (error) {
      const errorMsg: DisplayMessage = {
        id: crypto.randomUUID(),
        role: 'assistant',
        content: 'Unable to connect to the agent. Please check if the server is running.',
        isError: true,
        timestamp: new Date(),
      }
      setMessages(prev => [...prev, errorMsg])
    } finally {
      setIsLoading(false)
    }
  }, [messages, isLoading, token])

  const clearSession = useCallback(() => {
    setMessages([])
  }, [])

  return { messages, isLoading, send, clearSession }
}
