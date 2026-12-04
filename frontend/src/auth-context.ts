import { createContext, useContext } from 'react'
import type { UserProfile } from './api'

export type AuthContextValue = {
  user: UserProfile | null
  signIn: (username: string, password: string) => Promise<void>
  signOut: () => void
}

export const AuthContext = createContext<AuthContextValue | null>(null)

export function useAuth() {
  const context = useContext(AuthContext)
  if (!context) throw new Error('AuthProvider is required.')
  return context
}
