import axios from 'axios'

const CUSTOMER_TOKEN_KEY = 'customer_access_token'

const customerApi = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000',
  headers: {
    'Content-Type': 'application/json',
  },
  timeout: 30000,
})

// Attach only the customer JWT.
// Never read or attach the admin_access_token here.
customerApi.interceptors.request.use(
  (config) => {
    const token = localStorage.getItem(CUSTOMER_TOKEN_KEY)

    if (token) {
      config.headers.Authorization = `Bearer ${token}`
    }

    return config
  },
  (error) => Promise.reject(error)
)

export function setCustomerAccessToken(token) {
  if (!token || typeof token !== 'string') {
    throw new Error('A valid customer access token is required.')
  }

  localStorage.setItem(CUSTOMER_TOKEN_KEY, token)
}

export function clearCustomerAccessToken() {
  localStorage.removeItem(CUSTOMER_TOKEN_KEY)
}

export function hasCustomerAccessToken() {
  return Boolean(localStorage.getItem(CUSTOMER_TOKEN_KEY))
}

export default customerApi
