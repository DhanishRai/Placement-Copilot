import { createContext, useContext, useEffect, useState } from 'react'
import { authService } from '../services/auth'

const AuthContext = createContext(null)

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null)
  const [loading, setLoading] = useState(true)
  const [restoreError, setRestoreError] = useState('')

  useEffect(() => {
    let active = true
    async function restore() {
      try {
        const currentUser = await authService.getCurrentUser()
        if (active) setUser(currentUser)
      } catch {
        if (active) setRestoreError('Your session could not be checked. Sign in again or refresh to retry.')
      } finally {
        if (active) setLoading(false)
      }
    }
    restore()
    return () => { active = false }
  }, [])

  async function authenticate(method, credentials) {
    await method(credentials)
    const currentUser = await authService.getCurrentUser()
    if (!currentUser) throw new Error('A signed-in session could not be confirmed.')
    setRestoreError('')
    setUser(currentUser)
  }

  async function logout() {
    await authService.logout()
    setUser(null)
  }

  return <AuthContext.Provider value={{
    user, loading, restoreError, logout,
    login: credentials => authenticate(authService.login, credentials),
    signup: credentials => authenticate(authService.signup, credentials),
  }}>{children}</AuthContext.Provider>
}

export function useAuth() {
  const auth = useContext(AuthContext)
  if (!auth) throw new Error('useAuth requires an AuthProvider.')
  return auth
}
