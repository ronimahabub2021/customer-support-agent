import { useCallback, useEffect, useState } from 'react'

import {
  Search,
  ShoppingCart,
  RefreshCw,
  ChevronLeft,
  ChevronRight,
  Eye,
  X,
  CalendarDays,
  User,
  MapPin,
  Package,
  AlertCircle,
  Banknote,
} from 'lucide-react'

import useAuth from '../context/useAuth'
import orderService from '../services/orderService'

const PAGE_SIZE = 10

const ORDER_STATUSES = [
  'pending',
  'confirmed',
  'processing',
  'shipped',
  'delivered',
  'cancelled',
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
  })
}

function formatMoney(amountPaisa, currency = 'BDT') {
  const amount = Number(amountPaisa)

  if (!Number.isFinite(amount)) return 'N/A'

  return new Intl.NumberFormat('en-BD', {
    style: 'currency',
    currency,
  }).format(amount / 100)
}

function formatStatus(status) {
  if (!status) return 'Unknown'

  return status.charAt(0).toUpperCase() + status.slice(1)
}

function LoadingState() {
  return (
    <div className="customer-state">
      <RefreshCw className="loading-icon" size={24} />
      <p>Loading orders...</p>
    </div>
  )
}

function OrderDetailsModal({ order, onClose }) {
  if (!order) return null

  const items = Array.isArray(order.items) ? order.items : []

  return (
    <div
      className="order-modal-overlay"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget) {
          onClose()
        }
      }}
    >
      <section
        className="order-details-modal"
        role="dialog"
        aria-modal="true"
        aria-labelledby="order-modal-title"
      >
        <div className="order-modal-header">
          <div>
            <span className="order-modal-subtitle">
              ORDER DETAILS
            </span>
            <h2 id="order-modal-title">
              Order #{order.order_id}
            </h2>
          </div>

          <button
            type="button"
            className="order-modal-close"
            onClick={onClose}
            aria-label="Close order details"
          >
            <X size={20} />
          </button>
        </div>

        <div className="order-modal-content">

          <div className="order-detail-section">
            <h3>
              <User size={17} />
              Customer Information
            </h3>

            <div className="order-detail-grid">
              <div>
                <span>Customer Name</span>
                <strong>{order.customer_name || 'N/A'}</strong>
              </div>

              <div>
                <span>Email Address</span>
                <strong>{order.customer_email || 'N/A'}</strong>
              </div>

              <div>
                <span>Order Status</span>
                <strong>
                  <span
                    className={`order-status ${
                      ORDER_STATUSES.includes(order.status)
                        ? order.status
                        : 'unknown'
                    }`}
                  >
                    {formatStatus(order.status)}
                  </span>
                </strong>
              </div>

              <div>
                <span>Order Date</span>
                <strong>{formatDate(order.created_at)}</strong>
              </div>
            </div>
          </div>

          <div className="order-detail-section">
            <h3>
              <MapPin size={17} />
              Delivery Address
            </h3>

            <p className="order-delivery-address">
              {typeof order.delivery_address === 'string'
                ? order.delivery_address
                : order.delivery_address
                  ? JSON.stringify(order.delivery_address)
                  : 'No delivery address available.'}
            </p>
          </div>

          <div className="order-detail-section">
            <h3>
              <Package size={17} />
              Ordered Items ({items.length})
            </h3>

            {items.length > 0 ? (
              <div className="order-items-list">
                {items.map((item, index) => (
                  <div
                    className="order-item"
                    key={item.item_id || index}
                  >
                    <div>
                      <strong>
                        {item.product_name || 'Unnamed Product'}
                      </strong>
                      <span>
                        Quantity: {item.quantity}
                      </span>
                    </div>

                    <strong>
                      {formatMoney(
                        Number(item.unit_price_paisa) *
                          Number(item.quantity),
                        order.currency
                      )}
                    </strong>
                  </div>
                ))}
              </div>
            ) : (
              <p className="order-empty-items">
                No order items available.
              </p>
            )}
          </div>

          <div className="order-total-section">
            <span>Total Order Amount</span>
            <strong>
              {formatMoney(
                order.total_amount_paisa,
                order.currency
              )}
            </strong>
          </div>

        </div>

        <div className="order-modal-footer">
          <button
            type="button"
            className="date-button"
            onClick={onClose}
          >
            Close
          </button>
        </div>

      </section>
    </div>
  )
}

export default function OrdersPage() {
  const { admin } = useAuth()

  const canViewOrders = [
    'admin',
    'super_admin',
  ].includes(admin?.role)

  const [orders, setOrders] = useState([])
  const [total, setTotal] = useState(0)

  const [search, setSearch] = useState('')
  const [statusFilter, setStatusFilter] = useState('all')
  const [page, setPage] = useState(0)

  const [selectedOrder, setSelectedOrder] = useState(null)
  const [detailsLoading, setDetailsLoading] = useState(false)

  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const totalPages = Math.max(
    1,
    Math.ceil(total / PAGE_SIZE)
  )

  const loadOrders = useCallback(async () => {
    setLoading(true)
    setError('')

    try {
      const result = await orderService.getOrders({
        limit: PAGE_SIZE,
        offset: page * PAGE_SIZE,
        status: statusFilter,
        search,
      })

      setOrders(result.items || [])
      setTotal(result.total || 0)
    } catch (err) {
      const detail = err.response?.data?.detail

      setError(
        typeof detail === 'string'
          ? detail
          : 'Unable to load orders. Please try again.'
      )

      setOrders([])
      setTotal(0)
    } finally {
      setLoading(false)
    }
  }, [page, search, statusFilter])

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    loadOrders()
  }, [loadOrders])

  const handleSearch = (value) => {
    setSearch(value)
    setPage(0)
  }

  const handleStatusFilter = (value) => {
    setStatusFilter(value)
    setPage(0)
  }

  const handleViewDetails = async (orderId) => {
    setDetailsLoading(true)
    setError('')
    setSelectedOrder(null)

    try {
      const result = await orderService.getOrderDetails(orderId)

      setSelectedOrder(result.order || result)
    } catch (err) {
      const detail = err.response?.data?.detail

      setError(
        typeof detail === 'string'
          ? detail
          : 'Unable to load order details.'
      )
    } finally {
      setDetailsLoading(false)
    }
  }

  if (!canViewOrders) {
    return (
      <div className="dashboard-body">
        <div className="customer-alert error">
          <AlertCircle size={18} />
          <span>
            You do not have permission to access Order Management.
          </span>
        </div>
      </div>
    )
  }

  return (
    <div className="dashboard-body customer-page order-page">

      {/* Page Heading */}
      <div className="page-heading">
        <div>
          <h2>Order Management</h2>
          <p>
            View and review customer orders from ShopBD.
          </p>
        </div>

        <button
          type="button"
          className="date-button"
          onClick={loadOrders}
          disabled={loading}
        >
          <RefreshCw size={14} />
          {' '}
          {loading ? 'Loading...' : 'Refresh'}
        </button>
      </div>

      {/* Error Notification */}
      {error && (
        <div className="customer-alert error">
          <AlertCircle size={17} />
          <span>{error}</span>
        </div>
      )}

      {/* Summary Cards */}
      <div className="customer-summary-grid">

        <div className="customer-summary-card">
          <div className="customer-summary-icon blue">
            <ShoppingCart size={21} />
          </div>

          <div>
            <span>Matching Orders</span>
            <h3>{total.toLocaleString()}</h3>
          </div>
        </div>

        <div className="customer-summary-card">
          <div className="customer-summary-icon green">
            <Banknote size={21} />
          </div>

          <div>
            <span>Current Page</span>
            <h3>{page + 1} / {totalPages}</h3>
          </div>
        </div>

        <div className="customer-summary-card">
          <div className="customer-summary-icon purple">
            <Package size={21} />
          </div>

          <div>
            <span>Current Filter</span>
            <h3 className="customer-role">
              {statusFilter === 'all'
                ? 'All Orders'
                : formatStatus(statusFilter)}
            </h3>
          </div>
        </div>

      </div>

      {/* Orders Table */}
      <section className="panel customer-panel">

        <div className="customer-toolbar">

          <div>
            <h3>Order Records</h3>
            <p>Search and review customer orders.</p>
          </div>

          <div className="customer-filters">

            <div className="customer-search">
              <Search size={17} />

              <input
                type="search"
                value={search}
                onChange={(event) => handleSearch(event.target.value)}
                placeholder="Search order or customer..."
                maxLength={200}
              />
            </div>

            <select
              className="customer-status-filter"
              value={statusFilter}
              onChange={(event) =>
                handleStatusFilter(event.target.value)
              }
            >
              <option value="all">All Status</option>

              {ORDER_STATUSES.map((status) => (
                <option key={status} value={status}>
                  {formatStatus(status)}
                </option>
              ))}
            </select>

          </div>

        </div>

        <div className="table-wrapper">

          <table className="customer-table order-table">

            <thead>
              <tr>
                <th>Order ID</th>
                <th>Customer</th>
                <th>Amount</th>
                <th>Status</th>
                <th>Order Date</th>
                <th>Actions</th>
              </tr>
            </thead>

            <tbody>

              {loading ? (
                <tr>
                  <td colSpan={6}>
                    <LoadingState />
                  </td>
                </tr>
              ) : orders.length > 0 ? (
                orders.map((order) => (
                  <tr key={order.order_id}>

                    <td>
                      <div className="order-id-cell">
                        <ShoppingCart size={16} />
                        <span title={order.order_id}>
                          {order.order_id}
                        </span>
                      </div>
                    </td>

                    <td>
                      <div className="order-customer-cell">
                        <strong>
                          {order.customer_name || 'N/A'}
                        </strong>
                        <span>{order.customer_email || ''}</span>
                      </div>
                    </td>

                    <td>
                      <strong className="order-amount">
                        {formatMoney(
                          order.total_amount_paisa,
                          order.currency
                        )}
                      </strong>
                    </td>

                    <td>
                      <span
                        className={`order-status ${
                          ORDER_STATUSES.includes(order.status)
                            ? order.status
                            : 'unknown'
                        }`}
                      >
                        {formatStatus(order.status)}
                      </span>
                    </td>

                    <td>
                      <div className="order-date-cell">
                        <CalendarDays size={15} />
                        <span>{formatDate(order.created_at)}</span>
                      </div>
                    </td>

                    <td>
                      <div className="customer-actions">
                        <button
                          type="button"
                          className="customer-action view"
                          title="View order details"
                          aria-label={`View order ${order.order_id}`}
                          disabled={detailsLoading}
                          onClick={() =>
                            handleViewDetails(order.order_id)
                          }
                        >
                          <Eye size={16} />
                        </button>
                      </div>
                    </td>

                  </tr>
                ))
              ) : (
                <tr>
                  <td colSpan={6}>
                    <div className="order-empty-state">
                      <ShoppingCart size={30} />
                      <strong>No orders found</strong>
                      <span>
                        Try changing your search or status filter.
                      </span>
                    </div>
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
            {total} orders
          </span>

          <div>

            <button
              type="button"
              className="customer-page-button"
              disabled={page === 0 || loading}
              onClick={() => setPage((current) => current - 1)}
            >
              <ChevronLeft size={15} />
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
              <ChevronRight size={15} />
            </button>

          </div>

        </div>

      </section>

      {/* Details Loading */}
      {detailsLoading && (
        <div className="order-modal-overlay">
          <div className="order-details-loading">
            <RefreshCw className="loading-icon" size={25} />
            <p>Loading order details...</p>
          </div>
        </div>
      )}

      {/* Order Details */}
      {selectedOrder && (
        <OrderDetailsModal
          order={selectedOrder}
          onClose={() => setSelectedOrder(null)}
        />
      )}

    </div>
  )
}
