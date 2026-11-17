import { Navigate, Outlet, useLocation } from 'react-router-dom'
import useCustomerAuth from '../context/useCustomerAuth'

export default function CustomerProtectedRoute() {
  const {
    customer,
    loading,
    authError,
    isAuthenticated,
    refreshCustomer,
  } = useCustomerAuth()

  const location = useLocation()

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-slate-50">
        <div className="text-center">
          <div className="mx-auto h-10 w-10 animate-spin rounded-full border-4 border-blue-600 border-t-transparent" />
          <p className="mt-4 text-sm font-medium text-slate-600">
            Verifying customer session...
          </p>
        </div>
      </div>
    )
  }

  if (authError) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-slate-50 px-4">
        <div className="max-w-md text-center">
          <p className="text-sm text-red-700">{authError}</p>
          <button
            type="button"
            onClick={() => refreshCustomer().catch(() => {})}
            className="mt-4 rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700"
          >
            Retry
          </button>
        </div>
      </div>
    )
  }

  if (!isAuthenticated || !customer) {
    return (
      <Navigate
        to="/customer/login"
        replace
        state={{ from: location }}
      />
    )
  }

  return <Outlet />
}
