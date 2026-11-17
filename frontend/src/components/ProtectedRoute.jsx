import { useState } from 'react'
import { Navigate, Outlet, useLocation } from 'react-router-dom'
import useAuth from '../context/useAuth'

export default function ProtectedRoute({ allowedRoles }) {
  const {
    admin,
    isAuthenticated,
    loading,
    authError,
    refreshAdmin,
  } = useAuth()

  const location = useLocation()
  const [retrying, setRetrying] = useState(false)

  const handleRetry = async () => {
    if (retrying || typeof refreshAdmin !== 'function') {
      return
    }

    setRetrying(true)

    try {
      await refreshAdmin()
    } catch {
      // AuthContext maintains the recovery error.
    } finally {
      setRetrying(false)
    }
  }

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-slate-50">
        <div className="text-center">
          <div className="mx-auto h-10 w-10 animate-spin rounded-full border-4 border-blue-600 border-t-transparent" />

          <p className="mt-4 text-sm font-medium text-slate-600">
            Verifying admin session...
          </p>
        </div>
      </div>
    )
  }

  // Temporary verification errors must not destroy
  // an otherwise recoverable stored admin session.
  if (authError) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-slate-50 px-4">
        <div className="w-full max-w-md rounded-xl border border-slate-200 bg-white p-8 text-center shadow-sm">
          <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-full bg-amber-100 text-amber-700">
            <span className="text-2xl" aria-hidden="true">
              !
            </span>
          </div>

          <h1 className="mt-5 text-xl font-bold text-slate-900">
            Admin Session Verification Failed
          </h1>

          <p
            className="mt-3 text-sm leading-6 text-slate-600"
            role="alert"
            aria-live="polite"
          >
            {authError}
          </p>

          <button
            type="button"
            onClick={handleRetry}
            disabled={retrying}
            className="mt-6 w-full rounded-lg bg-blue-600 px-4 py-3 text-sm font-semibold text-white transition hover:bg-blue-700 disabled:cursor-not-allowed disabled:opacity-60"
          >
            {retrying ? 'Retrying...' : 'Retry Session'}
          </button>

          <p className="mt-4 text-xs text-slate-500">
            Your saved admin session has been preserved.
          </p>
        </div>
      </div>
    )
  }

  // Reject unauthenticated users.
  if (!isAuthenticated || !admin) {
    return (
      <Navigate
        to="/login"
        replace
        state={{ from: location }}
      />
    )
  }

  // Preserve existing role-based access control.
  if (
    allowedRoles &&
    !allowedRoles.includes(admin.role)
  ) {
    return <Navigate to="/access-denied" replace />
  }

  return <Outlet />
}
