import { Link, NavLink, Outlet } from 'react-router-dom'
import { ArrowLeft } from 'lucide-react'
import '../styles/auth.css'

export default function AuthLayout() {
  return <main className="auth-page">
    <aside className="auth-poster">
      <Link to="/" className="career-brand auth-brand"><img src="/assets/doodles/mark.svg" alt="" width="40" height="40"/>Career Co-Pilot</Link>
      <div className="auth-poster-copy"><h2 className="display">YOUR FUTURE<br/><span>STARTS HERE.</span></h2>
        <p>One step closer to your dream career.</p></div>
      <img className="auth-mascot object-contain" src="/assets/mascots/originals/waving.png" alt="The graduate in sunglasses waves hello." width="467" height="492"/>
    </aside>
    <div className="auth-panel">
      <Link to="/" className="auth-home"><ArrowLeft size={16} aria-hidden="true"/> Back to Home</Link>
      <div className="auth-content">
        <nav aria-label="Account access" className="auth-tabs">
          <NavLink to="/login">Login</NavLink><NavLink to="/signup">Sign Up</NavLink>
        </nav>
        <Outlet/>
      </div>
    </div>
  </main>
}
