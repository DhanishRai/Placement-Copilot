import { Link, NavLink, Outlet } from 'react-router-dom'
import { ArrowLeft } from 'lucide-react'
import PixelMark from '../components/ui/PixelMark'
import '../styles/auth.css'

export default function AuthLayout() {
  return <main className="auth-page px-system">
    <aside className="auth-poster">
      <Link to="/" className="auth-brand"><PixelMark />Career Co-Pilot</Link>
      <div className="auth-poster-copy">
        <h2>BUILD YOUR<br />FUTURE.</h2>
        <p>Connect the skills you have with the career you want to pursue.</p>
      </div>
      <svg className="auth-pixels" viewBox="0 0 120 40" aria-hidden="true" shapeRendering="crispEdges">
        <path fill="currentColor" d="M0 32h8v8H0zm16-8h8v8h-8zm8-8h8v8h-8zm24 8h8v8h-8zm8-8h8v8h-8zm8-8h8v8h-8zm24 8h8v8h-8zm8-8h8v8h-8zm8-8h8v8h-8z"/>
      </svg>
    </aside>
    <div className="auth-panel">
      <Link to="/" className="auth-home"><ArrowLeft size={16} aria-hidden="true" />Back to Home</Link>
      <div className="auth-content">
        <nav aria-label="Account access" className="auth-tabs">
          <NavLink to="/login">Login</NavLink><NavLink to="/signup">Sign Up</NavLink>
        </nav>
        <Outlet />
      </div>
    </div>
  </main>
}
