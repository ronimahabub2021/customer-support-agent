
import { useEffect, useState } from 'react'

import {
  Search,
  Users,
  UserCheck,
  RefreshCw,
  ChevronLeft,
  ChevronRight,
  ShieldCheck,
  AlertCircle,
  UserPlus,
  Pencil,
  UserX,
} from 'lucide-react'

import useAuth from '../context/useAuth'
import adminManagementService from '../services/adminManagementService'
import AdminCreateModal from '../components/AdminCreateModal'
import AdminEditModal from '../components/AdminEditModal'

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

function formatRole(role) {
  return role?.replaceAll('_', ' ') || 'Unknown'
}

function LoadingState() {
  return (
    <div className="customer-state">
      <RefreshCw className="loading-icon" size={24} />
      <p>Loading administrators...</p>
    </div>
  )
}

export default function AdminsPage() {
  const { admin } = useAuth()

  // Permissions
  const canViewAdmins = [
    'admin',
    'super_admin',
  ].includes(admin?.role)

  const canCreateAdmin = admin?.role === 'super_admin'

  // Admin data
  const [admins, setAdmins] = useState([])
  const [total, setTotal] = useState(0)

  // Search and filters
  const [search, setSearch] = useState('')
  const [roleFilter, setRoleFilter] = useState('all')
  const [statusFilter, setStatusFilter] = useState('all')
  const [page, setPage] = useState(0)

  // Loading and error
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [refreshKey, setRefreshKey] = useState(0)

  // Create modal
  const [createModalOpen, setCreateModalOpen] = useState(false)
  const [creatingAdmin, setCreatingAdmin] = useState(false)

  // Edit modal
  const [editModalOpen, setEditModalOpen] = useState(false)
  const [selectedAdmin, setSelectedAdmin] = useState(null)
  const [updatingAdmin, setUpdatingAdmin] = useState(false)

  // Admin activation/deactivation
  const [deactivatingAdminId, setDeactivatingAdminId] = useState(null)

  const totalPages = Math.max(
    1,
    Math.ceil(total / PAGE_SIZE)
  )

  // Fetch administrators
  useEffect(() => {
    if (!canViewAdmins) {
      return undefined
    }

    let ignore = false

    const fetchAdmins = async () => {
      try {
        const params = {
          limit: PAGE_SIZE,
          offset: page * PAGE_SIZE,
          search,
        }

        if (roleFilter !== 'all') {
          params.role = roleFilter
        }

        if (statusFilter === 'active') {
          params.is_active = true
        } else if (statusFilter === 'inactive') {
          params.is_active = false
        }

        const result = await adminManagementService.getAdmins(params)

        if (ignore) return

        setAdmins(result.items || [])
        setTotal(result.total || 0)
        setError('')
      } catch (err) {
        if (ignore) return

        const detail = err.response?.data?.detail

        setError(
          typeof detail === 'string'
            ? detail
            : 'Unable to load administrators. Please try again.'
        )

        setAdmins([])
        setTotal(0)
      } finally {
        if (!ignore) {
          setLoading(false)
        }
      }
    }

    fetchAdmins()

    return () => {
      ignore = true
    }
  }, [
    canViewAdmins,
    page,
    search,
    roleFilter,
    statusFilter,
    refreshKey,
  ])

  // Search
  const handleSearch = (value) => {
    setLoading(true)
    setError('')
    setSearch(value)
    setPage(0)
  }

  // Role filter
  const handleRoleFilter = (value) => {
    setLoading(true)
    setError('')
    setRoleFilter(value)
    setPage(0)
  }

  // Status filter
  const handleStatusFilter = (value) => {
    setLoading(true)
    setError('')
    setStatusFilter(value)
    setPage(0)
  }

  // Refresh
  const handleRefresh = () => {
    setLoading(true)
    setError('')
    setRefreshKey((current) => current + 1)
  }

  // Pagination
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

  // Create administrator
  const handleCreateAdmin = async (adminData) => {
    if (!canCreateAdmin) return

    setCreatingAdmin(true)

    try {
      await adminManagementService.createAdmin(adminData)

      setCreateModalOpen(false)
      setLoading(true)
      setError('')
      setPage(0)
      setRefreshKey((current) => current + 1)
    } finally {
      setCreatingAdmin(false)
    }
  }

  // Open edit modal
  const handleEditAdmin = (adminItem) => {
    if (!canCreateAdmin || !adminItem) return

    setSelectedAdmin(adminItem)
    setEditModalOpen(true)
  }

  // Update administrator
    // Update administrator
  const handleUpdateAdmin = async (adminId, adminData) => {
    if (!canCreateAdmin) return

    setUpdatingAdmin(true)

    try {
      await adminManagementService.updateAdmin(
        adminId,
        adminData
      )

      setEditModalOpen(false)
      setSelectedAdmin(null)
      setLoading(true)
      setError('')
      setRefreshKey((current) => current + 1)
    } finally {
      setUpdatingAdmin(false)
    }
  }

  // Deactivate administrator
  const handleDeactivateAdmin = async (adminItem) => {
    if (!canCreateAdmin || !adminItem || !admin) {
      return
    }

    if (adminItem.admin_id === admin.admin_id) {
      setError('You cannot deactivate your own account.')
      return
    }

    if (!adminItem.is_active || deactivatingAdminId !== null) {
      return
    }

    const confirmed = window.confirm(
      `Are you sure you want to deactivate ${adminItem.full_name}?\n\nThis administrator will no longer be able to log in.`
    )

    if (!confirmed) return

    setDeactivatingAdminId(adminItem.admin_id)
    setError('')

    try {
      await adminManagementService.deactivateAdmin(
        adminItem.admin_id
      )

      setLoading(true)
      setRefreshKey((current) => current + 1)
    } catch (err) {
      const detail = err.response?.data?.detail

      setError(
        typeof detail === 'string'
          ? detail
          : 'Unable to deactivate administrator. Please try again.'
      )
    } finally {
      setDeactivatingAdminId(null)
    }
  }

  // Activate administrator
  const handleActivateAdmin = async (adminItem) => {
    if (
      !canCreateAdmin ||
      !adminItem ||
      adminItem.is_active ||
      deactivatingAdminId !== null
    ) {
      return
    }

    const confirmed = window.confirm(
      `Are you sure you want to activate ${adminItem.full_name}?\n\nThis administrator will be able to log in again.`
    )

    if (!confirmed) return

    setDeactivatingAdminId(adminItem.admin_id)
    setError('')

    try {
      await adminManagementService.updateAdmin(
        adminItem.admin_id,
        { is_active: true }
      )

      setLoading(true)
      setRefreshKey((current) => current + 1)
    } catch (err) {
      const detail = err.response?.data?.detail

      setError(
        typeof detail === 'string'
          ? detail
          : 'Unable to activate administrator. Please try again.'
      )
    } finally {
      setDeactivatingAdminId(null)
    }
  }

  // Permission check
  if (!canViewAdmins) {
    return (
      <div className="dashboard-body admins-page">
        <div className="customer-alert error">
          <AlertCircle size={18} />
          <span>
            You do not have permission to view Admin Management.
          </span>
        </div>
      </div>
    )
  }

  return (
    <div className="dashboard-body admins-page">

      {/* Page Heading */}
      <div className="page-heading">
        <div>
          <h2>Admin Management</h2>
          <p>
            View and review ShopBD administrator accounts.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {canCreateAdmin && (
            <button
              type="button"
              className="date-button"
              onClick={() => setCreateModalOpen(true)}
              disabled={
                loading ||
                creatingAdmin ||
                updatingAdmin ||
                deactivatingAdminId !== null
              }
            >
              <UserPlus size={15} />
              {' '}
              Create Admin
            </button>
          )}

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
            <Users size={21} />
          </div>
          <div>
            <span>Matching Administrators</span>
            <h3>{total.toLocaleString()}</h3>
          </div>
        </div>

        <div className="customer-summary-card">
          <div className="customer-summary-icon green">
            <UserCheck size={21} />
          </div>
          <div>
            <span>Current Status Filter</span>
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
              {formatRole(admin?.role)}
            </h3>
          </div>
        </div>
      </div>

      {/* Admin Records */}
      <section className="panel customer-panel">
        <div className="customer-toolbar">
          <div>
            <h3>Administrator Records</h3>
            <p>
              Search and review administrator accounts.
            </p>
          </div>

          <div className="customer-filters">
            {/* Search */}
            <div className="customer-search">
              <Search size={17} />
              <input
                type="search"
                value={search}
                onChange={(event) =>
                  handleSearch(event.target.value)
                }
                placeholder="Search name or email..."
                maxLength={100}
              />
            </div>

            {/* Role Filter */}
            <select
              className="customer-status-filter"
              value={roleFilter}
              onChange={(event) =>
                handleRoleFilter(event.target.value)
              }
              aria-label="Filter by administrator role"
            >
              <option value="all">All Roles</option>
              <option value="super_admin">Super Admin</option>
              <option value="admin">Admin</option>
              <option value="support">Support</option>
            </select>

            {/* Status Filter */}
            <select
              className="customer-status-filter"
              value={statusFilter}
              onChange={(event) =>
                handleStatusFilter(event.target.value)
              }
              aria-label="Filter by account status"
            >
              <option value="all">All Status</option>
              <option value="active">Active</option>
              <option value="inactive">Inactive</option>
            </select>
          </div>
        </div>

        {/* Admin Table */}
        <div className="table-wrapper">
          <table className="customer-table admins-table">
            <thead>
              <tr>
                <th>Administrator</th>
                <th>Email</th>
                <th>Role</th>
                <th>Status</th>
                <th>Created</th>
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
              ) : admins.length > 0 ? (
                admins.map((item) => (
                  <tr key={item.admin_id}>
                    {/* Administrator */}
                    <td>
                      <div className="customer-name-cell">
                        <div className="customer-avatar">
                          {(item.full_name || 'A')
                            .charAt(0)
                            .toUpperCase()}
                        </div>

                        <div>
                          <strong>{item.full_name}</strong>
                          <span>
                            {item.admin_id?.slice(0, 12)}
                          </span>
                        </div>
                      </div>
                    </td>

                    {/* Email */}
                    <td>{item.email}</td>

                    {/* Role */}
                    <td>
                      <span
                        className={`admin-role-badge ${item.role}`}
                      >
                        {formatRole(item.role)}
                      </span>
                    </td>

                    {/* Status */}
                    <td>
                      <span
                        className={`customer-status ${
                          item.is_active ? 'active' : 'inactive'
                        }`}
                      >
                        {item.is_active ? 'Active' : 'Inactive'}
                      </span>
                    </td>

                    {/* Created */}
                    <td>{formatDate(item.created_at)}</td>

                    {/* Actions */}
                    <td>
                      <div className="flex items-center gap-2">

                        {/* Edit */}
                        {canCreateAdmin && (
                          <button
                            type="button"
                            className="customer-action"
                            onClick={() => handleEditAdmin(item)}
                            disabled={
                              loading ||
                              updatingAdmin ||
                              deactivatingAdminId !== null
                            }
                            aria-label={`Edit ${item.full_name}`}
                            title="Edit administrator"
                          >
                            <Pencil size={16} />
                          </button>
                        )}

                        {/* Deactivate */}
                        {canCreateAdmin &&
                          item.is_active &&
                          item.admin_id !== admin?.admin_id && (
                            <button
                              type="button"
                              className="customer-action"
                              onClick={() =>
                                handleDeactivateAdmin(item)
                              }
                              disabled={
                                loading ||
                                updatingAdmin ||
                                deactivatingAdminId !== null
                              }
                              aria-label={`Deactivate ${item.full_name}`}
                              title={
                                deactivatingAdminId === item.admin_id
                                  ? 'Deactivating...'
                                  : 'Deactivate administrator'
                              }
                            >
                              <UserX size={16} />
                            </button>
                          )}

                        {/* Activate */}
                        {canCreateAdmin &&
                          !item.is_active && (
                            <button
                              type="button"
                              className="customer-action"
                              onClick={() =>
                                handleActivateAdmin(item)
                              }
                              disabled={
                                loading ||
                                updatingAdmin ||
                                deactivatingAdminId !== null
                              }
                              aria-label={`Activate ${item.full_name}`}
                              title={
                                deactivatingAdminId === item.admin_id
                                  ? 'Activating...'
                                  : 'Activate administrator'
                              }
                            >
                              <UserCheck size={16} />
                            </button>
                          )}
                      </div>
                    </td>
                  </tr>
                ))
              ) : (
                <tr>
                  <td colSpan={6} className="customer-empty">
                    <Users size={28} />
                    <strong>No administrators found</strong>
                    <span>
                      Try changing your search or filters.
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
            {total} administrators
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

      {/* Create Admin Modal */}
      {canCreateAdmin && (
        <AdminCreateModal
          isOpen={createModalOpen}
          onClose={() => {
            if (!creatingAdmin) {
              setCreateModalOpen(false)
            }
          }}
          onSubmit={handleCreateAdmin}
          submitting={creatingAdmin}
        />
      )}

      {/* Edit Admin Modal */}
      {canCreateAdmin && (
        <AdminEditModal
          isOpen={editModalOpen}
          admin={selectedAdmin}
          onClose={() => {
            if (!updatingAdmin) {
              setEditModalOpen(false)
              setSelectedAdmin(null)
            }
          }}
          onSubmit={handleUpdateAdmin}
          submitting={updatingAdmin}
        />
      )}
    </div>
  )
}
