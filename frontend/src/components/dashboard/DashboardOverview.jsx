import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { ArrowUpRight, FileUp } from 'lucide-react'
import { analysisService } from '../../services/analysis'
import './overview.css'

const sample = import.meta.env.DEV ? {
  status: 'completed',
  targetRole: 'Data Analyst',
  skillMatch: 72,
  missingSkills: ['SQL joins', 'Power BI', 'Statistical inference'],
  priorities: ['Practice joining tables before building reports.', 'Use the joined data to answer a business question.'],
  roadmap: ['Query a dataset with joins and aggregations.', 'Build a Power BI report from the query results.', 'Explain the uncertainty in one finding.'],
} : null

function NewStudent({ base }) {
  return <>
    <section className="ov-start">
      <span className="ov-start-icon" aria-hidden="true"><FileUp /></span>
      <div><h2>Start with your resume</h2><p>Upload a PDF or DOCX resume, choose your target role, and request a career analysis.</p>
        <Link className="px-button" to={base + '/resume'}>Go to resume upload <ArrowUpRight aria-hidden="true" /></Link>
      </div>
    </section>
    <section className="ov-section"><h2>Your preparation journey</h2>
      <ol className="ov-journey">
        <li><strong>Prepare your resume</strong><p>Include coursework, projects and the tools you used.</p></li>
        <li><strong>Choose a target role</strong><p>Pick the job you want to compare your experience against.</p></li>
        <li><strong>Review your learning plan</strong><p>Use the analysis to decide which skill to practice first.</p></li>
      </ol>
    </section>
  </>
}

function ReportList({ title, items, ordered = false, empty }) {
  const List = ordered ? 'ol' : 'ul'
  return <section className="ov-section"><h2>{title}</h2>
    {items?.length ? <List className="ov-list">{items.map((text, i) => <li key={i}>{text}</li>)}</List> : <p>{empty}</p>}
  </section>
}

function AnalysisReport({ result, isSample }) {
  const match = result.skillMatch
  return <article aria-label="Career analysis">
    {isSample && <p className="ov-sample">Development sample data · Illustrative report</p>}
    <dl className="ov-facts">
      <div><dt>Target career role</dt><dd>{result.targetRole || 'Unavailable'}</dd></div>
      <div><dt>Skill match</dt><dd>{Number.isFinite(match) && match >= 0 && match <= 100 ? match + '%' : 'Unavailable'}</dd></div>
      <div><dt>Analysis status</dt><dd>Completed</dd></div>
    </dl>
    <ReportList title="Identified missing skills" items={result.missingSkills} empty="No skill gaps listed in this report." />
    <ReportList title="Recommended learning priorities" items={result.priorities} ordered empty="No priorities listed in this report." />
    <ReportList title="Personalized learning roadmap" items={result.roadmap} ordered empty="No roadmap steps available." />
  </article>
}

function OverviewContent({ result, base, onRetry, isSample }) {
  switch (result.status) {
    case 'loading':
      return <p role="status">Loading your overview…</p>
    case 'error':
      return <div><p role="alert">Your analysis could not be loaded.</p><button className="px-button px-button--secondary" onClick={onRetry}>Try again</button></div>
    case 'completed':
      return <AnalysisReport result={result} isSample={isSample} />
    default:
      return <NewStudent base={base} />
  }
}

export default function DashboardOverview({ base, preview, analysisResult }) {
  const [result, setResult] = useState({ status: 'loading' })
  const [attempt, setAttempt] = useState(0)
  const [showSample, setShowSample] = useState(false)
  useEffect(() => {
    if (preview) return
    let current = true
    const controller = new AbortController()
    analysisService.getOverview({ signal: controller.signal }).then(response => {
      if (current) setResult(response)
    }).catch(() => {
      if (current) setResult({ status: 'error' })
    })
    return () => { current = false; controller.abort() }
  }, [attempt, preview])

  const isSample = import.meta.env.DEV && preview && showSample
  const overview = preview ? (isSample ? sample : { status: 'empty' }) : result
  function retry() {
    setResult({ status: 'loading' })
    setAttempt(n => n + 1)
  }
  return <div className="ds-overview">
    <header className="ds-page-head"><h1>{(!preview && analysisResult?.report) || overview.status === 'completed' ? 'Your career overview' : 'Welcome to your workspace.'}</h1>
      <p>{overview.status === 'unavailable' ? 'Student analysis data is not connected yet.' : overview.status === 'completed' ? 'Your role, skill gaps and next learning steps.' : 'Plan your next step toward your target role.'}</p>
    </header>
    {import.meta.env.DEV && preview && <label className="ov-preview-control">Preview state
      <select value={showSample ? 'sample' : 'new'} onChange={e => setShowSample(e.target.value === 'sample')}>
        <option value="new">New student</option><option value="sample">Completed analysis · Sample data</option>
      </select>
    </label>}
    {!preview && analysisResult?.report && <section className="ov-start" aria-label="Current session analysis">
      <div><h2>{analysisResult.execution_mode === 'synthetic_demo' ? 'Synthetic demonstration ready' : 'Your analysis is ready'}</h2>
        <p>{analysisResult.execution_mode === 'synthetic_demo' ? 'Fictional candidate and synthetic market evidence.' : 'Your current session report is available.'}</p>
        <p>Target role: {analysisResult.report.target_role}</p>
        <Link className="px-button" to={base + '/results'}>View analysis results <ArrowUpRight aria-hidden="true" /></Link>
      </div>
    </section>}
    {(preview || !analysisResult?.report) && <OverviewContent base={base} result={overview} onRetry={retry} isSample={isSample} />}
  </div>
}
