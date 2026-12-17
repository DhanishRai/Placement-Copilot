import { Link, Navigate, Outlet } from 'react-router-dom'
import { useAuth } from './AuthProvider'

export function AuthBoundary({ guestOnly = false }) {
  const { user, loading, restoreError } = useAuth()
  if (loading) return <main className="px-system px-shell"><p role="status">Checking your session…</p></main>
  if (guestOnly) return user ? <Navigate to="/dashboard" replace /> : <Outlet />
  if (restoreError) return <main className="px-system px-shell"><p role="alert">{restoreError}</p><Link to="/login">Log in</Link></main>
  return user ? <Outlet /> : <Navigate to="/login" replace />
}
