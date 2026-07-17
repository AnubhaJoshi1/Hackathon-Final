/** Simplified auth hook for prototype.
 *
 * In production, this would integrate with Cognito/Entra ID.
 * For the prototype, it's a simple username-based mock.
 */

import { useState, useCallback } from 'react'

export interface AuthState {
  isAuthenticated: boolean
  username: string | null
  token: string | null
}

export function useAuth() {
  const [auth, setAuth] = useState<AuthState>(() => {
    // Check sessionStorage for existing session
    const stored = sessionStorage.getItem('cmdb-insight-auth')
    if (stored) {
      return JSON.parse(stored)
    }
    return { isAuthenticated: false, username: null, token: null }
  })

  const login = useCallback((username: string) => {
    // Mock auth — in production this would be Cognito OIDC flow
    const mockToken = `mock-jwt-${username}-${Date.now()}`
    const newAuth: AuthState = {
      isAuthenticated: true,
      username,
      token: mockToken,
    }
    setAuth(newAuth)
    sessionStorage.setItem('cmdb-insight-auth', JSON.stringify(newAuth))
  }, [])

  const logout = useCallback(() => {
    setAuth({ isAuthenticated: false, username: null, token: null })
    sessionStorage.removeItem('cmdb-insight-auth')
  }, [])

  return { ...auth, login, logout }
}
