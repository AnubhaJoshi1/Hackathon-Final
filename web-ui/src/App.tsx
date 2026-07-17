/** CMDB Insight Chat Agent — Main App */

import { LoginPage } from './components/LoginPage'
import { ChatWindow } from './components/ChatWindow'
import { AIDisclosure } from './components/AIDisclosure'
import { useAuth } from './hooks/useAuth'
import { useChat } from './hooks/useChat'

function App() {
  const { isAuthenticated, username, token, login, logout } = useAuth()
  const { messages, isLoading, send, clearSession } = useChat(token ?? undefined)

  if (!isAuthenticated) {
    return <LoginPage onLogin={login} />
  }

  return (
    <div className="h-screen flex flex-col bg-white">
      {/* AI Disclosure Banner */}
      <AIDisclosure />

      {/* Header */}
      <header className="flex items-center justify-between px-4 py-2 border-b border-gray-200 bg-white">
        <div className="flex items-center gap-2">
          <h1 className="text-lg font-semibold text-gray-800">CMDB Insight</h1>
          <span className="text-xs text-gray-400">Chat Agent</span>
        </div>
        <div className="flex items-center gap-3">
          <span className="text-sm text-gray-500">{username}</span>
          <button
            onClick={clearSession}
            className="text-xs text-gray-500 hover:text-gray-700 px-2 py-1 rounded border border-gray-200 hover:bg-gray-50"
          >
            Clear Chat
          </button>
          <button
            onClick={() => { clearSession(); logout(); }}
            className="text-xs text-red-500 hover:text-red-700 px-2 py-1 rounded border border-red-200 hover:bg-red-50"
          >
            Logout
          </button>
        </div>
      </header>

      {/* Chat Window */}
      <main className="flex-1 overflow-hidden">
        <ChatWindow messages={messages} isLoading={isLoading} onSend={send} />
      </main>
    </div>
  )
}

export default App
