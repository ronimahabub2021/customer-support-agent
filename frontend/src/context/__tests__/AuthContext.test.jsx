
import {
  describe,
  it,
  expect,
  vi,
  beforeEach,
} from 'vitest'

import {
  render,
  screen,
  waitFor,
  fireEvent,
} from '@testing-library/react'

import { AuthProvider } from '../AuthContext'
import useAuth from '../useAuth'
import authService from '../../services/authService'

vi.mock('../../services/authService', () => ({
  default: {
    isAuthenticated: vi.fn(),
    getCurrentAdmin: vi.fn(),
    login: vi.fn(),
    logout: vi.fn(),
  },
}))

function AuthTestConsumer() {
  const {
    admin,
    loading,
    isAuthenticated,
    authError,
    logout,
    refreshAdmin,
  } = useAuth()

  return (
    <div>
      <p data-testid="loading">{String(loading)}</p>

      <p data-testid="authenticated">
        {String(isAuthenticated)}
      </p>

      <p data-testid="admin-email">
        {admin?.email || 'No Admin'}
      </p>

      <p data-testid="auth-error">{authError}</p>

      <button onClick={refreshAdmin}>
        Retry Session
      </button>

      <button onClick={logout}>
        Logout
      </button>
    </div>
  )
}

function renderAuthProvider() {
  return render(
    <AuthProvider>
      <AuthTestConsumer />
    </AuthProvider>
  )
}

describe('Admin AuthProvider', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it('does not verify a session when no admin token exists', async () => {
    authService.isAuthenticated.mockReturnValue(false)

    renderAuthProvider()

    await waitFor(() => {
      expect(screen.getByTestId('loading'))
        .toHaveTextContent('false')
    })

    expect(authService.getCurrentAdmin)
      .not.toHaveBeenCalled()

    expect(screen.getByTestId('authenticated'))
      .toHaveTextContent('false')
  })

  it('restores an authenticated admin session', async () => {
    authService.isAuthenticated.mockReturnValue(true)

    authService.getCurrentAdmin.mockResolvedValue({
      id: 1,
      email: 'admin@example.com',
      role: 'admin',
    })

    renderAuthProvider()

    expect(await screen.findByText('admin@example.com'))
      .toBeInTheDocument()

    expect(screen.getByTestId('authenticated'))
      .toHaveTextContent('true')

    expect(authService.logout)
      .not.toHaveBeenCalled()
  })

  it('clears an invalid admin session after HTTP 401', async () => {
    authService.isAuthenticated.mockReturnValue(true)

    authService.getCurrentAdmin.mockRejectedValue({
      response: {
        status: 401,
      },
    })

    renderAuthProvider()

    await waitFor(() => {
      expect(authService.logout)
        .toHaveBeenCalledTimes(1)
    })

    expect(screen.getByTestId('authenticated'))
      .toHaveTextContent('false')

    expect(screen.getByTestId('admin-email'))
      .toHaveTextContent('No Admin')
  })

  it('clears an invalid admin session after HTTP 403', async () => {
    authService.isAuthenticated.mockReturnValue(true)

    authService.getCurrentAdmin.mockRejectedValue({
      response: {
        status: 403,
      },
    })

    renderAuthProvider()

    await waitFor(() => {
      expect(authService.logout)
        .toHaveBeenCalledTimes(1)
    })

    expect(screen.getByTestId('authenticated'))
      .toHaveTextContent('false')
  })

  it('preserves the admin session after a network error', async () => {
    authService.isAuthenticated.mockReturnValue(true)

    authService.getCurrentAdmin.mockRejectedValue(
      new Error('Network Error')
    )

    renderAuthProvider()

    await waitFor(() => {
      expect(screen.getByTestId('loading'))
        .toHaveTextContent('false')
    })

    expect(authService.logout)
      .not.toHaveBeenCalled()

    expect(screen.getByTestId('authenticated'))
      .toHaveTextContent('false')

    expect(screen.getByTestId('admin-email'))
      .toHaveTextContent('No Admin')

    expect(screen.getByTestId('auth-error'))
      .toHaveTextContent('Unable to verify your admin session.')
  })

  it('preserves the admin token and shows recovery after HTTP 500', async () => {
    authService.isAuthenticated.mockReturnValue(true)

    authService.getCurrentAdmin.mockRejectedValue({
      response: { status: 500 },
    })

    renderAuthProvider()

    await waitFor(() => {
      expect(screen.getByTestId('auth-error'))
        .toHaveTextContent('Unable to verify your admin session.')
    })

    expect(authService.logout).not.toHaveBeenCalled()
    expect(screen.getByTestId('authenticated'))
      .toHaveTextContent('false')
  })

  it('restores the admin session when retry succeeds', async () => {
    authService.isAuthenticated.mockReturnValue(true)

    authService.getCurrentAdmin
      .mockRejectedValueOnce(new Error('Network Error'))
      .mockResolvedValueOnce({
        id: 1,
        email: 'admin@example.com',
        role: 'admin',
      })

    renderAuthProvider()

    await waitFor(() => {
      expect(screen.getByTestId('auth-error'))
        .toHaveTextContent('Unable to verify your admin session.')
    })

    fireEvent.click(
      screen.getByRole('button', { name: 'Retry Session' })
    )

    expect(await screen.findByText('admin@example.com'))
      .toBeInTheDocument()

    expect(screen.getByTestId('auth-error'))
      .toBeEmptyDOMElement()

    expect(screen.getByTestId('authenticated'))
      .toHaveTextContent('true')

    expect(authService.logout).not.toHaveBeenCalled()
  })

  it('allows the admin to logout explicitly', async () => {
    authService.isAuthenticated.mockReturnValue(true)

    authService.getCurrentAdmin.mockResolvedValue({
      id: 1,
      email: 'admin@example.com',
      role: 'admin',
    })

    renderAuthProvider()

    await screen.findByText('admin@example.com')

   fireEvent.click(
        screen.getByRole('button', { name: 'Logout' })
    )

    expect(authService.logout)
      .toHaveBeenCalledTimes(1)

    expect(screen.getByTestId('authenticated'))
      .toHaveTextContent('false')
  })
})
