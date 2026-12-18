import { useEffect, useRef, useState } from 'react'
import { Outlet, useLocation } from 'react-router-dom'
import { useAuth } from '../../auth/AuthProvider'
import Sidebar from './Sidebar'
import TopNavigation from './TopNavigation'
import { workspacePages } from './workspacePages'
import '../../styles/dashboard.css'

export default function DashboardLayout({ preview = false }) {
  const base = preview ? '/dashboard/preview' : '/dashboard'
  const { pathname } = useLocation()
  const current = workspacePages.find(page => page.path === pathname.slice(base.length).replace(/^\/|\/$/g, '')) || workspacePages[0]
  const drawer = useRef(null)
  const { user, logout } = useAuth()
  const [pending, setPending] = useState(false)
  const [error, setError] = useState('')
  const [analysisResult, setAnalysisResult] = useState(null)
  useEffect(() => { if (!user) setAnalysisResult(null) }, [user])
  useEffect(() => { drawer.current.close() }, [pathname])
  useEffect(() => {
    const desktop = window.matchMedia('(min-width: 48rem)')
    const close = () => { if (desktop.matches) drawer.current.close() }
    desktop.addEventListener('change', close)
    return () => desktop.removeEventListener('change', close)
  }, [])

  async function signOut() {
    drawer.current.close()
    setPending(true)
    setError('')
    try { await logout() }
    catch (failure) { setError(failure.message) }
    finally { setPending(false) }
  }
  const session = { preview, pending, signOut }
  return <div className="ds-layout px-system">
    <aside className="ds-desktop"><Sidebar base={base} session={session} /></aside>
    <dialog className="ds-drawer" aria-label="Workspace navigation" ref={drawer}
      onClick={e => { if (e.target === drawer.current) drawer.current.close() }}>
      <Sidebar base={base} session={session} onClose={() => drawer.current.close()} />
    </dialog>
    <div className="ds-column"><TopNavigation key={pathname} title={current.title} base={base} user={user}
      session={session} openSidebar={() => drawer.current.showModal()} />
      <main className="ds-content">
        {error && <p role="alert">{error}</p>}
        <Outlet context={{ base, preview, analysisResult, setAnalysisResult }} />
      </main>
    </div>
  </div>
}
