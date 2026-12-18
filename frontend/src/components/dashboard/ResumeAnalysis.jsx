import { useRef, useState } from 'react'
import { FileUp, X } from 'lucide-react'
import { useAuth } from '../../auth/AuthProvider'
import './resume-analysis.css'

const maxBytes = 10 * 1024 * 1024

function checkFile(file) {
  if (!file) return 'Choose a PDF or DOCX resume.'
  if (!/\.(pdf|docx)$/i.test(file.name)) return 'Choose a PDF or DOCX file.'
  if (!file.size || file.size > maxBytes) return 'Resume must be non-empty and at most 10 MB.'
  return ''
}

export default function ResumeAnalysis({ result, onResult }) {
  const { requestAnalysis } = useAuth()
  const input = useRef(null)
  const [file, setFile] = useState(null)
  const [role, setRole] = useState('')
  const [location, setLocation] = useState('')
  const [hours, setHours] = useState('')
  const [consent, setConsent] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  function select(next) {
    const problem = checkFile(next)
    setFile(problem ? null : next)
    setError(problem)
  }

  async function submit(mode) {
    if (busy) return
    if (mode === 'live') {
      const problem = checkFile(file)
      if (problem || !role.trim() || !consent || (hours && !(Number(hours) >= 1 && Number(hours) <= 80))) {
        setError(problem || 'Enter a target role, valid study hours, and consent to external processing.')
        return
      }
    }
    setError('')
    setBusy(true)
    try {
      const form = new FormData()
      if (mode === 'live') {
        form.append('resume', file)
        form.append('target_role', role.trim())
        form.append('consent_external_processing', 'true')
        if (location.trim()) form.append('location', location.trim())
        if (hours) form.append('study_hours_per_week', hours)
      }
      const response = await requestAnalysis(mode, form)
      onResult(response)
    } catch (failure) { setError(failure.message || 'Analysis failed.') }
    finally { setBusy(false) }
  }

  return <div className="ra-page">
    <header className="ds-page-head"><h1>Analyze your resume</h1><p>Compare your experience with a target career role.</p></header>
    <form className="ra-form" onSubmit={event => { event.preventDefault(); submit('live') }}>
      <div className="ra-drop" onDragOver={event => event.preventDefault()} onDrop={event => { event.preventDefault(); select(event.dataTransfer.files[0]) }}>
        <FileUp aria-hidden="true" /><strong>Drop your resume here</strong><span>PDF or DOCX · up to 10 MB</span>
        <input ref={input} type="file" accept=".pdf,.docx,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document" onChange={event => select(event.target.files[0])} aria-label="Select resume" />
      </div>
      {file && <p className="ra-selected">{file.name} · {(file.size / 1024).toFixed(0)} KB <button type="button" onClick={() => { setFile(null); input.current.value = '' }} aria-label="Remove selected resume"><X size={16} /></button></p>}
      <label>Target career role <input required maxLength={120} value={role} onChange={event => setRole(event.target.value)} placeholder="e.g. Data Analyst" /></label>
      <div className="ra-pair"><label>Location (optional)<input maxLength={120} value={location} onChange={event => setLocation(event.target.value)} placeholder="e.g. India" /></label><label>Study hours per week (optional)<input type="number" min="1" max="80" value={hours} onChange={event => setHours(event.target.value)} /></label></div>
      <label className="ra-consent"><input type="checkbox" checked={consent} onChange={event => setConsent(event.target.checked)} /> I consent to external processing of my resume and authorized job-market text for this analysis.</label>
      <button className="ra-primary" disabled={busy} type="submit">{busy ? 'Analyzing…' : 'Analyze resume'}</button>
    </form>
    <section className="ra-demo"><h2>Try a sample analysis</h2><p>Uses a fictional candidate and synthetic job postings. Your selected resume is not used.</p><button type="button" disabled={busy} onClick={() => submit('demo')}>Try a sample analysis</button></section>
    {error && <p role="alert" className="ra-error">{error}</p>}
    {result && <section className="ra-result" role="status"><h2>Analysis ready</h2><p>{result.execution_mode === 'synthetic_demo' ? 'Synthetic demonstration · fictional candidate and market evidence' : 'Live analysis'}</p><p>Target role: {result.report?.target_role || 'Unavailable'}</p><p>Readiness score: {result.report?.readiness_score == null ? 'Not available for this sample' : `${result.report.readiness_score}%`}</p><p>Market sample: {result.report?.market_research?.sample_size ?? 'Unavailable'} postings</p></section>}
  </div>
}
