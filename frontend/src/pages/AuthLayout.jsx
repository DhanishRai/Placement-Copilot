import { Link, NavLink, Outlet } from 'react-router-dom'
import { ArrowLeft } from 'lucide-react'
import PixelMark from '../components/ui/PixelMark'
import '../styles/auth.css'

export default function AuthLayout() {
  return <main className="auth-page px-system">
    <aside className="auth-poster">
      <div className="auth-poster-checkers" aria-hidden="true">
        <span /><span /><span /><span />
      </div>
      <Link to="/" className="auth-brand"><PixelMark />Career Co-Pilot</Link>
      <div className="auth-poster-copy">
        <h2>B<b>UI</b>LD YOUR<br />F<b>U</b>TURE.</h2>
        <p>Connect the skills you have with the career you want to pursue.</p>
        <ul className="auth-highlights">
          <li><i aria-hidden="true" />Resume skill &amp; project extraction</li>
          <li><i aria-hidden="true" />Role-based market gap analysis</li>
          <li><i aria-hidden="true" />Personalized 8-week roadmap</li>
        </ul>
      </div>
      <svg className="auth-pixels" viewBox="0 0 360 72" aria-hidden="true" shapeRendering="crispEdges">
        <rect x="0" y="48" width="24" height="24" fill="#E7EB1B" />
        <rect x="24" y="24" width="24" height="24" fill="#E7EB1B" />
        <rect x="48" y="48" width="48" height="24" fill="#E7EB1B" />
        <rect x="72" y="24" width="24" height="24" fill="rgb(253 251 238 / 28%)" />
        <rect x="120" y="24" width="24" height="48" fill="#E7EB1B" />
        <rect x="144" y="0" width="24" height="24" fill="#E7EB1B" />
        <rect x="168" y="48" width="24" height="24" fill="rgb(253 251 238 / 28%)" />
        <rect x="192" y="24" width="48" height="24" fill="#E7EB1B" />
        <rect x="240" y="48" width="24" height="24" fill="#E7EB1B" />
        <rect x="264" y="0" width="24" height="24" fill="rgb(253 251 238 / 28%)" />
        <rect x="288" y="24" width="24" height="48" fill="#E7EB1B" />
        <rect x="312" y="48" width="48" height="24" fill="#E7EB1B" />
        <rect x="336" y="24" width="24" height="24" fill="#E7EB1B" />
      </svg>
    </aside>
    <div className="auth-panel px-grid">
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
