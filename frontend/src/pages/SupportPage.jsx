import './SupportPage.css'
import { useCallback, useEffect, useState } from 'react'

import {
  AlertCircle,
  ChevronLeft,
  ChevronRight,
  Clock3,
  LoaderCircle,
  MessageSquare,
  RefreshCw,
  Search,
  Send,
  UserRound,
} from 'lucide-react'

import supportService from '../services/supportService'

const PAGE_SIZE = 50

const STATUS_OPTIONS = [
  'all',
  'open',
  'pending',
  'resolved',
  'closed',
]

const PRIORITY_OPTIONS = [
  'low',
  'normal',
  'high',
  'urgent',
]

function formatDate(value) {
  if (!value) return 'N/A'

  const date = new Date(value)

  if (Number.isNaN(date.getTime())) {
    return 'N/A'
  }

  return new Intl.DateTimeFormat('en-BD', {
    dateStyle: 'medium',
    timeStyle: 'short',
  }).format(date)
}

function getInitials(name) {
  if (!name) return 'GU'

  return name
    .trim()
    .split(/\s+/)
    .slice(0, 2)
    .map((part) => part[0].toUpperCase())
    .join('')
}

function getErrorMessage(error) {
  return (
    error?.response?.data?.detail ||
    error?.message ||
    'Something went wrong. Please try again.'
  )
}

export default function SupportPage() {
  const [conversations, setConversations] = useState([])
  const [selectedId, setSelectedId] = useState(null)
  const [conversationDetails, setConversationDetails] = useState(null)

  const [statusFilter, setStatusFilter] = useState('all')
  const [searchTerm, setSearchTerm] = useState('')

  const [offset, setOffset] = useState(0)
  const [hasMore, setHasMore] = useState(false)

  const [loading, setLoading] = useState(true)
  const [detailsLoading, setDetailsLoading] = useState(false)
  const [sending, setSending] = useState(false)
  const [updating, setUpdating] = useState(false)

  const [message, setMessage] = useState('')
  const [error, setError] = useState('')

  const fetchConversations = useCallback(async () => {
    setLoading(true)
    setError('')

    try {
      const response = await supportService.getConversations({
        status: statusFilter,
        limit: PAGE_SIZE,
        offset,
      })

      const items = Array.isArray(response?.items)
        ? response.items
        : []

      setConversations(items)
      setHasMore(items.length === PAGE_SIZE)

      setSelectedId((currentId) => {
        if (currentId && items.some(
          (item) => item.conversation_id === currentId
        )) {
          return currentId
        }

        return null
      })

    } catch (err) {
      setError(getErrorMessage(err))
      setConversations([])
      setHasMore(false)

    } finally {
      setLoading(false)
    }
  }, [statusFilter, offset])

  useEffect(() => {
    let cancelled = false

    async function loadConversations() {
      await Promise.resolve()

      if (!cancelled) {
        fetchConversations()
      }
    }

    loadConversations()

    return () => {
      cancelled = true
    }
  }, [fetchConversations])

  useEffect(() => {
    if (!selectedId) {
      return undefined
    }

    let cancelled = false

    async function fetchDetails() {
      setDetailsLoading(true)
      setError('')

      try {
        const response =
          await supportService.getConversationDetails(selectedId)

        if (!cancelled) {
          setConversationDetails(response)
        }

      } catch (err) {
        if (!cancelled) {
          setError(getErrorMessage(err))
          setConversationDetails(null)
        }

      } finally {
        if (!cancelled) {
          setDetailsLoading(false)
        }
      }
    }

    fetchDetails()

    return () => {
      cancelled = true
    }
  }, [selectedId])

  const handleFilterChange = (value) => {
    setStatusFilter(value)
    setOffset(0)
    setSelectedId(null)
    setConversationDetails(null)
  }

  const handleSelectConversation = (conversation) => {
    setSelectedId(conversation.conversation_id)
    setConversationDetails(null)
    setError('')
    setMessage('')
  }

  const refreshDetails = async () => {
    if (!selectedId) return

    const response =
      await supportService.getConversationDetails(selectedId)

    setConversationDetails(response)
  }

  const handleSendMessage = async (event) => {
    event.preventDefault()

    const content = message.trim()

    if (!content || !selectedId || sending) return

    setSending(true)
    setError('')

    try {
      await supportService.sendMessage(selectedId, content)

      setMessage('')

      await refreshDetails()
      await fetchConversations()

    } catch (err) {
      setError(getErrorMessage(err))

    } finally {
      setSending(false)
    }
  }

  const handleStatusUpdate = async (value) => {
    if (!selectedId || updating) return

    setUpdating(true)
    setError('')

    try {
      await supportService.updateStatus(selectedId, value)

      await refreshDetails()
      await fetchConversations()

    } catch (err) {
      setError(getErrorMessage(err))

    } finally {
      setUpdating(false)
    }
  }

  const handlePriorityUpdate = async (value) => {
    if (!selectedId || updating) return

    setUpdating(true)
    setError('')

    try {
      await supportService.updatePriority(selectedId, value)

      await refreshDetails()
      await fetchConversations()

    } catch (err) {
      setError(getErrorMessage(err))

    } finally {
      setUpdating(false)
    }
  }

  const filteredConversations = conversations.filter((item) => {
    const query = searchTerm.trim().toLowerCase()

    if (!query) return true

    return (
      item.customer_name?.toLowerCase().includes(query) ||
      item.conversation_id?.toLowerCase().includes(query) ||
      item.assigned_admin_name?.toLowerCase().includes(query)
    )
  })

  const selectedConversation = conversationDetails
    ? {
        ...conversations.find(
          (item) => item.conversation_id === selectedId
        ),
        ...conversationDetails,
      }
    : conversations.find(
        (item) => item.conversation_id === selectedId
      )

  const messages = conversationDetails?.messages || []

  return (
    <section className="support-page">

      {/* Page Heading */}
      <div className="page-heading support-heading">
        <div>
          <h2>Support Inbox</h2>
          <p>
            Manage customer conversations and support requests.
          </p>
        </div>

        <button
          type="button"
          className="support-refresh-button"
          onClick={fetchConversations}
          disabled={loading}
        >
          <RefreshCw
            size={16}
            className={loading ? 'loading-icon' : ''}
          />
          Refresh
        </button>
      </div>

      {/* Error Message */}
      {error && (
        <div className="customer-alert error" role="alert">
          <AlertCircle size={17} />
          <span>{error}</span>
        </div>
      )}

      {/* Inbox Layout */}
      <div className="support-inbox">

        {/* Conversation List */}
        <section className="support-list-panel">

          <div className="support-list-heading">
            <div>
              <h3>Conversations</h3>
              <p>
                {conversations.length} conversations on this page
              </p>
            </div>

            <MessageSquare size={19} />
          </div>

          {/* Search */}
          <div className="support-search">
            <Search size={17} />

            <input
              type="search"
              placeholder="Search conversations..."
              value={searchTerm}
              onChange={(event) => setSearchTerm(event.target.value)}
              aria-label="Search conversations"
            />
          </div>

          {/* Status Filter */}
          <div className="support-filter">
            <label htmlFor="support-status-filter">
              Filter by status
            </label>

            <select
              id="support-status-filter"
              value={statusFilter}
              onChange={(event) => handleFilterChange(event.target.value)}
            >
              {STATUS_OPTIONS.map((status) => (
                <option key={status} value={status}>
                  {status === 'all'
                    ? 'All Conversations'
                    : status.charAt(0).toUpperCase() + status.slice(1)}
                </option>
              ))}
            </select>
          </div>

          {/* Conversation Items */}
          <div className="support-conversation-list">

            {loading ? (
              <div className="customer-state">
                <LoaderCircle
                  size={25}
                  className="loading-icon"
                />
                Loading conversations...
              </div>

            ) : filteredConversations.length === 0 ? (
              <div className="support-empty">
                <MessageSquare size={30} />
                <strong>No conversations found</strong>
                <span>
                  Try another filter or search term.
                </span>
              </div>

            ) : (
              filteredConversations.map((conversation) => (
                <button
                  type="button"
                  key={conversation.conversation_id}
                  className={`support-conversation-item ${
                    selectedId === conversation.conversation_id
                      ? 'selected'
                      : ''
                  }`}
                  onClick={() => handleSelectConversation(conversation)}
                >

                  <div className="support-item-top">
                    <div className="support-customer-avatar">
                      {getInitials(conversation.customer_name)}
                    </div>

                    <div className="support-item-customer">
                      <strong>
                        {conversation.customer_name || 'Guest Customer'}
                      </strong>

                      <span>
                        {formatDate(conversation.updated_at)}
                      </span>
                    </div>
                  </div>

                  <div className="support-item-meta">
                    <span
                      className={`support-status ${conversation.status}`}
                    >
                      {conversation.status}
                    </span>

                    <span
                      className={`support-priority ${conversation.priority}`}
                    >
                      {conversation.priority}
                    </span>
                  </div>

                  <div className="support-item-assignee">
                    <UserRound size={13} />
                    {conversation.assigned_admin_name || 'Unassigned'}
                  </div>

                </button>
              ))
            )}

          </div>

          {/* Pagination */}
          <div className="support-pagination">

            <span>
              Page {Math.floor(offset / PAGE_SIZE) + 1}
            </span>

            <div>
              <button
                type="button"
                onClick={() => setOffset(
                  Math.max(0, offset - PAGE_SIZE)
                )}
                disabled={offset === 0 || loading}
                aria-label="Previous page"
              >
                <ChevronLeft size={17} />
              </button>

              <button
                type="button"
                onClick={() => setOffset(offset + PAGE_SIZE)}
                disabled={!hasMore || loading}
                aria-label="Next page"
              >
                <ChevronRight size={17} />
              </button>
            </div>

          </div>

        </section>

        {/* Conversation Details */}
        <section className="support-detail-panel">

          {!selectedId ? (
            <div className="support-detail-empty">
              <MessageSquare size={42} />
              <h3>Select a conversation</h3>
              <p>
                Choose a customer conversation to view its details
                and manage the support request.
              </p>
            </div>

          ) : detailsLoading ? (
            <div className="customer-state">
              <LoaderCircle
                size={28}
                className="loading-icon"
              />
              Loading conversation details...
            </div>

          ) : selectedConversation ? (
            <>

              {/* Detail Header */}
              <div className="support-detail-header">

                <div className="support-detail-customer">
                  <div className="support-customer-avatar large">
                    {getInitials(selectedConversation.customer_name)}
                  </div>

                  <div>
                    <h3>
                      {selectedConversation.customer_name ||
                        'Guest Customer'}
                    </h3>

                    <span>
                      Conversation #{selectedId.slice(0, 12)}
                    </span>
                  </div>
                </div>

                <div className="support-detail-meta">
                  <span
                    className={`support-status ${
                      selectedConversation.status
                    }`}
                  >
                    {selectedConversation.status}
                  </span>
                </div>

              </div>

              {/* Conversation Controls */}
              <div className="support-controls">

                <div>
                  <label htmlFor="support-update-status">
                    Status
                  </label>

                  <select
                    id="support-update-status"
                    value={selectedConversation.status}
                    onChange={(event) =>
                      handleStatusUpdate(event.target.value)
                    }
                    disabled={updating}
                  >
                    {STATUS_OPTIONS.filter(
                      (status) => status !== 'all'
                    ).map((status) => (
                      <option key={status} value={status}>
                        {status}
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label htmlFor="support-update-priority">
                    Priority
                  </label>

                  <select
                    id="support-update-priority"
                    value={selectedConversation.priority}
                    onChange={(event) =>
                      handlePriorityUpdate(event.target.value)
                    }
                    disabled={updating}
                  >
                    {PRIORITY_OPTIONS.map((priority) => (
                      <option key={priority} value={priority}>
                        {priority}
                      </option>
                    ))}
                  </select>
                </div>

              </div>

              {/* Conversation Information */}
              <div className="support-conversation-info">

                <div>
                  <Clock3 size={15} />
                  <span>
                    Created: {formatDate(selectedConversation.created_at)}
                  </span>
                </div>

                <div>
                  <UserRound size={15} />
                  <span>
                    Assigned to:{' '}
                    {selectedConversation.assigned_admin_name ||
                      'Unassigned'}
                  </span>
                </div>

              </div>

              {/* Messages */}
              <div className="support-messages">

                <div className="support-messages-heading">
                  <h4>Conversation History</h4>
                  <span>{messages.length} messages loaded</span>
                </div>

                {messages.length === 0 ? (
                  <div className="support-empty">
                    <MessageSquare size={28} />
                    <strong>No messages yet</strong>
                  </div>

                ) : (
                  messages.map((item) => (
                    <article
                      key={item.message_id}
                      className={`support-message ${
                        item.sender_type
                      }`}
                    >

                      <div className="support-message-heading">
                        <strong>
                          {item.sender_type === 'customer'
                            ? 'Customer'
                            : item.sender_type === 'admin'
                              ? 'Support Admin'
                              : 'System'}
                        </strong>

                        <span>{formatDate(item.created_at)}</span>
                      </div>

                      <p>{item.content}</p>

                    </article>
                  ))
                )}

              </div>

              {/* Reply Form */}
              <form
                className="support-reply-form"
                onSubmit={handleSendMessage}
              >

                <label htmlFor="support-reply">
                  Write a reply
                </label>

                <textarea
                  id="support-reply"
                  value={message}
                  onChange={(event) => setMessage(event.target.value)}
                  placeholder="Type your response to the customer..."
                  maxLength={5000}
                  rows={4}
                  required
                />

                <div className="support-reply-footer">
                  <span>{message.length}/5000 characters</span>

                  <button
                    type="submit"
                    disabled={!message.trim() || sending}
                  >
                    {sending ? (
                      <LoaderCircle
                        size={16}
                        className="loading-icon"
                      />
                    ) : (
                      <Send size={16} />
                    )}

                    Send Reply
                  </button>
                </div>

              </form>

            </>

          ) : (
            <div className="support-detail-empty">
              <AlertCircle size={35} />
              <h3>Conversation unavailable</h3>
              <p>
                The conversation could not be loaded.
                Please refresh and try again.
              </p>
            </div>
          )}

        </section>

      </div>

    </section>
  )
}
