import { useEffect, useRef } from 'react'
import { Link } from 'react-router-dom'
import { ChevronDown, ChevronRight, Menu, Settings, UserRound } from 'lucide-react'
import { SessionAction } from './Sidebar'

export function Breadcrumbs({ base, title }) {
  return <nav aria-label="Breadcrumb" className="ds-crumbs"><Link to={base}>Workspace</Link>
    <ChevronRight aria-hidden="true" /><span aria-current="page">{title}</span></nav>
}

export function ProfileMenu({ base, user, session }) {
  const menu = useRef(null)
  useEffect(() => {
    function dismiss(event) {
      if (!menu.current.contains(event.target)) menu.current.open = false
    }
    document.addEventListener('pointerdown', dismiss)
    return () => document.removeEventListener('pointerdown', dismiss)
  }, [])
  return <details className="ds-profile" ref={menu}
    onBlur={e => { if (!e.currentTarget.contains(e.relatedTarget)) e.currentTarget.open = false }}
    onKeyDown={e => { if (e.key === 'Escape') { menu.current.open = false; menu.current.querySelector('summary').focus() } }}>
    <summary aria-label="User profile menu"><UserRound /><ChevronDown /></summary>
    <div className="ds-popover"><p>{session.preview ? 'Development preview' : user?.fullName || user?.email || 'Your account'}</p>
      <Link to={base + '/settings'} onClick={() => { menu.current.open = false }}><Settings />Settings</Link>
      <SessionAction {...session} />
    </div>
  </details>
}

export default function TopNavigation({ base, title, user, session, openSidebar }) {
  return <header className="ds-top">
    <button className="ds-toggle ds-icon" aria-label="Open workspace navigation" aria-haspopup="dialog" onClick={openSidebar}><Menu /></button>
    <Breadcrumbs base={base} title={title} />
    {session.preview && <span className="ds-preview">Development preview</span>}
    <ProfileMenu base={base} user={user} session={session} />
  </header>
}
