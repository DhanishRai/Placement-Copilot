import { useEffect, useState } from 'react'
import { Navigate, Outlet } from 'react-router-dom'
import { useAuth } from './AuthProvider'

function VerifiedWorkspace({ getCurrentUser }) {
  const [status, setStatus] = useState('checking')
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    let controller
    let mountedReady = false
    function verify(showChecking = false) {
      controller?.abort()
      const request = new AbortController()
      controller = request
      if (showChecking) setStatus('checking')
      getCurrentUser(request.signal).then(
        () => {
          if (!request.signal.aborted) {
            mountedReady = true
            setStatus('ready')
          }
        },
        () => {
          if (!request.signal.aborted && !mountedReady) setStatus('unavailable')
        },
      )
    }
    verify(true)
    const onFocus = () => verify(false)
    window.addEventListener('focus', onFocus)
    return () => {
      controller.abort()
      window.removeEventListener('focus', onFocus)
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
  if (guestOnly) return user ? <Navigate to="/dashboard" replace /> : <Outlet />
  return user
    ? <VerifiedWorkspace getCurrentUser={getCurrentUser} />
    : <Navigate to="/login" replace />
}
