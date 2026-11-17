import { Link, useNavigate } from 'react-router-dom'
import useCustomerAuth from '../context/useCustomerAuth'

export default function CustomerAccountPage() {
  const { customer, logout } = useCustomerAuth()
  const navigate = useNavigate()

  function handleLogout() {
    logout()
    navigate('/customer/login', { replace: true })
  }

  const fullName = customer?.full_name || 'Customer'
  const email = customer?.email || 'Not available'

  return (
    <main className="min-h-screen bg-slate-50 px-4 py-10">
      <div className="mx-auto max-w-3xl">

        <header className="mb-8 flex items-center justify-between">
          <div>
            <h1 className="text-2xl font-bold text-slate-900">
              My Account
            </h1>
            <p className="mt-1 text-sm text-slate-500">
              Manage your ShopBD customer account.
            </p>
          </div>

          <button
            type="button"
            onClick={handleLogout}
            className="rounded-lg bg-red-600 px-4 py-2 text-sm font-medium text-white hover:bg-red-700"
          >
            Logout
          </button>
        </header>

        <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">

          <div className="mb-6 flex items-center gap-4">
            <div className="flex h-16 w-16 items-center justify-center rounded-full bg-blue-100 text-2xl font-bold text-blue-700">
              {fullName.charAt(0).toUpperCase()}
            </div>

            <div>
              <h2 className="text-xl font-semibold text-slate-900">
                {fullName}
              </h2>

              <p className="text-sm text-slate-500">
                Registered Customer
              </p>
            </div>
          </div>

          <div className="border-t border-slate-200 pt-5">
            <h3 className="mb-4 text-lg font-semibold text-slate-800">
              Account Information
            </h3>

            <div className="space-y-4">
              <div>
                <p className="text-xs font-medium uppercase text-slate-500">
                  Full Name
                </p>
                <p className="mt-1 text-sm font-medium text-slate-900">
                  {fullName}
                </p>
              </div>

              <div>
                <p className="text-xs font-medium uppercase text-slate-500">
                  Email Address
                </p>
                <p className="mt-1 text-sm font-medium text-slate-900">
                  {email}
                </p>
              </div>
            </div>
          </div>
        </section>

        <div className="mt-6">
          <Link
            to="/chat"
            className="inline-flex items-center rounded-lg bg-blue-600 px-5 py-2.5 text-sm font-medium text-white hover:bg-blue-700"
          >
            Go to Customer Chat
          </Link>
        </div>

      </div>
    </main>
  )
}
