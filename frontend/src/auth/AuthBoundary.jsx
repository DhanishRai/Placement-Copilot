import { Navigate, Outlet } from 'react-router-dom'
import { useAuth } from './AuthProvider'

export function AuthBoundary({ guestOnly = false }) {
  const { user } = useAuth()
  if (guestOnly) return user ? <Navigate to="/dashboard" replace /> : <Outlet />
  return user ? <Outlet /> : <Navigate to="/login" replace />
}
