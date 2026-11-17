import api from './api'

const supportService = {
  async getConversations({
    status,
    limit = 50,
    offset = 0,
  } = {}) {
    const params = {
      limit,
      offset,
    }

    if (status && status !== 'all') {
      params.status = status
    }

    const response = await api.get(
      '/admin/support/conversations',
      { params }
    )

    return response.data
  },

  async getConversationDetails(conversationId) {
    const response = await api.get(
      `/admin/support/conversations/${encodeURIComponent(conversationId)}`
    )

    return response.data
  },

  async getMessages(conversationId, {
    limit = 50,
    offset = 0,
  } = {}) {
    const response = await api.get(
      `/admin/support/conversations/${encodeURIComponent(conversationId)}/messages`,
      {
        params: {
          limit,
          offset,
        },
      }
    )

    return response.data
  },

  async sendMessage(conversationId, content) {
    const response = await api.post(
      `/admin/support/conversations/${encodeURIComponent(conversationId)}/messages`,
      { content }
    )

    return response.data
  },

  async assignConversation(conversationId, adminId) {
    const response = await api.patch(
      `/admin/support/conversations/${encodeURIComponent(conversationId)}/assign`,
      { admin_id: adminId }
    )

    return response.data
  },

  async updateStatus(conversationId, status) {
    const response = await api.patch(
      `/admin/support/conversations/${encodeURIComponent(conversationId)}/status`,
      { status }
    )

    return response.data
  },

  async updatePriority(conversationId, priority) {
    const response = await api.patch(
      `/admin/support/conversations/${encodeURIComponent(conversationId)}/priority`,
      { priority }
    )

    return response.data
  },
}

export default supportService
