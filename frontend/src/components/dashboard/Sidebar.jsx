import { Link, NavLink } from 'react-router-dom'
import { LogOut, X } from 'lucide-react'
import PixelMark from '../ui/PixelMark'
import { workspacePages } from './workspacePages'

export function SessionAction({ preview, pending, signOut }) {
  return preview
    ? <Link to="/login"><LogOut />Exit preview</Link>
    : <button type="button" disabled={pending} onClick={signOut}><LogOut />{pending ? 'Logging out…' : 'Log out'}</button>
}

export default function Sidebar({ base, onClose, session }) {
  return <div className="ds-sidebar">
    <div className="ds-sidebar-head">
      <Link className="ds-brand" to={base} onClick={onClose}><PixelMark />Career Co-Pilot</Link>
      {onClose && <button className="ds-icon" onClick={onClose} aria-label="Close navigation"><X /></button>}
    </div>
    <nav className="ds-links" aria-label="Workspace navigation">
      {workspacePages.filter(page => !page.path || page.path === 'resume').map(({ path, title, icon: Icon }) => <NavLink end key={title}
        to={path ? base + '/' + path : base} onClick={onClose}><Icon />{title}</NavLink>)}
    </nav>
    <div className="ds-session"><SessionAction {...session} /></div>
  </div>
}
