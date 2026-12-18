import { useRef, useState } from 'react'
import { FileUp, X } from 'lucide-react'
import { useNavigate } from 'react-router-dom'
import { useAuth } from '../../auth/AuthProvider'
import { Profile } from './CareerResults'
import './resume-analysis.css'

const maxBytes = 10 * 1024 * 1024

function checkFile(file) {
  if (!file) return 'Choose a PDF or DOCX resume.'
  if (!/\.(pdf|docx)$/i.test(file.name)) return 'Choose a PDF or DOCX file.'
  if (!file.size || file.size > maxBytes) return 'Resume must be non-empty and at most 10 MB.'
  return ''
}

export default function ResumeAnalysis({ base, result, onResult, onHistory }) {
  const navigate = useNavigate()
  const { requestAnalysis, getLatestAnalysis, getSavedAnalyses, getLearningPlan } = useAuth()
  const input = useRef(null)
  const [file, setFile] = useState(null)
  const [role, setRole] = useState('')
  const [location, setLocation] = useState('')
  const [hours, setHours] = useState('')
  const [consent, setConsent] = useState(false)
  const [busy, setBusy] = useState(false)
  const [dragging, setDragging] = useState(false)
  const [error, setError] = useState('')

  function select(next) {
    if (!next) {
      setError('No file was received. Click "Browse PDF or DOCX" to choose your resume.')
      return
    }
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
      if (mode === 'live') {
        // The established POST response remains unchanged; retrieve the saved
        // record so its database id and learning progress are available now.
        const latest = await getLatestAnalysis()
        const saved = latest.analysis
        if (!saved) throw new Error('The analysis completed but its saved report could not be retrieved. Please refresh your dashboard.')
        const [history, learning] = await Promise.all([
          getSavedAnalyses().catch(() => ({ analyses: [] })),
          getLearningPlan(saved.analysis_id),
        ])
        onResult({ execution_mode: 'live', data_mode: saved.market_data_mode,
          analysis_id: saved.analysis_id, created_at: saved.created_at,
          report: saved.report, progress: saved.progress || [], learning_plan: learning.plan,
          learning_progress: learning.progress || [], last_accessed_module: learning.last_accessed_module,
          assessment_summaries: learning.assessment_summaries || [] })
        onHistory?.(history.analyses || [])
      } else onResult(response)
      navigate(base + '/results')
    } catch (failure) { setError(failure.message || 'Analysis failed.') }
    finally { setBusy(false) }
  }

  return <div className="ra-page">
    <header className="ds-page-head"><h1>Review your resume</h1><p>Choose a career role to see how the experience on your resume compares with a sample of relevant job postings.</p></header>
    <section className="ra-demo"><h2>Try a sample analysis</h2><p>Uses a fictional candidate and synthetic job postings. Your selected resume is not used.</p><button type="button" disabled={busy} onClick={() => submit('demo')}>Try a sample analysis</button></section>
    <form className="ra-form" onSubmit={event => { event.preventDefault(); submit('live') }}>
      <label
        htmlFor="resume-file-input"
        className={`ra-drop${dragging ? ' ra-drop--active' : ''}`}
        onDragEnter={event => { event.preventDefault(); event.stopPropagation(); setDragging(true) }}
        onDragOver={event => { event.preventDefault(); event.stopPropagation(); setDragging(true) }}
        onDragLeave={event => { event.preventDefault(); event.stopPropagation(); setDragging(false) }}
        onDrop={event => {
          event.preventDefault()
          event.stopPropagation()
          setDragging(false)
          select(event.dataTransfer?.files?.[0])
        }}
      >
        <FileUp aria-hidden="true" />
        <strong>{file ? file.name : 'Drop your resume here'}</strong>
        <span>{file ? `${(file.size / 1024).toFixed(0)} KB · Ready to analyze` : 'PDF or DOCX · up to 10 MB'}</span>
        <span className="ra-browse">{file ? 'Change file' : 'Browse PDF or DOCX'}</span>
      </label>
      <input
        id="resume-file-input"
        ref={input}
        className="ra-file-input"
        type="file"
        accept=".pdf,.docx,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        onChange={event => select(event.target.files?.[0])}
        aria-label="Select resume"
      />
      {file && <p className="ra-selected">{file.name} · {(file.size / 1024).toFixed(0)} KB <button type="button" onClick={() => { setFile(null); input.current.value = '' }} aria-label="Remove selected resume"><X size={16} /></button></p>}
      <label>Target career role <input required maxLength={120} value={role} onChange={event => setRole(event.target.value)} placeholder="e.g. Data Analyst" /></label>
      <div className="ra-pair"><label>Location (optional)<input maxLength={120} value={location} onChange={event => setLocation(event.target.value)} placeholder="e.g. India" /></label><label>Study hours per week (optional)<input type="number" min="1" max="80" value={hours} onChange={event => setHours(event.target.value)} /></label></div>
      {location.trim() && location.trim().toLowerCase() !== 'india' && <p className="ra-location-choice">City searches may return fewer than ten analyzed postings. <button type="button" onClick={() => setLocation('India')}>Search across India instead</button> (changes your requested location).</p>}
      <label className="ra-consent"><input type="checkbox" checked={consent} onChange={event => setConsent(event.target.checked)} /> I agree to have my resume and authorized job-posting text reviewed by external providers for this analysis.</label>
      <button className="ra-primary" disabled={busy} type="submit">{busy ? 'Analyzing…' : result?.analysis_id ? 'Analyze upgraded resume' : 'Analyze resume'}</button>
    </form>
    {error && <p role="alert" className="ra-error">{error}</p>}
    {result && <section className="ra-result" role="status"><h2>Your report is ready</h2><p>{result.execution_mode === 'synthetic_demo' ? 'Fictional demonstration · this is not an analysis of your resume' : 'Resume and job-posting review'}</p><p>Target role: {result.report?.target_role || 'Unavailable'}</p><p>Resume skill coverage: {result.report?.readiness_score == null ? 'Not available for this sample' : `${result.report.readiness_score}%`}</p><p>Job postings reviewed: {result.report?.market_research?.sample_size ?? 'Unavailable'}</p></section>}
    {result?.report?.student_profile && <Profile profile={result.report.student_profile.source_profile || result.report.student_profile} />}
  </div>
}
