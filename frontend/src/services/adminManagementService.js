import api from './api'

const adminManagementService = {
  async getAdmins({
    limit = 50,
    offset = 0,
    role,
    is_active,
    search,
  } = {}) {
    const params = {
      limit,
      offset,
    }

    if (role && role !== 'all') {
      params.role = role
    }

    if (typeof is_active === 'boolean') {
      params.is_active = is_active
    }

    if (search?.trim()) {
      params.search = search.trim()
    }

    const response = await api.get('/admin/management', {
      params,
    })

    return response.data
  },

  async createAdmin(adminData) {
    const response = await api.post(
      '/admin/management',
      adminData
    )

    return response.data
  },

  async updateAdmin(adminId, updateData) {
    const response = await api.patch(
      `/admin/management/${encodeURIComponent(adminId)}`,
      updateData
    )

    return response.data
  },

  async deactivateAdmin(adminId) {
    const response = await api.delete(
      `/admin/management/${encodeURIComponent(adminId)}`
    )

    return response.data
  },
}

export default adminManagementService
