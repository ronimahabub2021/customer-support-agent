import {
  BrowserRouter,
  Navigate,
  Route,
  Routes,
  Link,
} from 'react-router-dom'

import './App.css'

import { AuthProvider } from './context/AuthContext'
import { CustomerAuthProvider } from './context/CustomerAuthContext'
import ProtectedRoute from './components/ProtectedRoute'
import CustomerProtectedRoute from './components/CustomerProtectedRoute'

import LoginPage from './pages/LoginPage'
import CustomerLoginPage from './pages/CustomerLoginPage'
import CustomerRegisterPage from './pages/CustomerRegisterPage'
import CustomerChatPage from './pages/CustomerChatPage'
import CustomerAccountPage from './pages/CustomerAccountPage'

import DashboardLayout from './layouts/DashboardLayout'
import DashboardPage from './pages/DashboardPage'
import CustomersPage from './pages/CustomersPage'
import OrdersPage from './pages/OrdersPage'
import AdminsPage from './pages/AdminsPage'
import AuditLogsPage from './pages/AuditLogsPage'
import SupportPage from './pages/SupportPage'

function AccessDeniedPage() {
  return (
    <main className="flex min-h-screen items-center justify-center bg-slate-50 px-4">
      <div className="w-full max-w-md rounded-xl bg-white p-8 text-center shadow-sm">
        <h1 className="text-2xl font-bold text-red-600">
          Access Denied
        </h1>

        <p className="mt-3 text-sm text-slate-600">
          You do not have permission to access this page.
        </p>

        <Link
          to="/login"
          className="mt-6 inline-block rounded-lg bg-blue-600 px-5 py-2.5 text-sm font-medium text-white hover:bg-blue-700"
        >
          Return to Login
        </Link>
      </div>
    </main>
  )
}

export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <CustomerAuthProvider>
        <Routes>
          {/* Public Routes */}

          <Route path="/login" element={<LoginPage />} />

          <Route
            path="/customer/login"
            element={<CustomerLoginPage />}
          />

          <Route
            path="/customer/register"
            element={<CustomerRegisterPage />}
          />

          <Route
            path="/chat"
            element={<CustomerChatPage />}
          />

          {/* Protected Customer Routes */}

          <Route element={<CustomerProtectedRoute />}>
            <Route
              path="/customer/account"
              element={<CustomerAccountPage />}
            />
          </Route>

          <Route
            path="/access-denied"
            element={<AccessDeniedPage />}
          />

          {/* Protected Admin Routes */}

          <Route element={<ProtectedRoute />}>
            <Route element={<DashboardLayout />}>

              {/* Dashboard: Admin and Super Admin */}

              <Route
                element={
                  <ProtectedRoute
                    allowedRoles={['admin', 'super_admin']}
                  />
                }
              >
                <Route
                  path="/dashboard"
                  element={<DashboardPage />}
                />

                <Route
                  path="/admin-management"
                  element={<AdminsPage />}
                />

                <Route
                  path="/audit-logs"
                  element={<AuditLogsPage />}
                />
              </Route>

              {/* Customer and Order Pages */}

              <Route
                path="/customers"
                element={<CustomersPage />}
              />

              <Route
                path="/orders"
                element={<OrdersPage />}
              />

              <Route
                path="/support"
                element={<SupportPage />}
              />

            </Route>
          </Route>

          {/* Default Routes */}

          <Route
            path="/"
            element={<Navigate to="/dashboard" replace />}
          />

          <Route
            path="*"
            element={<Navigate to="/dashboard" replace />}
          />

        </Routes>
              </CustomerAuthProvider>
      </AuthProvider>
    </BrowserRouter>
  )
}
