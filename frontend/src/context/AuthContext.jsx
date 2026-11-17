import {
  useCallback,
  useEffect,
  useState,
} from 'react'

import AuthContext from './auth-context'
import authService from '../services/authService'

const SESSION_ERROR =
  'Unable to verify your admin session. Please try again.'

export function AuthProvider({ children }) {
  const [admin, setAdmin] = useState(null)
  const [loading, setLoading] = useState(true)
  const [authError, setAuthError] = useState('')

  const refreshAdmin = useCallback(async () => {
    setAuthError('')

    if (!authService.isAuthenticated()) {
      setAdmin(null)
      return null
    }

    try {
      const currentAdmin = await authService.getCurrentAdmin()

      setAdmin(currentAdmin)
      setAuthError('')

      return currentAdmin
    } catch (error) {
      const status = error?.response?.status

      if (status === 401 || status === 403) {
        authService.logout()
        setAdmin(null)
        setAuthError('')
      } else {
        // Keep the stored token when the server is temporarily unavailable.
        setAdmin(null)
        setAuthError(SESSION_ERROR)
      }

      throw error
    }
  }, [])

  useEffect(() => {
    let active = true

    const initializeAuth = async () => {
      if (!authService.isAuthenticated()) {
        if (active) {
          setAdmin(null)
          setLoading(false)
        }
        return
      }

      try {
        const currentAdmin =
          await authService.getCurrentAdmin()

        if (active) {
          setAdmin(currentAdmin)
          setAuthError('')
        }
      } catch (error) {
        if (!active) return

        const status = error?.response?.status

        if (status === 401 || status === 403) {
          authService.logout()
          setAdmin(null)
          setAuthError('')
        } else {
          // Keep the token and offer a retry instead of redirecting to login.
          setAdmin(null)
          setAuthError(SESSION_ERROR)
        }
      } finally {
        if (active) {
          setLoading(false)
        }
      }
    }

    initializeAuth()

    return () => {
      active = false
    }
  }, [])

  const login = useCallback(async (email, password) => {
    setAuthError('')

    const result = await authService.login(email, password)

    setAdmin(result.admin)

    return result.admin
  }, [])

  const logout = useCallback(() => {
    authService.logout()
    setAdmin(null)
    setAuthError('')
  }, [])

  const isAuthenticated = Boolean(admin)

  const value = {
    admin,
    loading,
    authError,
    isAuthenticated,
    login,
    logout,
    refreshAdmin,
  }

  return (
    <AuthContext.Provider value={value}>
      {children}
    </AuthContext.Provider>
  )
}
