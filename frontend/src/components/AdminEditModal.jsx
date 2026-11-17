
import { useState } from 'react'
import { UserRoundPen, X, AlertCircle } from 'lucide-react'

export default function AdminEditModal(props) {
  if (!props.isOpen || !props.admin) return null

  return <AdminEditModalContent key={props.admin.admin_id} {...props} />
}

function AdminEditModalContent({
  admin,
  onClose,
  onSubmit,
  submitting = false,
}) {
  const [form, setForm] = useState({
    full_name: admin.full_name || '',
    email: admin.email || '',
    role: admin.role || 'support',
  })

  const [error, setError] = useState('')

  const handleChange = (event) => {
    const { name, value } = event.target

    setForm((current) => ({
      ...current,
      [name]: value,
    }))

    setError('')
  }

  const handleSubmit = async (event) => {
    event.preventDefault()
    setError('')

    const payload = {
      full_name: form.full_name.trim(),
      email: form.email.trim().toLowerCase(),
      role: form.role,
    }

    if (payload.full_name.length < 2) {
      setError('Full name must contain at least 2 characters.')
      return
    }

    if (payload.full_name.length > 100) {
      setError('Full name cannot exceed 100 characters.')
      return
    }

    if (!payload.email) {
      setError('Email address is required.')
      return
    }

    try {
      await onSubmit(admin.admin_id, payload)
    } catch (err) {
      const detail = err.response?.data?.detail

      setError(
        typeof detail === 'string'
          ? detail
          : 'Unable to update administrator. Please try again.'
      )
    }
  }

  return (
    <div
      className="customer-modal-overlay"
      onMouseDown={(event) => {
        if (
          event.target === event.currentTarget &&
          !submitting
        ) {
          onClose()
        }
      }}
    >
      <section
        className="customer-modal"
        role="dialog"
        aria-modal="true"
        aria-labelledby="admin-edit-title"
      >
        <div className="customer-modal-heading">
          <div>
            <h3 id="admin-edit-title">
              <UserRoundPen
                size={19}
                className="inline-block mr-2"
              />
              Edit Administrator
            </h3>

            <p>
              Update administrator account information.
            </p>
          </div>

          <button
            type="button"
            onClick={onClose}
            disabled={submitting}
            aria-label="Close modal"
            className="customer-action"
          >
            <X size={17} />
          </button>
        </div>

        {error && (
          <div className="customer-alert error mt-5" role="alert">
            <AlertCircle size={17} />
            <span>{error}</span>
          </div>
        )}

        <form onSubmit={handleSubmit} className="mt-6 space-y-4">
          <div>
            <label
              htmlFor="edit-admin-full-name"
              className="block text-sm font-medium text-slate-700 mb-2"
            >
              Full Name
            </label>

            <input
              id="edit-admin-full-name"
              name="full_name"
              type="text"
              value={form.full_name}
              onChange={handleChange}
              minLength={2}
              maxLength={100}
              required
              disabled={submitting}
              autoComplete="name"
              placeholder="Enter full name"
              className="w-full rounded-lg border border-slate-300 px-3 py-2.5 text-sm outline-none focus:border-blue-500 focus:ring-2 focus:ring-blue-100"
            />
          </div>

          <div>
            <label
              htmlFor="edit-admin-email"
              className="block text-sm font-medium text-slate-700 mb-2"
            >
              Email Address
            </label>

            <input
              id="edit-admin-email"
              name="email"
              type="email"
              value={form.email}
              onChange={handleChange}
              maxLength={254}
              required
              disabled={submitting}
              autoComplete="email"
              placeholder="admin@example.com"
              className="w-full rounded-lg border border-slate-300 px-3 py-2.5 text-sm outline-none focus:border-blue-500 focus:ring-2 focus:ring-blue-100"
            />
          </div>

          <div>
            <label
              htmlFor="edit-admin-role"
              className="block text-sm font-medium text-slate-700 mb-2"
            >
              Administrator Role
            </label>

            <select
              id="edit-admin-role"
              name="role"
              value={form.role}
              onChange={handleChange}
              disabled={submitting}
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2.5 text-sm outline-none focus:border-blue-500 focus:ring-2 focus:ring-blue-100"
            >
              <option value="support">Support</option>
              <option value="admin">Admin</option>
              <option value="super_admin">Super Admin</option>
            </select>
          </div>

          <div className="flex justify-end gap-3 pt-3">
            <button
              type="button"
              onClick={onClose}
              disabled={submitting}
              className="rounded-lg border border-slate-300 px-4 py-2.5 text-sm font-medium text-slate-600 hover:bg-slate-50 disabled:opacity-50"
            >
              Cancel
            </button>

            <button
              type="submit"
              disabled={submitting}
              className="rounded-lg bg-blue-600 px-4 py-2.5 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50"
            >
              {submitting ? 'Updating...' : 'Update Admin'}
            </button>
          </div>
        </form>
      </section>
    </div>
  )
}
