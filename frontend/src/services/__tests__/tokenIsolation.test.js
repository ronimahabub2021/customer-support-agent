import { describe, it, expect, beforeEach } from 'vitest'

import api from '../api'
import customerApi from '../customerApi'

import authService from '../authService'
import customerAuthService from '../customerAuthService'

describe('Admin and Customer Token Isolation', () => {
  beforeEach(() => {
    localStorage.clear()
  })

  it('attaches only the admin token to admin API requests', async () => {
    localStorage.setItem('admin_access_token', 'admin-test-token')
    localStorage.setItem('customer_access_token', 'customer-test-token')

    const interceptor = api.interceptors.request.handlers[0].fulfilled

    const config = await interceptor({
      headers: {},
    })

    expect(config.headers.Authorization)
      .toBe('Bearer admin-test-token')
  })

  it('attaches only the customer token to customer API requests', async () => {
    localStorage.setItem('admin_access_token', 'admin-test-token')
    localStorage.setItem('customer_access_token', 'customer-test-token')

    const interceptor = customerApi.interceptors.request.handlers[0].fulfilled

    const config = await interceptor({
      headers: {},
    })

    expect(config.headers.Authorization)
      .toBe('Bearer customer-test-token')
  })

  it('does not attach admin token to customer requests', async () => {
    localStorage.setItem('admin_access_token', 'admin-test-token')

    const interceptor = customerApi.interceptors.request.handlers[0].fulfilled

    const config = await interceptor({
      headers: {},
    })

    expect(config.headers.Authorization).toBeUndefined()
  })

  it('does not attach customer token to admin requests', async () => {
    localStorage.setItem('customer_access_token', 'customer-test-token')

    const interceptor = api.interceptors.request.handlers[0].fulfilled

    const config = await interceptor({
      headers: {},
    })

    expect(config.headers.Authorization).toBeUndefined()
  })

  it('admin logout does not remove customer token', () => {
    localStorage.setItem('admin_access_token', 'admin-test-token')
    localStorage.setItem('customer_access_token', 'customer-test-token')

    authService.logout()

    expect(localStorage.getItem('admin_access_token')).toBeNull()

    expect(localStorage.getItem('customer_access_token'))
      .toBe('customer-test-token')
  })

  it('customer logout does not remove admin token', () => {
    localStorage.setItem('admin_access_token', 'admin-test-token')
    localStorage.setItem('customer_access_token', 'customer-test-token')

    customerAuthService.logout()

    expect(localStorage.getItem('customer_access_token')).toBeNull()

    expect(localStorage.getItem('admin_access_token'))
      .toBe('admin-test-token')
  })

  it('admin HTTP 401 response does not remove customer token', async () => {
    localStorage.setItem('admin_access_token', 'admin-test-token')
    localStorage.setItem('customer_access_token', 'customer-test-token')

    const interceptor = api.interceptors.response.handlers[0].rejected

    await expect(
      interceptor({
        config: { url: '/admin/orders' },
        response: { status: 401 },
      })
    ).rejects.toBeDefined()

    expect(localStorage.getItem('admin_access_token')).toBeNull()

    expect(localStorage.getItem('customer_access_token'))
      .toBe('customer-test-token')
  })

  it('preserves the existing admin token after login HTTP 401', async () => {
    localStorage.setItem('admin_access_token', 'existing-admin-token')
    localStorage.setItem('customer_access_token', 'customer-test-token')

    const interceptor = api.interceptors.response.handlers[0].rejected

    await expect(
      interceptor({
        config: { url: '/admin/auth/login' },
        response: { status: 401 },
      })
    ).rejects.toBeDefined()

    expect(localStorage.getItem('admin_access_token'))
      .toBe('existing-admin-token')

    expect(localStorage.getItem('customer_access_token'))
      .toBe('customer-test-token')
  })

  it('preserves the admin token for login URLs with trailing slash and query string', async () => {
    localStorage.setItem('admin_access_token', 'existing-admin-token')

    const interceptor = api.interceptors.response.handlers[0].rejected

    await expect(
      interceptor({
        config: { url: '/admin/auth/login/?next=dashboard' },
        response: { status: 401 },
      })
    ).rejects.toBeDefined()

    expect(localStorage.getItem('admin_access_token'))
      .toBe('existing-admin-token')
  })

})
