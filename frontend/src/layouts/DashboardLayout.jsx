
import { useState } from 'react'
import { NavLink, Outlet, useNavigate } from 'react-router-dom'

import {
  LayoutDashboard,
  Users,
  ShoppingCart,
  ShieldCheck,
  ClipboardList,
  LogOut,
  Menu,
  X,
  Headset,
  MessageSquare,
} from 'lucide-react'

import useAuth from '../context/useAuth'

export default function DashboardLayout() {
  const { admin, logout } = useAuth()
  const navigate = useNavigate()

  const [sidebarOpen, setSidebarOpen] = useState(false)

  const handleLogout = () => {
    logout()
    navigate('/login', { replace: true })
  }

  const fullName = admin?.full_name || 'Admin User'
  const email = admin?.email || ''
  const role = admin?.role?.replaceAll('_', ' ') || 'Admin'

  const initials = fullName
    .split(' ')
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0].toUpperCase())
    .join('')

  const closeSidebar = () => {
    setSidebarOpen(false)
  }

  return (
    <div className="dashboard">

      {/* Mobile Sidebar Overlay */}
      {sidebarOpen && (
        <button
          type="button"
          className="sidebar-overlay"
          onClick={closeSidebar}
          aria-label="Close navigation"
        />
      )}

      {/* Sidebar */}
      <aside
        className={`sidebar ${sidebarOpen ? 'sidebar-open' : ''}`}
      >

        {/* Brand */}
        <div className="brand">
          <div className="brand-icon">
            <Headset size={24} />
          </div>

          <div>
            <h2>ShopBD</h2>
            <span>Admin Portal</span>
          </div>

          <button
            type="button"
            className="mobile-close"
            onClick={closeSidebar}
            aria-label="Close sidebar"
          >
            <X size={21} />
          </button>
        </div>
        {/* Navigation */}
        <div className="menu-label">
          MAIN MENU
        </div>

        <nav className="navigation">

          {['admin', 'super_admin'].includes(admin?.role) && (
            <NavLink
              to="/dashboard"
              end
              onClick={closeSidebar}
              className={({ isActive }) =>
                `nav-item ${isActive ? 'active' : ''}`
              }
            >
              <LayoutDashboard size={19} />
              <span>Dashboard</span>
            </NavLink>
          )}

          {['admin', 'super_admin'].includes(admin?.role) && (
            <>
              <NavLink
                to="/customers"
                onClick={closeSidebar}
                className={({ isActive }) =>
                  `nav-item ${isActive ? 'active' : ''}`
                }
              >
                <Users size={19} />
                <span>Customers</span>
              </NavLink>

              <NavLink
                to="/orders"
                onClick={closeSidebar}
                className={({ isActive }) =>
                  `nav-item ${isActive ? 'active' : ''}`
                }
              >
                <ShoppingCart size={19} />
                <span>Orders</span>
              </NavLink>
            </>
          )}

          {['admin', 'super_admin', 'support'].includes(admin?.role) && (
            <NavLink
              to="/support"
              onClick={closeSidebar}
              className={({ isActive }) =>
                `nav-item ${isActive ? 'active' : ''}`
              }
            >
              <MessageSquare size={19} />
              <span>Support Inbox</span>
            </NavLink>
          )}

          {['admin', 'super_admin'].includes(admin?.role) && (
            <>
              <NavLink
                to="/admin-management"
                onClick={closeSidebar}
                className={({ isActive }) =>
                  `nav-item ${isActive ? 'active' : ''}`
                }
              >
                <ShieldCheck size={19} />
                <span>Admin Management</span>
              </NavLink>

              <NavLink
                to="/audit-logs"
                onClick={closeSidebar}
                className={({ isActive }) =>
                  `nav-item ${isActive ? 'active' : ''}`
                }
              >
                <ClipboardList size={19} />
                <span>Audit Logs</span>
              </NavLink>
            </>
          )}

        </nav>

        {/* Admin Profile and Logout */}
        <div className="sidebar-bottom">

          <div className="admin-profile">

            <div className="avatar">
              {initials || 'AD'}
            </div>

            <div className="admin-info">
              <strong>{fullName}</strong>
              <span>{role}</span>
            </div>

          </div>

          <button
            type="button"
            className="logout-button"
            onClick={handleLogout}
          >
            <LogOut size={18} />
            <span>Logout</span>
          </button>

        </div>

      </aside>

      {/* Main Content */}
      <main className="main-content">

        {/* Topbar */}
        <header className="topbar">

          <div className="topbar-left">

            <button
              type="button"
              className="mobile-menu"
              onClick={() => setSidebarOpen(true)}
              aria-label="Open navigation"
            >
              <Menu size={23} />
            </button>

            <div>
              <h1>ShopBD Admin Dashboard</h1>

              <p>
                Welcome back, {fullName}
              </p>
            </div>

          </div>

          <div className="topbar-actions">
            <div className="admin-info">
              <strong>{fullName}</strong>
              <span>{email}</span>
            </div>
          </div>

        </header>

        {/* Page Content */}
        <Outlet />

        <footer className="footer">
          ShopBD Customer Support System Â· Admin Portal
        </footer>

      </main>

    </div>
  )
}
