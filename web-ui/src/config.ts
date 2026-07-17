/** Application configuration — reads from environment or uses defaults. */

export const config = {
  apiUrl: import.meta.env.VITE_API_URL || 'http://localhost:8000',
  sessionTimeoutMinutes: 30,
  maxHistoryMessages: 20,
}
