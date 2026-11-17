import { useCallback, useEffect, useState } from 'react'

import {
  Users,
  UserCheck,
  ShieldCheck,
  ShoppingCart,
  RefreshCw,
  Activity,
  ClipboardList,
} from 'lucide-react'

import dashboardService from '../services/dashboardService'

function formatNumber(value) {
  return new Intl.NumberFormat('en-BD').format(value ?? 0)
}

function formatMoney(amountPaisa, currency = 'BDT') {
  try {
    return new Intl.NumberFormat('en-BD', {
      style: 'currency',
      currency,
      maximumFractionDigits: 2,
    }).format((amountPaisa ?? 0) / 100)
  } catch {
    return `${currency} ${((amountPaisa ?? 0) / 100).toFixed(2)}`
  }
}

function formatDate(value) {
  if (!value) return 'N/A'

  const date = new Date(value)

  if (Number.isNaN(date.getTime())) return value

  return date.toLocaleString('en-BD', {
    dateStyle: 'medium',
    timeStyle: 'short',
  })
}

function getStatusClass(status) {
  const normalized = String(status || '').toLowerCase()

  const supportedStatuses = [
    'completed',
    'pending',
    'processing',
  ]

  return supportedStatuses.includes(normalized)
    ? `status status-${normalized}`
    : 'status'
}

function StatCard({ title, value, icon: Icon, description }) {
  return (
    <div className="stat-card">
      <div className="stat-top">
        <div className="stat-icon">
          <Icon size={21} />
        </div>
      </div>

      <p>{title}</p>

      <h3>{formatNumber(value)}</h3>

      <span className="stat-change">
        {description}
      </span>
    </div>
  )
}

function LoadingState() {
  return (
    <div className="dashboard-body">
      <div className="panel">
        <p>Loading dashboard data...</p>
      </div>
    </div>
  )
}

export default function DashboardPage() {
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const loadDashboard = useCallback(async () => {
    setLoading(true)
    setError('')

    try {
      const result = await dashboardService.getSummary(5)
      setData(result)
    } catch (err) {
      const detail = err.response?.data?.detail

      setError(
        typeof detail === 'string'
          ? detail
          : 'Unable to load dashboard data. Please try again.'
      )
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    // Fetch dashboard data when the page loads.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    loadDashboard()
  }, [loadDashboard])

  if (loading && !data) {
    return <LoadingState />
  }

  if (error && !data) {
    return (
      <div className="dashboard-body">
        <div className="panel">
          <h3>Dashboard data unavailable</h3>
          <p>{error}</p>

          <button
            type="button"
            className="date-button"
            onClick={loadDashboard}
          >
            <RefreshCw size={14} />
            {' '}Retry
          </button>
        </div>
      </div>
    )
  }

  if (!data) return null

  const orderStatuses = Object.entries(
    data.orders?.by_status || {}
  )

  const totalOrders = data.orders?.total || 0

  return (
    <div className="dashboard-body">

      {/* Page Heading */}
      <div className="page-heading">
        <div>
          <h2>Dashboard Overview</h2>
          <p>
            Monitor your ShopBD customer support operations.
          </p>
        </div>

        <button
          type="button"
          className="date-button"
          onClick={loadDashboard}
          disabled={loading}
        >
          <RefreshCw size={14} />
          {' '}
          {loading ? 'Refreshing...' : 'Refresh'}
        </button>
      </div>

      {error && (
        <div className="panel">
          <p>{error}</p>
        </div>
      )}

      {/* Statistics */}
      <div className="stats-grid">

        <StatCard
          title="Total Customers"
          value={data.customers?.total}
          icon={Users}
          description="Registered customers"
        />

        <StatCard
          title="Active Customers"
          value={data.customers?.active}
          icon={UserCheck}
          description="Active customer accounts"
        />

        <StatCard
          title="Active Admins"
          value={data.admins?.active}
          icon={ShieldCheck}
          description="Active admin accounts"
        />

        <StatCard
          title="Total Orders"
          value={data.orders?.total}
          icon={ShoppingCart}
          description="All recorded orders"
        />

      </div>

      {/* Order Status and Revenue */}
      <div className="content-grid">

        <section className="panel">

          <div className="panel-heading">
            <div>
              <h3>Order Status Overview</h3>
              <p>Current order distribution</p>
            </div>

            <span className="panel-tag">
              {formatNumber(totalOrders)} Orders
            </span>
          </div>

          {orderStatuses.length > 0 ? (
            <div className="activity-list">

              {orderStatuses.map(([status, count]) => {
                const percentage = totalOrders > 0
                  ? Math.min((count / totalOrders) * 100, 100)
                  : 0

                return (
                  <div key={status}>
                    <div
                      style={{
                        display: 'flex',
                        justifyContent: 'space-between',
                        marginBottom: 8,
                        fontSize: 12,
                      }}
                    >
                      <strong>
                        {status.replaceAll('_', ' ')}
                      </strong>

                      <span>
                        {formatNumber(count)} ({percentage.toFixed(1)}%)
                      </span>
                    </div>

                    <div
                      style={{
                        height: 9,
                        background: '#e2e8f0',
                        borderRadius: 10,
                        overflow: 'hidden',
                      }}
                    >
                      <div
                        style={{
                          width: `${percentage}%`,
                          height: '100%',
                          background: '#3b82f6',
                          borderRadius: 10,
                        }}
                      />
                    </div>
                  </div>
                )
              })}

            </div>
          ) : (
            <p>No order status data available.</p>
          )}

          <div style={{ marginTop: 28 }}>
            <h3>Total Order Value</h3>

            {(data.orders?.total_order_value || []).length > 0 ? (
              data.orders.total_order_value.map((item) => (
                <div
                  key={item.currency}
                  className="revenue-summary"
                  style={{ marginTop: 12 }}
                >
                  <h2>
                    {formatMoney(
                      item.total_amount_paisa,
                      item.currency
                    )}
                  </h2>
                </div>
              ))
            ) : (
              <p>No order value available.</p>
            )}
          </div>

        </section>

        {/* Recent Activities */}
        <section className="panel">

          <div className="panel-heading">
            <div>
              <h3>Recent Admin Activities</h3>
              <p>Latest administrative actions</p>
            </div>

            <Activity size={19} />
          </div>

          <div className="activity-list">

            {(data.recent_activities || []).length > 0 ? (
              data.recent_activities.map((activity, index) => (
                <div
                  className="activity-item"
                  key={`${activity.action}-${activity.created_at}-${index}`}
                >
                  <div className="activity-icon blue">
                    <ClipboardList size={17} />
                  </div>

                  <div>
                    <strong>{activity.action}</strong>

                    <p>
                      {activity.admin_name}
                      {' · '}
                      {activity.entity_type}
                    </p>

                    <span>
                      {formatDate(activity.created_at)}
                    </span>
                  </div>
                </div>
              ))
            ) : (
              <p>No recent activities available.</p>
            )}

          </div>

        </section>

      </div>

      {/* Recent Orders */}
      <section className="panel orders-panel">

        <div className="panel-heading">
          <div>
            <h3>Recent Orders</h3>
            <p>Latest customer orders</p>
          </div>

          <span className="panel-tag">
            Latest 5
          </span>
        </div>

        <div className="table-wrapper">

          <table>
            <thead>
              <tr>
                <th>Order ID</th>
                <th>Customer</th>
                <th>Amount</th>
                <th>Status</th>
                <th>Created At</th>
              </tr>
            </thead>

            <tbody>

              {(data.recent_orders || []).length > 0 ? (
                data.recent_orders.map((order) => (
                  <tr key={order.order_id}>
                    <td className="order-id">
                      {order.order_id}
                    </td>

                    <td>{order.customer_name}</td>

                    <td>
                      {formatMoney(
                        order.total_amount_paisa,
                        order.currency
                      )}
                    </td>

                    <td>
                      <span className={getStatusClass(order.status)}>
                        {order.status}
                      </span>
                    </td>

                    <td>{formatDate(order.created_at)}</td>
                  </tr>
                ))
              ) : (
                <tr>
                  <td colSpan={5} style={{ textAlign: 'center' }}>
                    No recent orders found.
                  </td>
                </tr>
              )}

            </tbody>
          </table>

        </div>

      </section>

    </div>
  )
}
