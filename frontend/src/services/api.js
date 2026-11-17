
import axios from 'axios'

const api = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000',
  headers: {
    'Content-Type': 'application/json',
  },
  timeout: 15000,
})

// Attach admin JWT token to protected requests
api.interceptors.request.use(
  (config) => {
    const token = localStorage.getItem('admin_access_token')

    if (token) {
      config.headers.Authorization = `Bearer ${token}`
    }

    return config
  },
  (error) => Promise.reject(error)
)

// Handle expired or invalid authentication
api.interceptors.response.use(
  (response) => response,
  (error) => {
    const requestUrl = error.config?.url || ''
    const normalizedUrl = requestUrl
      .split('?')[0]
      .replace(/\/+$/, '')

    const isAdminLoginRequest =
      normalizedUrl.endsWith('/admin/auth/login')

    if (
      error.response?.status === 401 &&
      !isAdminLoginRequest
    ) {
      localStorage.removeItem('admin_access_token')
    }

    return Promise.reject(error)
  }
)

export default api
