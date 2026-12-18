import { Link, useOutletContext } from 'react-router-dom'
import DashboardOverview from '../components/dashboard/DashboardOverview'
import ResumeAnalysis from '../components/dashboard/ResumeAnalysis'

export default function DashboardPage({ page }) {
  const { base, preview, analysisResult, setAnalysisResult } = useOutletContext()
  if (!page.path) return <DashboardOverview key={base} base={base} preview={preview} />
  if (page.path === 'resume') return <ResumeAnalysis result={analysisResult} onResult={setAnalysisResult} />
  return <>
    <header className="ds-page-head"><h1>{page.title}</h1>
      <p>{page.description}</p>
    </header>
    <section className="ds-placeholder"><page.icon aria-hidden="true" />
      <h2>Module placeholder</h2><p>The {page.title} module is awaiting implementation.</p>
      <Link to={base}>Back to overview</Link>
    </section>
  </>
}
