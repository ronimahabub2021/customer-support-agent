import { describe, it, expect, vi, beforeEach } from 'vitest'
import {
  render,
  screen,
  fireEvent,
  waitFor,
} from '@testing-library/react'
import {
  MemoryRouter,
  Routes,
  Route,
  useLocation,
} from 'react-router-dom'

import ProtectedRoute from '../ProtectedRoute'

const mockUseAuth = vi.fn()

vi.mock('../../context/useAuth', () => ({
  default: () => mockUseAuth(),
}))

function AdminLoginTestPage() {
  const location = useLocation()

  return (
    <>
      <h1>Admin Login</h1>

      <p data-testid="return-path">
        {location.state?.from?.pathname || 'no-return-path'}
      </p>
    </>
  )
}

function renderProtectedRoute(authState, allowedRoles) {
  mockUseAuth.mockReturnValue(authState)

  return render(
    <MemoryRouter initialEntries={['/dashboard']}>
      <Routes>
        <Route element={<ProtectedRoute allowedRoles={allowedRoles} />}>
          <Route
            path="/dashboard"
            element={<h1>Admin Dashboard</h1>}
          />
        </Route>

        <Route
          path="/login"
          element={<AdminLoginTestPage />}
        />

        <Route
          path="/access-denied"
          element={<h1>Access Denied</h1>}
        />
      </Routes>
    </MemoryRouter>
  )
}

describe('Admin ProtectedRoute', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it('shows loading while authentication is being verified', () => {
    renderProtectedRoute({
      admin: null,
      loading: true,
      isAuthenticated: false,
    })

    expect(
      screen.getByText('Verifying admin session...')
    ).toBeInTheDocument()

    expect(
      screen.queryByText('Admin Dashboard')
    ).not.toBeInTheDocument()
  })

  it('redirects unauthenticated users to admin login', () => {
    renderProtectedRoute({
      admin: null,
      loading: false,
      isAuthenticated: false,
    })

    expect(
      screen.getByText('Admin Login')
    ).toBeInTheDocument()
  })

  it('allows authenticated admins to access dashboard', () => {
    renderProtectedRoute({
      admin: { role: 'admin' },
      loading: false,
      isAuthenticated: true,
    })

    expect(
      screen.getByText('Admin Dashboard')
    ).toBeInTheDocument()
  })

  it('allows super admins to access dashboard', () => {
    renderProtectedRoute(
      {
        admin: { role: 'super_admin' },
        loading: false,
        isAuthenticated: true,
      },
      ['admin', 'super_admin']
    )

    expect(
      screen.getByText('Admin Dashboard')
    ).toBeInTheDocument()
  })

  it('blocks support users from restricted dashboard routes', () => {
    renderProtectedRoute(
      {
        admin: { role: 'support' },
        loading: false,
        isAuthenticated: true,
      },
      ['admin', 'super_admin']
    )

    expect(
      screen.getByText('Access Denied')
    ).toBeInTheDocument()
  })

  it('does not render dashboard when admin profile is missing', () => {
    renderProtectedRoute({
      admin: null,
      loading: false,
      isAuthenticated: true,
    })

    expect(
      screen.getByText('Admin Login')
    ).toBeInTheDocument()
  })

  it('preserves the original destination after login redirect', () => {
    renderProtectedRoute({
      admin: null,
      loading: false,
      isAuthenticated: false,
    })

    expect(
      screen.getByText('Admin Login')
    ).toBeInTheDocument()

    expect(
      screen.getByTestId('return-path')
    ).toHaveTextContent('/dashboard')
  })

  it('shows recovery UI instead of redirecting after a temporary session error', () => {
    mockUseAuth.mockReturnValue({
      admin: null,
      loading: false,
      isAuthenticated: false,
      authError: 'Unable to verify your admin session. Please try again.',
      refreshAdmin: vi.fn(),
    })

    render(
      <MemoryRouter initialEntries={['/dashboard']}>
        <Routes>
          <Route element={<ProtectedRoute />}>
            <Route
              path="/dashboard"
              element={<h1>Admin Dashboard</h1>}
            />
          </Route>

          <Route path="/login" element={<h1>Admin Login</h1>} />
        </Routes>
      </MemoryRouter>
    )

    expect(
      screen.getByText('Admin Session Verification Failed')
    ).toBeInTheDocument()

    expect(
      screen.getByRole('alert')
    ).toHaveTextContent('Unable to verify your admin session.')

    expect(
      screen.getByRole('button', { name: 'Retry Session' })
    ).toBeInTheDocument()

    expect(
      screen.queryByText('Admin Login')
    ).not.toBeInTheDocument()
  })

  it('calls refreshAdmin when the retry button is clicked', async () => {
    const refreshAdmin = vi.fn().mockResolvedValue({
      id: 1,
      role: 'admin',
    })

    mockUseAuth.mockReturnValue({
      admin: null,
      loading: false,
      isAuthenticated: false,
      authError: 'Unable to verify your admin session. Please try again.',
      refreshAdmin,
    })

    render(
      <MemoryRouter initialEntries={['/dashboard']}>
        <Routes>
          <Route element={<ProtectedRoute />}>
            <Route
              path="/dashboard"
              element={<h1>Admin Dashboard</h1>}
            />
          </Route>
        </Routes>
      </MemoryRouter>
    )

    fireEvent.click(
      screen.getByRole('button', { name: 'Retry Session' })
    )

    await waitFor(() => {
      expect(refreshAdmin).toHaveBeenCalledTimes(1)
    })
  })

})
