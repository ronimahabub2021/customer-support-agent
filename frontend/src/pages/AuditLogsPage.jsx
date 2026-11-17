
import { useEffect, useState } from 'react'

import {
  ClipboardList,
  RefreshCw,
  ChevronLeft,
  ChevronRight,
  Eye,
  X,
  AlertCircle,
  ShieldCheck,
  Filter,
} from 'lucide-react'

import useAuth from '../context/useAuth'
import auditLogService from '../services/auditLogService'

const PAGE_SIZE = 10

const ACTION_OPTIONS = [
  'admin_login_success',
  'admin_login_failed',
  'admin_login_blocked',
  'admin_created',
  'admin_updated',
  'admin_deactivated',
  'customer_status_updated',
  'admin_access_denied',
  'admin_order_list_viewed',
  'admin_order_details_viewed',
]

const ENTITY_OPTIONS = [
  'admin',
  'customer',
  'order',
  'chat',
  'system',
]

function formatDate(value) {
  if (!value) return 'N/A'

  const date = new Date(value)

  if (Number.isNaN(date.getTime())) return value

  return date.toLocaleString('en-BD', {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
  })
}

function formatLabel(value) {
  if (!value) return 'N/A'

  return value
    .replaceAll('_', ' ')
    .replace(/\b\w/g, (char) => char.toUpperCase())
}

function LoadingState() {
  return (
    <div className="audit-state">
      <RefreshCw className="loading-icon" size={24} />
      <p>Loading audit logs...</p>
    </div>
  )
}

export default function AuditLogsPage() {
  const { admin } = useAuth()

  const canViewAuditLogs = [
    'admin',
    'super_admin',
  ].includes(admin?.role)

  const [logs, setLogs] = useState([])
  const [total, setTotal] = useState(0)

  const [filters, setFilters] = useState({
    admin_id: '',
    action: 'all',
    entity_type: 'all',
  })

  const [appliedFilters, setAppliedFilters] = useState({
    admin_id: '',
    action: 'all',
    entity_type: 'all',
  })

  const [page, setPage] = useState(0)
  const [selectedLog, setSelectedLog] = useState(null)

  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [refreshKey, setRefreshKey] = useState(0)

  const totalPages = Math.max(
    1,
    Math.ceil(total / PAGE_SIZE)
  )

  useEffect(() => {
    if (!canViewAuditLogs) {
      return undefined
    }

    let ignore = false

    const fetchAuditLogs = async () => {
      try {
        const result = await auditLogService.getAuditLogs({
          limit: PAGE_SIZE,
          offset: page * PAGE_SIZE,
          admin_id: appliedFilters.admin_id,
          action: appliedFilters.action,
          entity_type: appliedFilters.entity_type,
        })

        if (ignore) return

        setLogs(result.items || [])
        setTotal(result.total || 0)
      } catch (err) {
        if (ignore) return

        const detail = err.response?.data?.detail

        setError(
          typeof detail === 'string'
            ? detail
            : 'Unable to load audit logs. Please try again.'
        )

        setLogs([])
        setTotal(0)
      } finally {
        if (!ignore) {
          setLoading(false)
        }
      }
    }

    fetchAuditLogs()

    return () => {
      ignore = true
    }
  }, [
    page,
    appliedFilters,
    canViewAuditLogs,
    refreshKey,
  ])

  const handleFilterChange = (name, value) => {
    setFilters((current) => ({
      ...current,
      [name]: value,
    }))
  }

  const handleApplyFilters = (event) => {
    event.preventDefault()

    setLoading(true)
    setError('')

    setPage(0)

    setAppliedFilters({
      admin_id: filters.admin_id.trim(),
      action: filters.action,
      entity_type: filters.entity_type,
    })

    // Re-fetch even when the applied filters have not changed.
    setRefreshKey((current) => current + 1)
  }

  const handleClearFilters = () => {
    const emptyFilters = {
      admin_id: '',
      action: 'all',
      entity_type: 'all',
    }

    setLoading(true)
    setError('')

    setFilters(emptyFilters)
    setAppliedFilters(emptyFilters)
    setPage(0)
    setRefreshKey((current) => current + 1)
  }

  const handleRefresh = () => {
    setLoading(true)
    setError('')
    setRefreshKey((current) => current + 1)
  }

  const handlePreviousPage = () => {
    setLoading(true)
    setError('')
    setPage((current) => Math.max(0, current - 1))
  }

  const handleNextPage = () => {
    setLoading(true)
    setError('')
    setPage((current) => Math.min(totalPages - 1, current + 1))
  }

  if (!canViewAuditLogs) {
    return (
      <div className="dashboard-body">
        <div className="audit-alert error">
          <AlertCircle size={18} />
          <span>
            You do not have permission to access audit logs.
          </span>
        </div>
      </div>
    )
  }

  return (
    <div className="dashboard-body audit-page">

      {/* Page Heading */}
      <div className="page-heading">
        <div>
          <h2>Audit Logs</h2>
          <p>
            Review administrative activities and security events.
          </p>
        </div>

        <button
          type="button"
          className="date-button"
          onClick={handleRefresh}
          disabled={loading}
        >
          <RefreshCw size={14} />
          {' '}
          {loading ? 'Loading...' : 'Refresh'}
        </button>
      </div>

      {/* Error */}
      {error && (
        <div className="audit-alert error">
          <AlertCircle size={17} />
          <span>{error}</span>
        </div>
      )}

      {/* Summary */}
      <div className="customer-summary-grid">
        <div className="customer-summary-card">
          <div className="customer-summary-icon blue">
            <ClipboardList size={21} />
          </div>

          <div>
            <span>Matching Audit Logs</span>
            <h3>{total.toLocaleString()}</h3>
          </div>
        </div>

        <div className="customer-summary-card">
          <div className="customer-summary-icon purple">
            <ShieldCheck size={21} />
          </div>

          <div>
            <span>Your Role</span>
            <h3 className="customer-role">
              {formatLabel(admin?.role)}
            </h3>
          </div>
        </div>
      </div>

      {/* Audit Log Panel */}
      <section className="panel audit-panel">

        <div className="customer-toolbar">
          <div>
            <h3>Activity Records</h3>
            <p>Filter and review recorded system activities.</p>
          </div>
        </div>

        {/* Filters */}
        <form
          className="audit-filters"
          onSubmit={handleApplyFilters}
        >
          <div className="audit-filter-field">
            <label htmlFor="audit-admin-id">Admin ID</label>
            <input
              id="audit-admin-id"
              type="text"
              value={filters.admin_id}
              onChange={(event) =>
                handleFilterChange('admin_id', event.target.value)
              }
              placeholder="Enter Admin ID"
              maxLength={100}
            />
          </div>

          <div className="audit-filter-field">
            <label htmlFor="audit-action">Action</label>
            <select
              id="audit-action"
              value={filters.action}
              onChange={(event) =>
                handleFilterChange('action', event.target.value)
              }
            >
              <option value="all">All Actions</option>
              {ACTION_OPTIONS.map((action) => (
                <option key={action} value={action}>
                  {formatLabel(action)}
                </option>
              ))}
            </select>
          </div>

          <div className="audit-filter-field">
            <label htmlFor="audit-entity">Entity Type</label>
            <select
              id="audit-entity"
              value={filters.entity_type}
              onChange={(event) =>
                handleFilterChange('entity_type', event.target.value)
              }
            >
              <option value="all">All Entity Types</option>
              {ENTITY_OPTIONS.map((entity) => (
                <option key={entity} value={entity}>
                  {formatLabel(entity)}
                </option>
              ))}
            </select>
          </div>

          <div className="audit-filter-actions">
            <button
              type="submit"
              className="audit-apply-button"
              disabled={loading}
            >
              <Filter size={15} />
              Apply
            </button>

            <button
              type="button"
              className="audit-clear-button"
              onClick={handleClearFilters}
              disabled={loading}
            >
              Clear
            </button>
          </div>
        </form>

        {/* Table */}
        <div className="table-wrapper">
          <table className="customer-table audit-table">
            <thead>
              <tr>
                <th>Action</th>
                <th>Entity</th>
                <th>Admin ID</th>
                <th>IP Address</th>
                <th>Date &amp; Time</th>
                <th>Details</th>
              </tr>
            </thead>

            <tbody>
              {loading ? (
                <tr>
                  <td colSpan={6}>
                    <LoadingState />
                  </td>
                </tr>
              ) : logs.length > 0 ? (
                logs.map((log) => (
                  <tr key={log.log_id}>
                    <td>
                      <span className="audit-action-label">
                        {formatLabel(log.action)}
                      </span>
                    </td>

                    <td>
                      <span className="audit-entity-label">
                        {formatLabel(log.entity_type)}
                      </span>

                      {log.entity_id && (
                        <small className="audit-entity-id">
                          {log.entity_id}
                        </small>
                      )}
                    </td>

                    <td>
                      <span className="audit-id">
                        {log.admin_id || 'N/A'}
                      </span>
                    </td>

                    <td>{log.ip_address || 'N/A'}</td>

                    <td>{formatDate(log.created_at)}</td>

                    <td>
                      <button
                        type="button"
                        className="customer-action view"
                        title="View audit details"
                        onClick={() => setSelectedLog(log)}
                      >
                        <Eye size={16} />
                      </button>
                    </td>
                  </tr>
                ))
              ) : (
                <tr>
                  <td colSpan={6} className="customer-empty">
                    <ClipboardList size={28} />
                    <strong>No audit logs found</strong>
                    <span>
                      Try changing your filters or refresh the page.
                    </span>
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>

        {/* Pagination */}
        <div className="customer-pagination">
          <span>
            Showing {total === 0 ? 0 : page * PAGE_SIZE + 1}
            {' - '}
            {Math.min((page + 1) * PAGE_SIZE, total)}
            {' of '}
            {total} audit logs
          </span>

          <div>
            <button
              type="button"
              className="customer-page-button"
              disabled={page === 0 || loading}
              onClick={handlePreviousPage}
            >
              <ChevronLeft size={17} />
              Previous
            </button>

            <span>
              Page {page + 1} of {totalPages}
            </span>

            <button
              type="button"
              className="customer-page-button"
              disabled={page + 1 >= totalPages || loading}
              onClick={handleNextPage}
            >
              Next
              <ChevronRight size={17} />
            </button>
          </div>
        </div>

      </section>

      {/* Details Modal */}
      {selectedLog && (
        <div
          className="customer-modal-overlay"
          onMouseDown={(event) => {
            if (event.target === event.currentTarget) {
              setSelectedLog(null)
            }
          }}
        >
          <section
            className="customer-modal audit-details-modal"
            role="dialog"
            aria-modal="true"
            aria-labelledby="audit-modal-title"
          >
            <div className="customer-modal-heading">
              <div>
                <h3 id="audit-modal-title">Audit Log Details</h3>
                <p>Recorded activity information</p>
              </div>

              <button
                type="button"
                className="customer-action"
                onClick={() => setSelectedLog(null)}
                aria-label="Close details"
              >
                <X size={19} />
              </button>
            </div>

            <div className="audit-detail-list">
              <div>
                <span>Log ID</span>
                <strong>{selectedLog.log_id}</strong>
              </div>

              <div>
                <span>Admin ID</span>
                <strong>{selectedLog.admin_id || 'N/A'}</strong>
              </div>

              <div>
                <span>Action</span>
                <strong>{formatLabel(selectedLog.action)}</strong>
              </div>

              <div>
                <span>Entity Type</span>
                <strong>{formatLabel(selectedLog.entity_type)}</strong>
              </div>

              <div>
                <span>Entity ID</span>
                <strong>{selectedLog.entity_id || 'N/A'}</strong>
              </div>

              <div>
                <span>IP Address</span>
                <strong>{selectedLog.ip_address || 'N/A'}</strong>
              </div>

              <div>
                <span>Date &amp; Time</span>
                <strong>{formatDate(selectedLog.created_at)}</strong>
              </div>
            </div>

            <div className="audit-details-json">
              <h4>Additional Details</h4>
              <pre>
                {JSON.stringify(selectedLog.details || {}, null, 2)}
              </pre>
            </div>
          </section>
        </div>
      )}

    </div>
  )
}
