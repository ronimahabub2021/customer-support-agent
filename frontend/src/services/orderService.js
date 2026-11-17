import api from './api'

const orderService = {
  async getOrders({
    limit = 10,
    offset = 0,
    status,
    search,
  } = {}) {
    const params = {
      limit,
      offset,
    }

    if (status && status !== 'all') {
      params.status = status
    }

    if (search?.trim()) {
      params.search = search.trim()
    }

    const response = await api.get('/admin/orders', {
      params,
    })

    return response.data
  },

  async getOrderDetails(orderId) {
    const response = await api.get(
      `/admin/orders/${encodeURIComponent(orderId)}`
    )

    return response.data
  },
}

export default orderService
