
import api from './api'

const customerService = {
  async getCustomers({
    limit = 10,
    offset = 0,
    is_active,
    search,
  } = {}) {
    const params = { limit, offset }

    if (typeof is_active === 'boolean') {
      params.is_active = is_active
    }

    if (search?.trim()) {
      params.search = search.trim()
    }

    const response = await api.get('/admin/customers', {
      params,
    })

    return response.data
  },

  async getCustomerDetails(customerId) {
    const response = await api.get(
      `/admin/customers/${encodeURIComponent(customerId)}`
    )

    return response.data
  },

  async updateCustomerStatus(customerId, isActive) {
    const response = await api.patch(
      `/admin/customers/${encodeURIComponent(customerId)}/status`,
      {
        is_active: isActive,
      }
    )

    return response.data
  },
}

export default customerService
