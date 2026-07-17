/** API client for the Chat Agent backend. */

import { config } from '../config'

export interface ChatMessage {
  role: 'user' | 'assistant'
  content: string
}

export interface ChatResponse {
  response?: string
  tools_used?: string[]
  error?: string
  message?: string
}

/**
 * Send a message to the chat agent API.
 */
export async function sendMessage(
  message: string,
  conversationHistory: ChatMessage[],
  token?: string
): Promise<ChatResponse> {
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
  }

  if (token) {
    headers['Authorization'] = `Bearer ${token}`
  }

  const response = await fetch(`${config.apiUrl}/chat`, {
    method: 'POST',
    headers,
    body: JSON.stringify({
      message,
      conversation_history: conversationHistory.slice(-config.maxHistoryMessages),
    }),
  })

  if (!response.ok && response.status !== 200) {
    const errorData = await response.json().catch(() => null)
    return {
      error: 'request_failed',
      message: errorData?.message || `Request failed with status ${response.status}`,
    }
  }

  return response.json()
}

/**
 * Health check for the API.
 */
export async function checkHealth(): Promise<boolean> {
  try {
    const response = await fetch(`${config.apiUrl}/health`)
    return response.ok
  } catch {
    return false
  }
}
