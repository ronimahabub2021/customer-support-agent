
import api from './api'

const auditLogService = {
  async getAuditLogs({
    limit = 50,
    offset = 0,
    admin_id,
    action,
    entity_type,
  } = {}) {
    const params = {
      limit,
      offset,
    }

    if (admin_id?.trim()) {
      params.admin_id = admin_id.trim()
    }

    if (action?.trim() && action !== 'all') {
      params.action = action.trim()
    }

    if (entity_type?.trim() && entity_type !== 'all') {
      params.entity_type = entity_type.trim()
    }

    const response = await api.get(
      '/admin/management/audit-logs',
      { params }
    )

    return response.data
  },
}

export default auditLogService
