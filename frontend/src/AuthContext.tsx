import { useCallback, useEffect, useRef, useState, type ReactNode } from 'react'
import { login, setApiSession, type UserProfile } from './api'
import { AuthContext } from './auth-context'

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<UserProfile | null>(null)
  const pending = useRef<AbortController | null>(null)

  const signOut = useCallback(() => {
    pending.current?.abort()
    pending.current = null
    setApiSession(null, null)
    setUser(null)
  }, [])

  useEffect(() => () => {
    pending.current?.abort()
    setApiSession(null, null)
  }, [])

  const signIn = useCallback(async (username: string, password: string) => {
    pending.current?.abort()
    const controller = new AbortController()
    pending.current = controller
    try {
      const session = await login(username, password, controller.signal)
      if (controller.signal.aborted) return
      setApiSession(session.token, signOut)
      setUser(session.user)
    } finally {
      if (pending.current === controller) pending.current = null
    }
  }, [signOut])

  return <AuthContext.Provider value={{ user, signIn, signOut }}>{children}</AuthContext.Provider>
}
