
import customerApi, {
  hasCustomerAccessToken,
} from './customerApi'

const SESSION_KEY = 'customer_chat_session'

function getStoredSession() {
  try {
    const raw = localStorage.getItem(SESSION_KEY)

    if (!raw) {
      return null
    }

    return JSON.parse(raw)
  } catch {
    localStorage.removeItem(SESSION_KEY)
    return null
  }
}

function saveSession(session) {
  localStorage.setItem(SESSION_KEY, JSON.stringify(session))
}

export function getChatSession() {
  return getStoredSession()
}

export function clearChatSession() {
  localStorage.removeItem(SESSION_KEY)
}

function prepareSession() {
  const authenticated = hasCustomerAccessToken()
  const session = getStoredSession()

  // Do not reuse a guest session after customer authentication.
  if (authenticated && session?.type === 'guest') {
    clearChatSession()
    return null
  }

  // Do not reuse a customer session after customer logout.
  if (!authenticated && session?.type === 'customer') {
    clearChatSession()
    return null
  }

  return session
}

const customerChatService = {
  async getChatHistory() {
    const authenticated = hasCustomerAccessToken()
    const session = prepareSession()

    // Do not create a new session just to retrieve history.
    if (!session?.session_id) {
      return []
    }

    const headers = {}

    if (!authenticated) {
      if (!session.session_token) {
        throw new Error(
          'Guest session token is missing. Please start a new chat.'
        )
      }

      headers['X-Chat-Session-Token'] = session.session_token
    }

    const response = await customerApi.get('/chat/history', {
      params: {
        session_id: session.session_id,
      },
      headers,
    })

    return response.data.messages || []
  },

  async sendMessage(message) {
    const cleanMessage = message?.trim()

    if (!cleanMessage) {
      throw new Error('Message cannot be empty.')
    }

    const authenticated = hasCustomerAccessToken()
    const session = prepareSession()

    const payload = {
      message: cleanMessage,
    }

    if (session?.session_id) {
      payload.session_id = session.session_id
    }

    if (!authenticated && session?.session_token) {
      payload.session_token = session.session_token
    }

    const response = await customerApi.post('/chat', payload)
    const data = response.data

    if (!data.session_id) {
      throw new Error('The server did not return a chat session ID.')
    }

    saveSession({
      type: authenticated ? 'customer' : 'guest',
      session_id: data.session_id,
      session_token: authenticated
        ? null
        : (data.session_token ?? session?.session_token ?? null),
    })

    return data
  },

  async requestHandoff(message) {
    const cleanMessage = message?.trim()

    if (!cleanMessage) {
      throw new Error('Handoff message cannot be empty.')
    }

    const authenticated = hasCustomerAccessToken()
    const session = prepareSession()

    if (!session?.session_id) {
      throw new Error('Start a chat before requesting support.')
    }

    const payload = {
      session_id: session.session_id,
      message: cleanMessage,
    }

    if (!authenticated) {
      if (!session.session_token) {
        throw new Error(
          'Guest session token is missing. Please start a new chat.'
        )
      }

      payload.session_token = session.session_token
    }

    const response = await customerApi.post('/chat/handoff', payload)

    return response.data
  },
}

export default customerChatService
