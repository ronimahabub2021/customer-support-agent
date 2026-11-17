import customerApi, {
  setCustomerAccessToken,
  clearCustomerAccessToken,
  hasCustomerAccessToken,
} from './customerApi'

const customerAuthService = {
  // Customer registration
  async register(fullName, email, password) {
    const response = await customerApi.post('/auth/register', {
      full_name: fullName.trim(),
      email: email.trim(),
      password,
    })

    return response.data
  },

  // Customer login
  async login(email, password) {
    const response = await customerApi.post('/auth/login', {
      email: email.trim(),
      password,
    })

    const { access_token, ...customer } = response.data

    if (!access_token) {
      throw new Error('Customer authentication token was not returned.')
    }

    setCustomerAccessToken(access_token)

    return {
      access_token,
      customer,
    }
  },

  // Get authenticated customer profile
  async getCurrentCustomer() {
    const response = await customerApi.get('/auth/me')
    return response.data
  },

  // Customer logout
  logout() {
    clearCustomerAccessToken()
  },

  // Check customer authentication
  isAuthenticated() {
    return hasCustomerAccessToken()
  },
}

export default customerAuthService
