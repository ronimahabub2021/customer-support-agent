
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
  fireEvent,
} from '@testing-library/react'

import {
  MemoryRouter,
  Routes,
  Route,
  useLocation,
} from 'react-router-dom'

import CustomerProtectedRoute from '../CustomerProtectedRoute'

const mockUseCustomerAuth = vi.fn()

vi.mock('../../context/useCustomerAuth', () => ({
  default: () => mockUseCustomerAuth(),
}))

function CustomerLoginTestPage() {
  const location = useLocation()

  return (
    <div>
      <h1>Customer Login</h1>

      <p data-testid="redirect-path">
        {location.state?.from?.pathname || ''}
      </p>

      <p data-testid="redirect-search">
        {location.state?.from?.search || ''}
      </p>
    </div>
  )
}

function renderCustomerProtectedRoute(
  authState,
  initialPath = '/customer/account'
) {
  mockUseCustomerAuth.mockReturnValue(authState)

  return render(
    <MemoryRouter initialEntries={[initialPath]}>
      <Routes>
        <Route element={<CustomerProtectedRoute />}>
          <Route
            path="/customer/account"
            element={<h1>Customer Account</h1>}
          />
        </Route>

        <Route
          path="/customer/login"
          element={<CustomerLoginTestPage />}
        />
      </Routes>
    </MemoryRouter>
  )
}

describe('Customer ProtectedRoute', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it('shows loading while customer authentication is being verified', () => {
    renderCustomerProtectedRoute({
      customer: null,
      loading: true,
      authError: '',
      isAuthenticated: false,
      refreshCustomer: vi.fn(),
    })

    expect(
      screen.getByText('Verifying customer session...')
    ).toBeInTheDocument()

    expect(
      screen.queryByText('Customer Account')
    ).not.toBeInTheDocument()
  })

  it('redirects unauthenticated customers to customer login', () => {
    renderCustomerProtectedRoute({
      customer: null,
      loading: false,
      authError: '',
      isAuthenticated: false,
      refreshCustomer: vi.fn(),
    })

    expect(
      screen.getByText('Customer Login')
    ).toBeInTheDocument()
  })

  it('preserves the original URL when redirecting to customer login', () => {
    renderCustomerProtectedRoute(
      {
        customer: null,
        loading: false,
        authError: '',
        isAuthenticated: false,
        refreshCustomer: vi.fn(),
      },
      '/customer/account?tab=orders'
    )

    expect(
      screen.getByTestId('redirect-path')
    ).toHaveTextContent('/customer/account')

    expect(
      screen.getByTestId('redirect-search')
    ).toHaveTextContent('?tab=orders')
  })

  it('allows authenticated customers to access their account', () => {
    renderCustomerProtectedRoute({
      customer: {
        id: 1,
        full_name: 'Test Customer',
        email: 'customer@example.com',
      },
      loading: false,
      authError: '',
      isAuthenticated: true,
      refreshCustomer: vi.fn(),
    })

    expect(
      screen.getByText('Customer Account')
    ).toBeInTheDocument()
  })

  it('does not allow access when customer profile is missing', () => {
    renderCustomerProtectedRoute({
      customer: null,
      loading: false,
      authError: '',
      isAuthenticated: true,
      refreshCustomer: vi.fn(),
    })

    expect(
      screen.getByText('Customer Login')
    ).toBeInTheDocument()

    expect(
      screen.queryByText('Customer Account')
    ).not.toBeInTheDocument()
  })

  it('shows authentication error and retry button', () => {
    renderCustomerProtectedRoute({
      customer: null,
      loading: false,
      authError:
        'Unable to verify your customer session. Please try again.',
      isAuthenticated: false,
      refreshCustomer: vi.fn(),
    })

    expect(
      screen.getByText(
        'Unable to verify your customer session. Please try again.'
      )
    ).toBeInTheDocument()

    expect(
      screen.getByRole('button', { name: 'Retry' })
    ).toBeInTheDocument()

    expect(
      screen.queryByText('Customer Account')
    ).not.toBeInTheDocument()
  })

  it('calls refreshCustomer when retry button is clicked', () => {
    const refreshCustomer = vi.fn().mockResolvedValue({
      id: 1,
      email: 'customer@example.com',
    })

    renderCustomerProtectedRoute({
      customer: null,
      loading: false,
      authError:
        'Unable to verify your customer session. Please try again.',
      isAuthenticated: false,
      refreshCustomer,
    })

    fireEvent.click(
      screen.getByRole('button', { name: 'Retry' })
    )

    expect(refreshCustomer).toHaveBeenCalledTimes(1)
  })
})
