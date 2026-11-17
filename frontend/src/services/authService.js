
import api from './api'

const TOKEN_KEY = 'admin_access_token'

const authService = {
  // Admin login
  async login(email, password) {
    const response = await api.post('/admin/auth/login', {
      email: email.trim(),
      password,
    })

    const { access_token, ...admin } = response.data

    if (!access_token) {
      throw new Error('Authentication token was not returned.')
    }

    localStorage.setItem(TOKEN_KEY, access_token)

    return {
      access_token,
      admin,
    }
  },

  // Get currently authenticated admin
  async getCurrentAdmin() {
    const response = await api.get('/admin/auth/me')
    return response.data
  },

  // Client-side logout
  logout() {
    localStorage.removeItem(TOKEN_KEY)
  },

  // Check whether a token exists
  isAuthenticated() {
    return Boolean(localStorage.getItem(TOKEN_KEY))
  },
}

export default authService
