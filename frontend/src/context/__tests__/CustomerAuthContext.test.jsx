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

import { CustomerAuthProvider } from '../CustomerAuthContext'
import useCustomerAuth from '../useCustomerAuth'
import customerAuthService from '../../services/customerAuthService'

vi.mock('../../services/customerAuthService', () => ({
  default: {
    isAuthenticated: vi.fn(),
    getCurrentCustomer: vi.fn(),
    login: vi.fn(),
    logout: vi.fn(),
  },
}))

function CustomerAuthTestConsumer() {
  const {
    customer,
    loading,
    authError,
    isAuthenticated,
    login,
    logout,
  } = useCustomerAuth()

  const handleLogin = async () => {
    try {
      await login('customer@example.com', 'password123')
    } catch {
      // Error is exposed through authError or the rejected promise.
    }
  }

  return (
    <div>
      <p data-testid="loading">{String(loading)}</p>

      <p data-testid="authenticated">
        {String(isAuthenticated)}
      </p>

      <p data-testid="customer-email">
        {customer?.email || 'No Customer'}
      </p>

      <p data-testid="auth-error">{authError}</p>

      <button onClick={handleLogin}>
        Login
      </button>

      <button onClick={logout}>
        Logout
      </button>
    </div>
  )
}

function renderCustomerAuthProvider() {
  return render(
    <CustomerAuthProvider>
      <CustomerAuthTestConsumer />
    </CustomerAuthProvider>
  )
}

describe('Customer AuthProvider', () => {
  beforeEach(() => {
    vi.clearAllMocks()

    localStorage.clear()

    customerAuthService.isAuthenticated
      .mockReturnValue(false)

    customerAuthService.login
      .mockResolvedValue({})

    customerAuthService.getCurrentCustomer
      .mockResolvedValue({
        customer_id: 1,
        email: 'customer@example.com',
        full_name: 'Test Customer',
      })

    customerAuthService.logout.mockImplementation(() => {
      localStorage.removeItem('customer_access_token')
    })
  })

  it('does not verify a session when no customer token exists', async () => {
    renderCustomerAuthProvider()

    await waitFor(() => {
      expect(screen.getByTestId('loading'))
        .toHaveTextContent('false')
    })

    expect(customerAuthService.getCurrentCustomer)
      .not.toHaveBeenCalled()

    expect(screen.getByTestId('authenticated'))
      .toHaveTextContent('false')
  })

  it('sets the customer profile after successful login', async () => {
    renderCustomerAuthProvider()

    fireEvent.click(
      screen.getByRole('button', { name: 'Login' })
    )

    await waitFor(() => {
      expect(screen.getByTestId('customer-email'))
        .toHaveTextContent('customer@example.com')
    })

    expect(customerAuthService.login)
      .toHaveBeenCalledWith(
        'customer@example.com',
        'password123'
      )

    expect(customerAuthService.getCurrentCustomer)
      .toHaveBeenCalledTimes(1)

    expect(screen.getByTestId('authenticated'))
      .toHaveTextContent('true')

    expect(customerAuthService.logout)
      .not.toHaveBeenCalled()
  })

  it('does not destroy an existing session when login credentials are rejected', async () => {
    customerAuthService.isAuthenticated
      .mockReturnValue(true)

    customerAuthService.getCurrentCustomer
      .mockResolvedValue({
        customer_id: 1,
        email: 'existing@example.com',
      })

    customerAuthService.login
      .mockRejectedValue({
        response: { status: 401 },
      })

    renderCustomerAuthProvider()

    expect(await screen.findByText('existing@example.com'))
      .toBeInTheDocument()

    fireEvent.click(
      screen.getByRole('button', { name: 'Login' })
    )

    await waitFor(() => {
      expect(customerAuthService.login)
        .toHaveBeenCalledTimes(1)
    })

    expect(customerAuthService.logout)
      .not.toHaveBeenCalled()

    expect(screen.getByTestId('customer-email'))
      .toHaveTextContent('existing@example.com')
  })

  it('clears an invalid customer session after profile HTTP 401', async () => {
    customerAuthService.login
      .mockResolvedValue({})

    customerAuthService.getCurrentCustomer
      .mockRejectedValue({
        response: { status: 401 },
      })

    renderCustomerAuthProvider()

    fireEvent.click(
      screen.getByRole('button', { name: 'Login' })
    )

    await waitFor(() => {
      expect(customerAuthService.logout)
        .toHaveBeenCalledTimes(1)
    })

    expect(screen.getByTestId('authenticated'))
      .toHaveTextContent('false')

    expect(screen.getByTestId('customer-email'))
      .toHaveTextContent('No Customer')
  })

  it('clears an inactive customer session after profile HTTP 403', async () => {
    customerAuthService.getCurrentCustomer
      .mockRejectedValue({
        response: { status: 403 },
      })

    renderCustomerAuthProvider()

    fireEvent.click(
      screen.getByRole('button', { name: 'Login' })
    )

    await waitFor(() => {
      expect(customerAuthService.logout)
        .toHaveBeenCalledTimes(1)
    })

    expect(screen.getByTestId('authenticated'))
      .toHaveTextContent('false')
  })

  it('preserves the customer session after a network error', async () => {
    customerAuthService.isAuthenticated
      .mockReturnValue(true)

    customerAuthService.getCurrentCustomer
      .mockRejectedValue(new Error('Network Error'))

    renderCustomerAuthProvider()

    await waitFor(() => {
      expect(screen.getByTestId('loading'))
        .toHaveTextContent('false')
    })

    expect(customerAuthService.logout)
      .not.toHaveBeenCalled()

    expect(screen.getByTestId('auth-error'))
      .toHaveTextContent('Unable to verify your customer session')
  })

  it('preserves the customer session after HTTP 500', async () => {
    customerAuthService.isAuthenticated
      .mockReturnValue(true)

    customerAuthService.getCurrentCustomer
      .mockRejectedValue({
        response: { status: 500 },
      })

    renderCustomerAuthProvider()

    await waitFor(() => {
      expect(screen.getByTestId('loading'))
        .toHaveTextContent('false')
    })

    expect(customerAuthService.logout)
      .not.toHaveBeenCalled()

    expect(screen.getByTestId('auth-error'))
      .toHaveTextContent('Unable to verify your customer session')
  })

  it('does not remove the admin token when customer authentication fails', async () => {
    localStorage.setItem(
      'admin_access_token',
      'valid-admin-token'
    )

    customerAuthService.login
      .mockResolvedValue({})

    customerAuthService.getCurrentCustomer
      .mockRejectedValue({
        response: { status: 401 },
      })

    renderCustomerAuthProvider()

    fireEvent.click(
      screen.getByRole('button', { name: 'Login' })
    )

    await waitFor(() => {
      expect(customerAuthService.logout)
        .toHaveBeenCalledTimes(1)
    })

    expect(localStorage.getItem('admin_access_token'))
      .toBe('valid-admin-token')
  })

  it('allows explicit customer logout without removing the admin token', async () => {
    localStorage.setItem(
      'customer_access_token',
      'valid-customer-token'
    )

    localStorage.setItem(
      'admin_access_token',
      'valid-admin-token'
    )

    customerAuthService.isAuthenticated
      .mockReturnValue(true)

    renderCustomerAuthProvider()

    await waitFor(() => {
      expect(screen.getByTestId('loading'))
        .toHaveTextContent('false')
    })

    fireEvent.click(
      screen.getByRole('button', { name: 'Logout' })
    )

    expect(customerAuthService.logout)
      .toHaveBeenCalledTimes(1)

    expect(localStorage.getItem('customer_access_token'))
      .toBeNull()

    expect(localStorage.getItem('admin_access_token'))
      .toBe('valid-admin-token')
  })
})
