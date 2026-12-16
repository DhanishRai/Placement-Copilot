import FoundationSpecimen from '../components/landing/FoundationSpecimen'
import Toolkit from '../components/landing/Toolkit'

export default function FoundationPage() {
  return <div className="px-system px-shell">
    <header className="px-top">
      <a className="px-brand" href="#main">Career Co-Pilot</a>
      <span className="px-label">Foundation kit</span>
    </header>
    <main id="main"><FoundationSpecimen /><Toolkit /></main>
  </div>
}
