
import { useEffect, useState } from 'react'
import customerChatService from '../services/customerChatService'

export default function CustomerChatPage() {
  const [messages, setMessages] = useState([])
  const [message, setMessage] = useState('')
  const [loading, setLoading] = useState(false)
  const [historyLoading, setHistoryLoading] = useState(true)
  const [handoffLoading, setHandoffLoading] = useState(false)
  const [error, setError] = useState('')
  const [handoffStatus, setHandoffStatus] = useState('')

  // Restore previous conversation when the page loads.
  useEffect(() => {
    let active = true

    async function loadChatHistory() {
      try {
        const history = await customerChatService.getChatHistory()

        if (!active) return

        setMessages(
          history.map((item, index) => ({
            id: `history-${item.role}-${index}`,
            sender: item.role === 'assistant' ? 'assistant' : 'user',
            text: item.content,
          }))
        )
      } catch (err) {
        if (!active) return

        setError(
          err.response?.data?.detail ||
          err.message ||
          'Unable to load your previous conversation.'
        )
      } finally {
        if (active) {
          setHistoryLoading(false)
        }
      }
    }

    loadChatHistory()

    return () => {
      active = false
    }
  }, [])

  async function handleSendMessage(event) {
    event.preventDefault()

    const cleanMessage = message.trim()

    if (
      !cleanMessage ||
      loading ||
      historyLoading ||
      handoffLoading
    ) {
      return
    }

    setError('')
    setMessage('')
    setLoading(true)

    setMessages((previous) => [
      ...previous,
      {
        id: `${Date.now()}-user`,
        sender: 'user',
        text: cleanMessage,
      },
    ])

    try {
      const response = await customerChatService.sendMessage(cleanMessage)

      setMessages((previous) => [
        ...previous,
        {
          id: `${Date.now()}-assistant`,
          sender: 'assistant',
          text: response.reply || 'Sorry, I could not generate a response.',
        },
      ])
    } catch (err) {
      setError(
        err.response?.data?.detail ||
        err.message ||
        'Unable to send your message. Please try again.'
      )
    } finally {
      setLoading(false)
    }
  }

  async function handleHandoff() {
    const handoffMessage = message.trim()

    if (historyLoading || !handoffMessage || handoffLoading || loading) {
      setError('Please enter a message before requesting human support.')
      return
    }

    setError('')
    setHandoffStatus('')
    setHandoffLoading(true)

    try {
      const response = await customerChatService.requestHandoff(
        handoffMessage
      )

      setHandoffStatus(
        response.message || 'Your request has been sent to our support team.'
      )

      setMessage('')
    } catch (err) {
      setError(
        err.response?.data?.detail ||
        err.message ||
        'Unable to contact human support. Please try again.'
      )
    } finally {
      setHandoffLoading(false)
    }
  }

  return (
    <main className="flex min-h-screen flex-col bg-slate-100">
      <header className="bg-blue-700 px-4 py-5 text-white shadow">
        <div className="mx-auto flex max-w-4xl items-center justify-between">
          <div>
            <h1 className="text-xl font-bold">ShopBD Customer Support</h1>
            <p className="mt-1 text-sm text-blue-100">
              How can we help you today?
            </p>
          </div>

          <span className="rounded-full bg-green-500 px-3 py-1 text-xs font-medium">
            Online
          </span>
        </div>
      </header>

      <section className="mx-auto flex w-full max-w-4xl flex-1 flex-col px-4 py-6">
        <div className="flex flex-1 flex-col overflow-hidden rounded-xl bg-white shadow-sm">
          <div className="border-b border-slate-200 px-5 py-4">
            <h2 className="font-semibold text-slate-800">
              Chat with ShopBD AI
            </h2>
            <p className="mt-1 text-xs text-slate-500">
              Send us a message and our AI assistant will help you.
            </p>
          </div>

          <div className="flex flex-1 flex-col gap-4 overflow-y-auto bg-slate-50 p-5">
            {historyLoading && (
              <div className="m-auto text-center text-sm text-slate-500">
                Loading your previous conversation...
              </div>
            )}

            {!historyLoading && messages.length === 0 && (
              <div className="m-auto max-w-sm text-center">
                <div className="mb-3 text-4xl">💬</div>
                <h3 className="font-semibold text-slate-700">
                  Welcome to ShopBD!
                </h3>
                <p className="mt-2 text-sm text-slate-500">
                  Ask us about products, orders, delivery, or anything else.
                </p>
              </div>
            )}

            {messages.map((item) => (
              <div
                key={item.id}
                className={`flex ${
                  item.sender === 'user' ? 'justify-end' : 'justify-start'
                }`}
              >
                <div
                  className={`max-w-[85%] whitespace-pre-wrap rounded-2xl px-4 py-3 text-sm ${
                    item.sender === 'user'
                      ? 'rounded-br-sm bg-blue-600 text-white'
                      : 'rounded-bl-sm border border-slate-200 bg-white text-slate-800'
                  }`}
                >
                  {item.text}
                </div>
              </div>
            ))}

            {loading && (
              <div className="flex justify-start">
                <div className="rounded-2xl bg-white px-4 py-3 text-sm text-slate-500 shadow-sm">
                  ShopBD AI is typing...
                </div>
              </div>
            )}
          </div>

          {error && (
            <div
              role="alert"
              className="mx-4 mt-3 rounded-lg bg-red-50 px-4 py-3 text-sm text-red-700"
            >
              {error}
            </div>
          )}

          {handoffStatus && (
            <div
              role="status"
              className="mx-4 mt-3 rounded-lg bg-green-50 px-4 py-3 text-sm text-green-700"
            >
              {handoffStatus}
            </div>
          )}

          <form
            onSubmit={handleSendMessage}
            className="border-t border-slate-200 bg-white p-4"
          >
            <label htmlFor="customer-message" className="sr-only">
              Your message
            </label>

            <div className="flex gap-2">
              <input
                id="customer-message"
                type="text"
                value={message}
                onChange={(event) => setMessage(event.target.value)}
                placeholder="Type your message..."
                disabled={loading || historyLoading || handoffLoading}
                className="min-w-0 flex-1 rounded-lg border border-slate-300 px-4 py-3 text-sm outline-none focus:border-blue-500 focus:ring-2 focus:ring-blue-100 disabled:bg-slate-100"
              />

              <button
                type="submit"
                disabled={
                  !message.trim() ||
                  loading ||
                  historyLoading ||
                  handoffLoading
                }
                className="rounded-lg bg-blue-600 px-5 py-3 text-sm font-medium text-white hover:bg-blue-700 disabled:cursor-not-allowed disabled:opacity-50"
              >
                Send
              </button>
            </div>

            <div className="mt-3 flex items-center justify-between gap-3">
              <p className="text-xs text-slate-500">
                Need help from a person?
              </p>

              <button
                type="button"
                onClick={handleHandoff}
                disabled={historyLoading || loading || handoffLoading}
                className="text-xs font-semibold text-blue-700 hover:text-blue-900 disabled:cursor-not-allowed disabled:opacity-40"
              >
                {handoffLoading ? 'Requesting support...' : 'Contact Human Support'}
              </button>
            </div>
          </form>
        </div>
      </section>

      <footer className="py-4 text-center text-xs text-slate-500">
        ShopBD Customer Support
      </footer>
    </main>
  )
}
