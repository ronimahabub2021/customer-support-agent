import { useCallback, useEffect, useState } from 'react'
import CustomerAuthContext from './customer-auth-context'
import customerAuthService from '../services/customerAuthService'

export function CustomerAuthProvider({ children }) {
  const [customer, setCustomer] = useState(null)
  const [loading, setLoading] = useState(true)
  const [authError, setAuthError] = useState('')

  const refreshCustomer = useCallback(async () => {
    setAuthError('')

    if (!customerAuthService.isAuthenticated()) {
      setCustomer(null)
      return null
    }

    try {
      const currentCustomer =
        await customerAuthService.getCurrentCustomer()

      setCustomer(currentCustomer)
      return currentCustomer
    } catch (error) {
      const status = error.response?.status

      // Clear the token only when the server rejects authentication.
      if (status === 401 || status === 403) {
        customerAuthService.logout()
        setCustomer(null)
      } else {
        setAuthError(
          'Unable to verify your customer session. Please try again.'
        )
      }

      throw error
    }
  }, [])

  useEffect(() => {
    let active = true

    async function initializeCustomerAuth() {
      if (!customerAuthService.isAuthenticated()) {
        if (active) {
          setCustomer(null)
          setLoading(false)
        }
        return
      }

      try {
        const currentCustomer =
          await customerAuthService.getCurrentCustomer()

        if (active) {
          setCustomer(currentCustomer)
          setAuthError('')
        }
      } catch (error) {
        const status = error.response?.status

        if (!active) return

        if (status === 401 || status === 403) {
          customerAuthService.logout()
          setCustomer(null)
        } else {
          // Keep the token if the server is temporarily unavailable.
          setAuthError(
            'Unable to verify your customer session. Please try again.'
          )
        }
      } finally {
        if (active) {
          setLoading(false)
        }
      }
    }

    initializeCustomerAuth()

    return () => {
      active = false
    }
  }, [])

  const login = useCallback(async (email, password) => {
    setAuthError('')

    // Step 1: Authenticate credentials.
    // Preserve existing session if credentials are rejected.
    await customerAuthService.login(email, password)

    // Step 2: Verify the newly authenticated session.
    try {
      const currentCustomer =
        await customerAuthService.getCurrentCustomer()

      setCustomer(currentCustomer)
      return currentCustomer
    } catch (error) {
      const status = error.response?.status

      if (status === 401 || status === 403) {
        customerAuthService.logout()
        setCustomer(null)
      } else {
        setAuthError(
          'Unable to verify your customer session. Please try again.'
        )
      }

      throw error
    }
  }, [])

  const logout = useCallback(() => {
    customerAuthService.logout()
    setCustomer(null)
    setAuthError('')
  }, [])

  const isAuthenticated = Boolean(customer)

  const value = {
    customer,
    loading,
    authError,
    isAuthenticated,
    login,
    logout,
    refreshCustomer,
  }

  return (
    <CustomerAuthContext.Provider value={value}>
      {children}
    </CustomerAuthContext.Provider>
  )
}
