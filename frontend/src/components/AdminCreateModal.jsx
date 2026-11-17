
import { useState } from 'react'
import { UserPlus, X, AlertCircle, Eye, EyeOff } from 'lucide-react'

const INITIAL_FORM = {
  full_name: '',
  email: '',
  password: '',
  confirm_password: '',
  role: 'support',
}

export default function AdminCreateModal(props) {
  if (!props.isOpen) return null

  return <AdminCreateModalContent {...props} />
}

function AdminCreateModalContent({
  onClose,
  onSubmit,
  submitting = false,
}) {
  const [form, setForm] = useState(INITIAL_FORM)
  const [error, setError] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [showConfirmPassword, setShowConfirmPassword] = useState(false)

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
      password: form.password,
      role: form.role,
    }

    if (payload.full_name.length < 2) {
      setError('Full name must contain at least 2 characters.')
      return
    }

    if (payload.password.length < 8) {
      setError('Password must contain at least 8 characters.')
      return
    }

    if (payload.password.length > 128) {
      setError('Password cannot exceed 128 characters.')
      return
    }

    if (form.confirm_password !== payload.password) {
      setError('Password and Confirm Password do not match.')
      return
    }

    try {
      await onSubmit(payload)
    } catch (err) {
      const detail = err.response?.data?.detail

      setError(
        typeof detail === 'string'
          ? detail
          : 'Unable to create administrator. Please try again.'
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
        aria-labelledby="admin-create-title"
      >
        <div className="customer-modal-heading">
          <div>
            <h3 id="admin-create-title">
              <UserPlus
                size={19}
                className="inline-block mr-2"
              />
              Create Administrator
            </h3>

            <p>
              Create a new ShopBD administrator account.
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
              htmlFor="admin-full-name"
              className="block text-sm font-medium text-slate-700 mb-2"
            >
              Full Name
            </label>

            <input
              id="admin-full-name"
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
              htmlFor="admin-email"
              className="block text-sm font-medium text-slate-700 mb-2"
            >
              Email Address
            </label>

            <input
              id="admin-email"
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
              htmlFor="admin-password"
              className="block text-sm font-medium text-slate-700 mb-2"
            >
              Password
            </label>

            <div className="relative">
              <input
                id="admin-password"
                name="password"
                type={showPassword ? 'text' : 'password'}
                value={form.password}
                onChange={handleChange}
                minLength={8}
                maxLength={128}
                required
                disabled={submitting}
                autoComplete="new-password"
                placeholder="Minimum 8 characters"
                className="w-full rounded-lg border border-slate-300 px-3 py-2.5 pr-11 text-sm outline-none focus:border-blue-500 focus:ring-2 focus:ring-blue-100"
              />

              <button
                type="button"
                onClick={() => setShowPassword((value) => !value)}
                disabled={submitting}
                aria-label={showPassword ? 'Hide password' : 'Show password'}
                className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-500"
              >
                {showPassword ? <EyeOff size={18} /> : <Eye size={18} />}
              </button>
            </div>
          </div>

          <div>
            <label
              htmlFor="admin-confirm-password"
              className="block text-sm font-medium text-slate-700 mb-2"
            >
              Confirm Password
            </label>

            <div className="relative">
              <input
                id="admin-confirm-password"
                name="confirm_password"
                type={showConfirmPassword ? 'text' : 'password'}
                value={form.confirm_password}
                onChange={handleChange}
                minLength={8}
                maxLength={128}
                required
                disabled={submitting}
                autoComplete="new-password"
                placeholder="Re-enter password"
                className="w-full rounded-lg border border-slate-300 px-3 py-2.5 pr-11 text-sm outline-none focus:border-blue-500 focus:ring-2 focus:ring-blue-100"
              />

              <button
                type="button"
                onClick={() => setShowConfirmPassword((value) => !value)}
                disabled={submitting}
                aria-label={
                  showConfirmPassword
                    ? 'Hide confirm password'
                    : 'Show confirm password'
                }
                className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-500"
              >
                {showConfirmPassword
                  ? <EyeOff size={18} />
                  : <Eye size={18} />}
              </button>
            </div>
          </div>

          <div>
            <label
              htmlFor="admin-role"
              className="block text-sm font-medium text-slate-700 mb-2"
            >
              Administrator Role
            </label>

            <select
              id="admin-role"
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
              {submitting ? 'Creating...' : 'Create Admin'}
            </button>
          </div>
        </form>
      </section>
    </div>
  )
}
