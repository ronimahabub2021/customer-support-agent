import api from './api'

const dashboardService = {
  async getSummary(recentLimit = 5) {
    const response = await api.get('/admin/dashboard/summary', {
      params: {
        recent_limit: recentLimit,
      },
    })

    return response.data
  },
}

export default dashboardService
