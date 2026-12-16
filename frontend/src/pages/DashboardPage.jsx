import { useState } from 'react'
import { Link } from 'react-router-dom'
import { useAuth } from '../auth/AuthProvider'
import { PixelButton } from '../components/ui/PixelControls'
import PixelMark from '../components/ui/PixelMark'

function DashboardFrame({ controls, preview }) {
  return <main className="px-system px-shell">
    <header className="px-top">
      <Link className="intro-brand" to="/"><PixelMark />Career Co-Pilot</Link>
      {controls}
    </header>
    <section className="px-stack py-16">
      {preview && <p className="px-label">Development preview</p>}
      <h1 className="px-heading">Welcome to your dashboard.</h1>
      <p className="px-copy">This space is reserved for your student dashboard.</p>
    </section>
  </main>
}

export function DashboardPreview() {
  return <DashboardFrame preview controls={<Link className="editorial-link" to="/login">Back to login</Link>} />
}

export default function DashboardPage() {
  const { logout } = useAuth()
  const [pending, setPending] = useState(false)
  const [error, setError] = useState('')
  async function signOut() {
    setPending(true)
    setError('')
    try { await logout() }
    catch (failure) { setError(failure.message) }
    finally { setPending(false) }
  }

  return <>
    <DashboardFrame controls={<PixelButton disabled={pending} onClick={signOut}>Log out</PixelButton>} />
    {error && <p role="alert" className="px-shell">{error}</p>}
  </>
}
