import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'
import { api, getToken, setToken, setUnauthorizedHandler } from './api'

const AuthContext = createContext(null)

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null)
  // If a saved token exists we first ask the server who it belongs to.
  const [loading, setLoading] = useState(Boolean(getToken()))

  const logout = useCallback(() => {
    setToken(null)
    setUser(null)
  }, [])

  useEffect(() => {
    setUnauthorizedHandler(logout)
  }, [logout])

  useEffect(() => {
    if (!getToken()) return
    api
      .me()
      .then(setUser)
      .catch(() => {}) // a 401 already logs out through the handler above
      .finally(() => setLoading(false))
  }, [])

  const login = useCallback(async (username, password) => {
    const { access_token } = await api.login(username, password)
    setToken(access_token)
    setUser(await api.me())
  }, [])

  // Reloads the user, for example after a new recovery code was made.
  const refresh = useCallback(async () => {
    if (!getToken()) return
    try {
      setUser(await api.me())
    } catch {
      /* a 401 already logs out through the handler above */
    }
  }, [])

  const value = useMemo(
    () => ({ user, loading, login, logout, refresh }),
    [user, loading, login, logout, refresh],
  )
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth() {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider')
  return ctx
}
