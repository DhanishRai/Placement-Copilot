import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { ArrowUpRight, BookOpen, Compass, FileUp, Sparkles, Target } from 'lucide-react'
import { analysisService } from '../../services/analysis'
import { ReadinessRing } from './CareerResults'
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
      <div><h2>Start with your resume</h2><p>Share your resume and choose a role you’re considering. We’ll compare the experience you list with a sample of relevant job postings and suggest a place to begin.</p>
        <Link className="px-button" to={base + '/resume'}>Go to resume upload <ArrowUpRight aria-hidden="true" /></Link>
      </div>
    </section>
    <section className="ov-section"><h2>Your preparation journey</h2>
      <ol className="ov-journey">
        <li><strong>Tell your story</strong><p>Include coursework, projects, and the tools you used so your experience is clear.</p></li>
        <li><strong>Choose a role to explore</strong><p>Pick a career you’re interested in. You can compare another role later.</p></li>
        <li><strong>Choose your next step</strong><p>Use your report to decide what to practice first.</p></li>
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
    <ReportList title="Skills to build next" items={result.missingSkills} empty="No skill gaps were listed in this report." />
    <ReportList title="Recommended learning priorities" items={result.priorities} ordered empty="No priorities listed in this report." />
    <ReportList title="Personalized learning roadmap" items={result.roadmap} ordered empty="No roadmap steps available." />
  </article>
}

function CurrentReport({ report, base }) {
  const market = report.market_research || {}
  const gaps = report.gap_report || {}
  const roadmap = report.roadmap || {}
  const priorities = [...(gaps.missing_skills || []), ...(gaps.partial_skills || [])]
    .sort((a, b) => (b.priority_score || 0) - (a.priority_score || 0)).slice(0, 3)
  const plan = report.__learning_plan
  const journeyProgress = report.__learning_progress || []
  const structuredTasks = (plan?.weeks || []).flatMap(week => (week.modules || []).flatMap(module => [
    ...(module.concepts || []).map(concept => ({ task: concept.title, week: week.week_number, key: `${module.id}:concept:${concept.id}` })),
    { task: module.practical_exercise, week: week.week_number, key: `${module.id}:exercise` },
  ]))
  const legacyTasks = (roadmap.weeks || []).flatMap((week, wi) => ['learning_objectives', 'practical_exercises', 'measurable_milestones'].flatMap(field => (week[field] || []).map((task, ti) => ({ task, week: week.week_number || wi + 1, key: `w${wi+1}:${({learning_objectives:'objective',practical_exercises:'exercise',measurable_milestones:'milestone'})[field]}:${ti+1}` }))))
  const allTasks = structuredTasks.length ? structuredTasks : legacyTasks
  const taskProgress = new Map((structuredTasks.length ? journeyProgress : (report.__progress || [])).map(item => [item.task_key, item.completed]))
  const completedCount = allTasks.filter(item => taskProgress.get(item.key)).length
  const nextTask = allTasks.find(item => !taskProgress.get(item.key))
  const currentWeek = nextTask?.week || plan?.weeks?.at(-1)?.week_number || roadmap.weeks?.at(-1)?.week_number || roadmap.weeks?.length || 1
  const progressPercent = allTasks.length ? Math.round(completedCount / allTasks.length * 100) : 0
  const planTasks = new Map(journeyProgress.map(item => [item.task_key, item.completed]))
  const modules = (plan?.weeks || []).flatMap(week => week.modules || [])
  const completedModules = modules.filter(module => planTasks.get(`${module.id}:module`)).length
  const completedWeeks = (plan?.weeks || []).filter(week => planTasks.get(`w${week.week_number}:week`)).length
  const attempts = (report.__assessment_summaries || []).flatMap(week => week.attempts || [])
  const scoredWeeks = (report.__assessment_summaries || []).filter(week => Number.isFinite(week.average_percentage) && week.attempt_count > 0)
  const totalAttempts = scoredWeeks.reduce((sum, week) => sum + week.attempt_count, 0)
  const averageScore = totalAttempts ? Math.round(scoredWeeks.reduce((sum, week) => sum + week.average_percentage * week.attempt_count, 0) / totalAttempts) : null
  const weeklyScores = (report.__assessment_summaries || []).map(week => ({
    week: week.week_number,
    latest: week.attempts?.[0],
  }))
  const lastModule = modules.find(module => module.id === report.__last_accessed_module)
  const currentModule = (lastModule && !planTasks.get(`${lastModule.id}:module`) ? lastModule : null) || modules.find(module => !planTasks.get(`${module.id}:module`))
  const reviewTopics = [...new Set((report.__assessment_summaries || []).flatMap(week => week.attempts?.[0]?.topics_to_review || []))]
  const strengths = (gaps.matched_skills || []).slice(0, 3).map(skill => skill.market_skill)
  const firstPriority = priorities[0]?.market_skill
  const mentorSummary = strengths.length
    ? `Your resume shows evidence of ${strengths.join(', ')}${strengths.length === 1 ? '' : ', giving you a useful starting point'}.`
    : 'Your resume gives us a starting point, though this report did not confirm matched technical skills.'
  const focusSummary = firstPriority
    ? ` Your next focus is ${firstPriority}${priorities[0].unmet_prerequisites?.length ? `, after reviewing ${priorities[0].unmet_prerequisites.join(' and ')}` : ''}.`
    : ' No missing or partial technical skills were identified in this report.'
  return <div className="ov-report">
    <section className="ov-score-panel px-grid">
      <ReadinessRing value={report.readiness_score} />
      <div className="ov-score-copy">
        <p className="ov-eyebrow">
          <svg className="ov-px-accent" viewBox="0 0 36 12" aria-hidden="true" shapeRendering="crispEdges">
            <rect x="0" y="0" width="12" height="12" fill="#0101FF" />
            <rect x="12" y="6" width="6" height="6" fill="#E7EB1B" />
            <rect x="24" y="0" width="12" height="12" fill="#E7EB1B" />
          </svg>
          Your target role
        </p>
        <h2>{report.target_role || 'Career analysis'}</h2>
        <p>We reviewed {market.sample_size ?? 0} job postings for this snapshot. It may not represent the full market.</p>
      </div>
    </section>

    <div className="ov-stat-row">
      <div><strong>{gaps.matched_skills?.length || 0}</strong><span>Skills with resume evidence</span></div>
      <div><strong>{gaps.missing_skills?.length || 0}</strong><span>Not listed in resume</span></div>
      <div><strong>{gaps.partial_skills?.length || 0}</strong><span>Related experience</span></div>
    </div>

    <div className="ov-split-grid">
      <div className="ov-stack">
        <section className="ov-card ov-mentor-summary">
          <h2 className="ov-card-title"><Compass size={18} aria-hidden="true" /> Where you stand</h2>
          <p>{mentorSummary}{focusSummary}</p>
          <p className="ov-disclaimer">Your score reflects technical skills shown in your resume compared with eligible requirements in this sample. It does not measure your full ability or predict hiring.</p>
        </section>

        <section className="ov-card">
          <div className="ov-section-head">
            <h2 className="ov-card-title"><Target size={18} aria-hidden="true" /> Next learning priorities</h2>
            <Link to={base + '/skill-gaps'}>View skill gaps</Link>
          </div>
          {priorities.length ? <>
            <p className="ov-card-note">These skills appeared among the higher priorities in the postings reviewed. A skill not listed on your resume may still be one you know.</p>
            <ol className="ov-priorities">{priorities.map((skill, i) => <li key={`${skill.market_skill}-${i}`}><strong>{skill.market_skill}</strong><span>{skill.priority} priority · mentioned in {skill.posting_count} posting{skill.posting_count === 1 ? '' : 's'}</span></li>)}</ol>
          </> : <p className="ov-card-note">No partial or missing technical skills were identified in this report.</p>}
        </section>
      </div>

      <div className="ov-stack">
        <section className="ov-roadmap px-grid">
          <div className="ov-roadmap-head">
            <div>
              <p className="ov-eyebrow">Your learning roadmap</p>
              <h2>{roadmap.weeks?.length || 0} week plan</h2>
            </div>
            <span className="ov-hours-pill">{roadmap.available_hours_per_week == null ? 'Weekly hours not specified' : `${roadmap.available_hours_per_week} hrs / week`}</span>
          </div>
          <div className="ov-progress-bar" aria-hidden="true"><span style={{ width: `${progressPercent}%` }} /></div>
          <p>You’ve completed {progressPercent}% of the learning tasks{nextTask ? ` · Week ${currentWeek} is next` : ' · you’ve completed the listed tasks'}.</p>
          {nextTask && <p className="ov-next-task"><strong>Your next step:</strong> {nextTask.task}</p>}
          <Link className="px-button px-button--secondary" to={base + '/learning-roadmap'}>Continue learning <ArrowUpRight size={16} /></Link>
        </section>

        {plan && <section className="ov-journey-summary">
          <div className="ov-section-head"><h2 className="ov-card-title"><BookOpen size={18} aria-hidden="true" /> Your learning journey</h2><span>{completedModules} / {modules.length} modules · {completedWeeks} / {plan.weeks.length} weeks</span></div>
          <div className="ov-journey-stats">
            <div><strong>{progressPercent}%</strong><span>Learning tasks done</span></div>
            <div><strong>{averageScore == null ? '—' : `${averageScore}%`}</strong><span>Average quiz score</span></div>
            <div><strong>{attempts.length}</strong><span>Quiz attempts</span></div>
          </div>
          <h3>Your quiz progress by week</h3>
          {weeklyScores.some(item => item.latest) ? <div className="ov-performance px-grid" role="list" aria-label="Latest weekly quiz scores">{weeklyScores.map(item => <div role="listitem" key={item.week} title={item.latest ? `Week ${item.week}: ${item.latest.percentage}%` : `Week ${item.week}: not attempted`}><span style={{ height: `${item.latest?.percentage || 0}%` }} /><small>W{item.week}</small></div>)}</div> : <p>No weekly assessments completed yet.</p>}
          <p><strong>Current topic:</strong> {currentModule?.title || 'You’ve completed all listed topics'}</p>
          {reviewTopics.length > 0 && <p><strong>Worth another look:</strong> {reviewTopics.join(', ')}</p>}
          <Link className="px-button px-button--secondary" to={base + '/learning-roadmap'}>Continue learning <ArrowUpRight size={16} /></Link>
        </section>}
      </div>
    </div>

    <div className="ov-footer-bar">
      <Link className="ov-market-link" to={base + '/market-insights'}>Explore market insights <ArrowUpRight size={16} /></Link>
      <div className="ov-actions">
        <Link className="px-button ov-full-report" to={base + '/results'}>View full analysis <ArrowUpRight aria-hidden="true" /></Link>
        <Link className="px-button px-button--secondary" to={base + '/resume'}>Analyze upgraded resume <ArrowUpRight aria-hidden="true" /></Link>
      </div>
    </div>
  </div>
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

export default function DashboardOverview({ base, preview, analysisResult, analysisHistory = [], onSelectAnalysis }) {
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
    {!preview && analysisResult?.report && <>
      {analysisHistory.length > 1 && <label className="ov-history-select">Assessment history<select value={analysisResult.analysis_id || ''} onChange={event => { const record = analysisHistory.find(item => item.analysis_id === event.target.value); if (record) onSelectAnalysis?.(record) }}><option value="">Latest assessment</option>{analysisHistory.map((record, index) => <option key={record.analysis_id} value={record.analysis_id}>{record.target_role} · {new Date(record.created_at).toLocaleDateString()} · Version {analysisHistory.length - index}</option>)}</select></label>}
      {(() => {
        const selectedIndex = analysisHistory.findIndex(item => item.analysis_id === analysisResult.analysis_id)
        const previous = analysisHistory[selectedIndex >= 0 ? selectedIndex + 1 : 1]
        if (!previous) return null
        const comparableRole = (previous.target_role || '').trim().toLowerCase() === (analysisResult.report.target_role || '').trim().toLowerCase()
        const currentScore = analysisResult.report.readiness_score
        const priorScore = previous.readiness_score
        const currentMissing = new Set((analysisResult.report.gap_report?.missing_skills || []).map(skill => skill.market_skill))
        const priorMissing = new Set(previous.missing_skills || [])
        const improved = [...priorMissing].filter(skill => !currentMissing.has(skill))
        const newGaps = [...currentMissing].filter(skill => !priorMissing.has(skill))
        return <section className="ov-history-compare" aria-label="Assessment comparison">
          <h2>Compared with previous assessment</h2>
          <p>{previous.target_role} · {new Date(previous.created_at).toLocaleDateString()}</p>
          {!comparableRole
            ? <p>The target role changed, so readiness and skill-gap results are not directly comparable.</p>
            : Number.isFinite(currentScore) && Number.isFinite(priorScore)
            ? <p>Resume-based technical coverage: {currentScore - priorScore > 0 ? '+' : ''}{currentScore - priorScore} percentage points ({priorScore}% to {currentScore}%).</p>
            : <p>Readiness comparison is unavailable because one assessment has no eligible score.</p>}
          {comparableRole && (improved.length > 0 || newGaps.length > 0) && <p>{improved.length ? `No longer listed as missing: ${improved.join(', ')}.` : ''}{improved.length && newGaps.length ? ' ' : ''}{newGaps.length ? `Newly listed as missing: ${newGaps.join(', ')}.` : ''}</p>}
          {comparableRole && !improved.length && !newGaps.length && <p>The missing-skill list is unchanged.</p>}
        </section>
      })()}
      {analysisResult.execution_mode === 'synthetic_demo' && <p className="ov-sample">Synthetic demonstration · fictional candidate and market evidence</p>}
      <CurrentReport report={{ ...analysisResult.report, __progress: analysisResult.progress || [],
        __learning_plan: analysisResult.learning_plan, __learning_progress: analysisResult.learning_progress || [],
        __last_accessed_module: analysisResult.last_accessed_module, __assessment_summaries: analysisResult.assessment_summaries || [] }} base={base} />
    </>}
    {(preview || !analysisResult?.report) && <OverviewContent base={base} result={overview} onRetry={retry} isSample={isSample} />}
  </div>
}
