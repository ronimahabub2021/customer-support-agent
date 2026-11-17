
import { useCallback, useEffect, useState } from 'react'

import {
  Search,
  Users,
  UserCheck,
  UserX,
  RefreshCw,
  ChevronLeft,
  ChevronRight,
  Eye,
  X,
  Mail,
  CalendarDays,
  ShieldCheck,
  AlertCircle,
} from 'lucide-react'

import useAuth from '../context/useAuth'
import customerService from '../services/customerService'

const PAGE_SIZE = 10

function formatDate(value) {
  if (!value) return 'N/A'

  const date = new Date(value)

  if (Number.isNaN(date.getTime())) return value

  return date.toLocaleDateString('en-BD', {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
  })
}

function LoadingState() {
  return (
    <div className="customer-state">
      <RefreshCw className="loading-icon" size={24} />
      <p>Loading customers...</p>
    </div>
  )
}

export default function CustomersPage() {
  const { admin } = useAuth()

  const isSuperAdmin = admin?.role === 'super_admin'

  const [customers, setCustomers] = useState([])
  const [total, setTotal] = useState(0)

  const [search, setSearch] = useState('')
  const [statusFilter, setStatusFilter] = useState('all')
  const [page, setPage] = useState(0)

  const [selectedCustomer, setSelectedCustomer] = useState(null)

  const [loading, setLoading] = useState(true)
  const [actionLoading, setActionLoading] = useState(false)
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')

  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE))

  const loadCustomers = useCallback(async () => {
    setLoading(true)
    setError('')

    try {
      const params = {
        limit: PAGE_SIZE,
        offset: page * PAGE_SIZE,
        search,
      }

      if (statusFilter === 'active') {
        params.is_active = true
      } else if (statusFilter === 'inactive') {
        params.is_active = false
      }

      const result = await customerService.getCustomers(params)

      setCustomers(result.items || [])
      setTotal(result.total || 0)
    } catch (err) {
      const detail = err.response?.data?.detail

      setError(
        typeof detail === 'string'
          ? detail
          : 'Unable to load customers. Please try again.'
      )
    } finally {
      setLoading(false)
    }
  }, [page, search, statusFilter])

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    loadCustomers()
  }, [loadCustomers])

  const handleSearch = (value) => {
    setSearch(value)
    setPage(0)
    setSuccess('')
  }

  const handleStatusFilter = (value) => {
    setStatusFilter(value)
    setPage(0)
    setSuccess('')
  }

  const handleViewDetails = async (customerId) => {
    setError('')

    try {
      const result = await customerService.getCustomerDetails(customerId)
      setSelectedCustomer(result)
    } catch (err) {
      const detail = err.response?.data?.detail

      setError(
        typeof detail === 'string'
          ? detail
          : 'Unable to load customer details.'
      )
    }
  }

  const handleStatusChange = async (customer) => {
    if (!isSuperAdmin || actionLoading) return

    const nextStatus = !customer.is_active

    const confirmed = window.confirm(
      `Are you sure you want to ${
        nextStatus ? 'activate' : 'deactivate'
      } ${customer.full_name}?`
    )

    if (!confirmed) return

    setActionLoading(true)
    setError('')
    setSuccess('')

    try {
      const result = await customerService.updateCustomerStatus(
        customer.customer_id,
        nextStatus
      )

      setSuccess(result.message || 'Customer status updated.')

      if (selectedCustomer?.customer_id === customer.customer_id) {
        setSelectedCustomer(result.customer)
      }

      await loadCustomers()
    } catch (err) {
      const detail = err.response?.data?.detail

      setError(
        typeof detail === 'string'
          ? detail
          : 'Unable to update customer status.'
      )
    } finally {
      setActionLoading(false)
    }
  }

  return (
    <div className="dashboard-body customer-page">

      {/* Page Heading */}
      <div className="page-heading">
        <div>
          <h2>Customer Management</h2>
          <p>
            View and manage registered ShopBD customer accounts.
          </p>
        </div>

        <button
          type="button"
          className="date-button"
          onClick={() => {
            setSuccess('')
            loadCustomers()
          }}
          disabled={loading}
        >
          <RefreshCw size={14} />
          {' '}
          {loading ? 'Loading...' : 'Refresh'}
        </button>
      </div>

      {/* Notifications */}
      {error && (
        <div className="customer-alert error">
          <AlertCircle size={17} />
          <span>{error}</span>
        </div>
      )}

      {success && (
        <div className="customer-alert success">
          <ShieldCheck size={17} />
          <span>{success}</span>
        </div>
      )}

      {/* Summary Cards */}
      <div className="customer-summary-grid">

        <div className="customer-summary-card">
          <div className="customer-summary-icon blue">
            <Users size={21} />
          </div>
          <div>
            <span>Matching Customers</span>
            <h3>{total.toLocaleString()}</h3>
          </div>
        </div>

        <div className="customer-summary-card">
          <div className="customer-summary-icon green">
            <UserCheck size={21} />
          </div>
          <div>
            <span>Current Filter</span>
            <h3>
              {statusFilter === 'all'
                ? 'All'
                : statusFilter === 'active'
                  ? 'Active'
                  : 'Inactive'}
            </h3>
          </div>
        </div>

        <div className="customer-summary-card">
          <div className="customer-summary-icon purple">
            <ShieldCheck size={21} />
          </div>
          <div>
            <span>Your Role</span>
            <h3 className="customer-role">
              {admin?.role?.replaceAll('_', ' ') || 'Admin'}
            </h3>
          </div>
        </div>

      </div>

      {/* Customer Table Panel */}
      <section className="panel customer-panel">

        <div className="customer-toolbar">

          <div>
            <h3>Customer Records</h3>
            <p>Search and review customer accounts.</p>
          </div>

          <div className="customer-filters">

            <div className="customer-search">
              <Search size={17} />

              <input
                type="search"
                value={search}
                onChange={(event) => handleSearch(event.target.value)}
                placeholder="Search name or email..."
                maxLength={100}
              />
            </div>

            <select
              className="customer-status-filter"
              value={statusFilter}
              onChange={(event) => handleStatusFilter(event.target.value)}
            >
              <option value="all">All Status</option>
              <option value="active">Active</option>
              <option value="inactive">Inactive</option>
            </select>

          </div>

        </div>

        {/* Table */}
        <div className="table-wrapper">

          <table className="customer-table">

            <thead>
              <tr>
                <th>Customer</th>
                <th>Email</th>
                <th>Status</th>
                <th>Registered</th>
                <th>Actions</th>
              </tr>
            </thead>

            <tbody>

              {loading ? (
                <tr>
                  <td colSpan={5}>
                    <LoadingState />
                  </td>
                </tr>
              ) : customers.length > 0 ? (
                customers.map((customer) => (
                  <tr key={customer.customer_id}>

                    <td>
                      <div className="customer-name-cell">
                        <div className="customer-avatar">
                          {(customer.full_name || 'U')
                            .charAt(0)
                            .toUpperCase()}
                        </div>

                        <div>
                          <strong>{customer.full_name}</strong>
                          <span>
                            {customer.customer_id.slice(0, 12)}
                          </span>
                        </div>
                      </div>
                    </td>

                    <td>{customer.email}</td>

                    <td>
                      <span
                        className={`customer-status ${
                          customer.is_active ? 'active' : 'inactive'
                        }`}
                      >
                        {customer.is_active ? 'Active' : 'Inactive'}
                      </span>
                    </td>

                    <td>{formatDate(customer.created_at)}</td>

                    <td>
                      <div className="customer-actions">

                        <button
                          type="button"
                          className="customer-action view"
                          title="View details"
                          onClick={() =>
                            handleViewDetails(customer.customer_id)
                          }
                        >
                          <Eye size={16} />
                        </button>

                        {isSuperAdmin && (
                          <button
                            type="button"
                            className={`customer-action ${
                              customer.is_active
                                ? 'deactivate'
                                : 'activate'
                            }`}
                            title={
                              customer.is_active
                                ? 'Deactivate customer'
                                : 'Activate customer'
                            }
                            disabled={actionLoading}
                            onClick={() => handleStatusChange(customer)}
                          >
                            {customer.is_active
                              ? <UserX size={16} />
                              : <UserCheck size={16} />}
                          </button>
                        )}

                      </div>
                    </td>

                  </tr>
                ))
              ) : (
                <tr>
                  <td colSpan={5} className="customer-empty">
                    <Users size={28} />
                    <strong>No customers found</strong>
                    <span>
                      Try changing your search or status filter.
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
            {'â€“'}
            {Math.min((page + 1) * PAGE_SIZE, total)}
            {' of '}
            {total} customers
          </span>

          <div>
            <button
              type="button"
              className="customer-page-button"
              disabled={page === 0 || loading}
              onClick={() => setPage((current) => current - 1)}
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
              onClick={() => setPage((current) => current + 1)}
            >
              Next
              <ChevronRight size={17} />
            </button>
          </div>

        </div>

      </section>

      {/* Customer Details Modal */}
      {selectedCustomer && (
        <div
          className="customer-modal-overlay"
          onMouseDown={(event) => {
            if (event.target === event.currentTarget) {
              setSelectedCustomer(null)
            }
          }}
        >
          <section
            className="customer-modal"
            role="dialog"
            aria-modal="true"
            aria-labelledby="customer-modal-title"
          >

            <div className="customer-modal-heading">
              <div>
                <h3 id="customer-modal-title">Customer Details</h3>
                <p>Safe account information</p>
              </div>

              <button
                type="button"
                className="customer-action"
                onClick={() => setSelectedCustomer(null)}
                aria-label="Close details"
              >
                <X size={19} />
              </button>
            </div>

            <div className="customer-detail-profile">
              <div className="customer-avatar large">
                {(selectedCustomer.full_name || 'U')
                  .charAt(0)
                  .toUpperCase()}
              </div>

              <div>
                <h2>{selectedCustomer.full_name}</h2>

                <span
                  className={`customer-status ${
                    selectedCustomer.is_active ? 'active' : 'inactive'
                  }`}
                >
                  {selectedCustomer.is_active ? 'Active' : 'Inactive'}
                </span>
              </div>
            </div>

            <div className="customer-detail-list">

              <div>
                <Mail size={17} />
                <section>
                  <span>Email Address</span>
                  <strong>{selectedCustomer.email}</strong>
                </section>
              </div>

              <div>
                <ShieldCheck size={17} />
                <section>
                  <span>Customer ID</span>
                  <strong>{selectedCustomer.customer_id}</strong>
                </section>
              </div>

              <div>
                <CalendarDays size={17} />
                <section>
                  <span>Registered Date</span>
                  <strong>{formatDate(selectedCustomer.created_at)}</strong>
                </section>
              </div>

              <div>
                <CalendarDays size={17} />
                <section>
                  <span>Last Updated</span>
                  <strong>{formatDate(selectedCustomer.updated_at)}</strong>
                </section>
              </div>

            </div>

            {isSuperAdmin && (
              <button
                type="button"
                className={`customer-status-button ${
                  selectedCustomer.is_active
                    ? 'deactivate'
                    : 'activate'
                }`}
                disabled={actionLoading}
                onClick={() => handleStatusChange(selectedCustomer)}
              >
                {selectedCustomer.is_active
                  ? 'Deactivate Customer'
                  : 'Activate Customer'}
              </button>
            )}

          </section>
        </div>
      )}

    </div>
  )
}
