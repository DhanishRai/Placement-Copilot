import { useEffect, useState } from 'react'
import { Navigate, Outlet, useLocation } from 'react-router-dom'
import { useAuth } from './AuthProvider'

function VerifiedWorkspace({ getCurrentUser }) {
  const [status, setStatus] = useState('checking')
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    let controller
    function verify() {
      controller?.abort()
      const request = new AbortController()
      controller = request
      setStatus('checking')
      getCurrentUser(request.signal).then(
        () => { if (!request.signal.aborted) setStatus('ready') },
        () => { if (!request.signal.aborted) setStatus('unavailable') },
      )
    }
    verify()
    window.addEventListener('focus', verify)
    return () => {
      controller.abort()
      window.removeEventListener('focus', verify)
    }
  }, [getCurrentUser, attempt])

  if (status === 'ready') return <Outlet />
  return <main aria-live="polite">
    {status === 'checking' ? 'Verifying your session...' : <>
      <p>Could not verify your session.</p>
      <button type="button" onClick={() => setAttempt(value => value + 1)}>Try again</button>
    </>}
  </main>
}

export function AuthBoundary({ guestOnly = false }) {
  const { user, getCurrentUser } = useAuth()
  const { pathname } = useLocation()
  if (guestOnly) return user ? <Navigate to="/dashboard" replace /> : <Outlet />
  return user
    ? <VerifiedWorkspace key={pathname} getCurrentUser={getCurrentUser} />
    : <Navigate to="/login" replace />
}
