import { Link, useNavigate } from 'react-router-dom'
import { useMemo, useState } from 'react'
import { CircleHelp, ExternalLink } from 'lucide-react'
import './career-results.css'

const meta = {
  results: ['Career analysis results', 'Your profile, market evidence, skill gaps and roadmap.'],
  'market-insights': ['Market Insights', 'Validated requirements from analyzed job postings.'],
  'skill-gaps': ['Skill Gaps', 'Technical skill coverage against market evidence.'],
  'learning-roadmap': ['Learning Roadmap', 'An eight-week plan built from your identified priorities.'],
}

function List({ title, items, render = item => item }) {
  if (!items?.length) return null
  return <div className="cr-list"><h3>{title}</h3><ul>{items.map((item, index) => <li key={index}>{render(item)}</li>)}</ul></div>
}

export function ReadinessRing({ value, label = 'Career readiness' }) {
  const valid = typeof value === 'number' && Number.isFinite(value) && value >= 0 && value <= 100
  const progress = valid ? value : 0
  return <div className="cr-ring-wrap"><div className="cr-ring" role="img" aria-label={valid ? `${label}: ${value}%` : `${label}: not available`} style={{ '--ring-progress': `${progress * 3.6}deg` }}><div><strong>{valid ? `${value}%` : '—'}</strong><small>{valid ? label : 'Not available'}</small></div></div></div>
}

function GapList({ title, items }) {
  return <List title={title} items={items} render={skill => <>
    <strong>{skill.market_skill}</strong> <span>· {skill.priority} priority</span>
    {skill.status === 'matched' && <span> · Found in your resume</span>}
    {skill.status === 'missing' && <span> · Not found in your resume</span>}
    {skill.status === 'partial' && <span> · Some related experience found</span>}
    {skill.posting_count > 0 && <span> · {skill.posting_count}{Number.isInteger(skill.sample_size) ? ` of ${skill.sample_size}` : ''} jobs · {Math.round((skill.demand_frequency || 0) * 100)}%</span>}
    {skill.unmet_prerequisites?.length > 0 && <p>Build these first: {skill.unmet_prerequisites.join(', ')}</p>}
  </>} />
}

function demandLabel(skill, sampleSize) {
  const count = Number.isInteger(skill?.posting_count) ? skill.posting_count : null
  const frequency = Number.isFinite(skill?.demand_frequency) ? Math.round(skill.demand_frequency * 100) : null
  return [count == null ? null : `${count}${Number.isInteger(sampleSize) ? ` of ${sampleSize}` : ''} jobs`, frequency == null ? null : `${frequency}% of analyzed postings`].filter(Boolean).join(' · ')
}

function assessmentText({ profile, gaps, role, sampleSize, score }) {
  const skills = (profile?.technical_skills || []).map(item => item?.name).filter(Boolean)
  const matched = gaps?.matched_skills || []
  const partial = gaps?.partial_skills || []
  const missing = gaps?.missing_skills || []
  const strengths = [...new Set([...matched.map(item => item.market_skill), ...skills])].slice(0, 3)
  const alignment = sampleSize >= 10 ? 'The available job sample supports a comparison with current role requirements.' : `The comparison is provisional because only ${sampleSize ?? 0} postings were analyzed.`
  const strengthSentence = strengths.length
    ? `Your resume presents experience in ${strengths.join(', ')}, which gives you a starting point for ${role || 'your target role'}.`
    : `Your resume provides a starting profile for ${role || 'your target role'}, although no matched technical strengths are available in this report.`
  const coverageSentence = score == null
    ? 'A readiness score is unavailable for this sample; this does not mean you are unqualified.'
    : `The resume-based technical coverage score is ${score}%; it measures evidence coverage, not hiring likelihood or proven proficiency.`
  const gapSentence = missing.length || partial.length
    ? `${missing.length} skills were not found in the resume and ${partial.length} have partial matches; these are evidence gaps to review, not confirmed knowledge gaps.`
    : 'No missing or partial technical evidence was identified in the analyzed requirements.'
  return `${strengthSentence} ${alignment} ${coverageSentence} ${gapSentence}`
}

function recommendationsFor(gaps, roadmap) {
  const missing = [...(gaps?.missing_skills || []), ...(gaps?.partial_skills || [])]
    .sort((a, b) => ({ high: 0, medium: 1, low: 2 }[a.priority] ?? 3) - ({ high: 0, medium: 1, low: 2 }[b.priority] ?? 3) || (b.demand_frequency || 0) - (a.demand_frequency || 0))
  const items = []
  for (const skill of missing) {
    const prereqs = skill.unmet_prerequisites || skill.prerequisites || []
    const week = (roadmap?.weeks || []).find(entry => (entry.skills_to_learn || []).some(name => name === skill.market_skill))
    if (prereqs.length) items.push(`Build ${prereqs.join(' and ')} before focusing on ${skill.market_skill}.`)
    else if (week?.practical_exercises?.[0]) items.push(`${skill.market_skill}: ${week.practical_exercises[0]}`)
    else items.push(`Review ${skill.market_skill} against the job evidence and choose a practical exercise to build experience.`)
    if (items.length === 3) break
  }
  for (const week of roadmap?.weeks || []) {
    if (items.length >= 3) break
    const task = week.practical_exercises?.[0] || week.learning_objectives?.[0]
    if (task && !items.includes(task)) items.push(task)
  }
  return items.slice(0, 3)
}

export function Summary({ report, market, gaps, result }) {
  const priorities = [...(gaps.missing_skills || []), ...(gaps.partial_skills || [])]
    .sort((a, b) => (b.priority_score || 0) - (a.priority_score || 0)).slice(0, 5)
  return <section className="cr-section"><h2>Analysis summary</h2><dl className="cr-facts">
    <div><dt>Target role</dt><dd>{report.target_role}</dd></div>
    <div><dt>Requested location</dt><dd>{report.target_location || 'India default'}</dd></div>
    <div><dt>Readiness</dt><dd>{report.readiness_score == null ? 'Unavailable for this sample' : `${report.readiness_score}%`}</dd></div>
    <div><dt>Analyzed postings</dt><dd>{market.sample_size ?? 'Unavailable'}</dd></div>
    <div><dt>Matched skills</dt><dd>{gaps.matched_skills?.length ?? 0}</dd></div>
    <div><dt>Missing skills</dt><dd>{gaps.missing_skills?.length ?? 0}</dd></div>
    <div><dt>Market retrieved</dt><dd>{market.retrieved_at ? new Date(market.retrieved_at).toLocaleString() : 'Unavailable'}</dd></div>
    <div><dt>Source mode</dt><dd>{result.execution_mode === 'synthetic_demo' ? 'Synthetic demonstration' : market.data_mode || 'Unavailable'}</dd></div>
  </dl><List title="Top learning priorities" items={priorities} render={item => `${item.market_skill} · ${item.priority} priority · ${Math.round((item.demand_frequency || 0) * 100)}% observed demand`} /></section>
}

export function Profile({ profile }) {
  return <section className="cr-section"><h2>Resume profile</h2>
    <TagList title="Technical skills" items={profile.technical_skills} />
    <TagList title="Soft skills" items={profile.soft_skills} />
    <List title="Education" items={profile.education} render={item => [item.degree, item.institution, item.graduation_year, item.cgpa == null ? null : `CGPA ${item.cgpa}${item.cgpa_scale ? `/${item.cgpa_scale}` : ''}`].filter(Boolean).join(' · ')} />
    <List title="Projects" items={profile.projects} /><List title="Certifications" items={profile.certifications} />
    <List title="Internships" items={profile.internships} /><List title="Work experience" items={profile.work_experience} />
    {!profile.technical_skills?.length && <p>No technical skills were verified from this resume.</p>}
  </section>
}

function TagList({ title, items = [] }) {
  if (!items.length) return null
  return <div className="cr-profile-block"><h3>{title}</h3><div className="cr-tags">{items.map((item, index) => <span className="cr-tag" key={`${item.name}-${index}`}>{item.name}{item.origin && <small> · {item.origin}</small>}
    {item.evidence && <details><summary>Resume evidence</summary><p>{item.evidence}</p></details>}</span>)}</div></div>
}

function Market({ market, synthetic, warnings }) {
  const skills = [...(market.skills || [])].sort((a, b) => b.posting_count - a.posting_count)
  const postingsById = new Map((market.postings || []).map(post => [post.source_id, post]))
  const [topSkills, additionalSkills] = [skills.slice(0, 8), skills.slice(8)]
  const postings = market.postings || []
  const [topPostings, morePostings] = [postings.slice(0, 5), postings.slice(5)]
  const postingCard = post => <article className="cr-job" key={post.source_id}>
    <h3>{post.title || 'Job posting'}</h3><p>{[post.company, post.location, post.source].filter(Boolean).join(' · ')}</p>
    {post.source_url && <a href={post.source_url} target="_blank" rel="noopener noreferrer">View source <ExternalLink size={14} /></a>}
  </article>
  const skillRow = skill => <div className="cr-demand-row" key={skill.name}>
      <div className="cr-demand-label"><strong>{skill.name}</strong><span>{demandLabel(skill, market.sample_size)}{skill.category ? ` · ${skill.category}` : ''}</span></div>
      <div className="cr-demand-track"><span style={{ width: `${Math.max(0, Math.min(100, skill.demand_frequency * 100))}%` }} /></div>
      <details className="cr-supporting-postings"><summary>View supporting job postings ({skill.evidence_posting_ids.length})</summary>
        <ul>{skill.evidence_posting_ids.map(id => {
          const post = postingsById.get(id)
          if (!post) return null
          return <li key={id}>
            {post.title && <strong>{post.title}</strong>}
            {post.company && <span>{post.title ? ' · ' : ''}{post.company}</span>}
            {post.location && <span>{(post.title || post.company) ? ' · ' : ''}{post.location}</span>}
            {post.source_url && <a href={post.source_url} target="_blank" rel="noopener noreferrer">Open original posting</a>}
          </li>
        })}</ul>
      </details>
    </div>
  return <section className="cr-section"><h2>Market Insights</h2>
    <div className="cr-market-meta"><span><strong>{market.sample_size ?? 0}</strong> analyzed job postings</span><span>{market.data_mode || 'Market data'}{market.retrieved_at ? ` · Retrieved ${new Date(market.retrieved_at).toLocaleDateString()}` : ''}</span></div>
    <p>{synthetic ? 'Fictional postings for demonstration only.' : 'Demand reflects this analyzed sample, not the entire job market.'}</p>
    <h3 className="cr-subhead">In-demand skills</h3><div className="cr-demand" aria-label="Ranked skill demand">{topSkills.map(skillRow)}</div>
    {additionalSkills.length > 0 && <details className="cr-more"><summary>Show {additionalSkills.length} more skills</summary><div className="cr-demand">{additionalSkills.map(skillRow)}</div></details>}
    {!skills.length && <p>No validated skill requirements were extracted from this sample.</p>}
    <h3 className="cr-subhead">Relevant job postings</h3><div className="cr-jobs">{topPostings.map(postingCard)}</div>
    {morePostings.length > 0 && <details className="cr-more"><summary>Show {morePostings.length} more postings</summary><div className="cr-jobs">{morePostings.map(postingCard)}</div></details>}
    <p className="cr-method">{warnings.some(item => item.includes('Deterministic technical vocabulary')) ? 'Method: explicit technical vocabulary matches in original descriptions. Other skills may be missed.' : 'Method: structured analysis with posting-level evidence validation.'} Retrieved {market.retrieved_at ? new Date(market.retrieved_at).toLocaleString() : 'at an unavailable time'}.</p>
  </section>
}

function Gaps({ report, gaps, market }) {
  const profile = report.student_profile?.source_profile || report.student_profile || {}
  const groups = useMemo(() => {
    const list = [...(gaps.missing_skills || []), ...(gaps.partial_skills || [])]
    const rank = { high: 0, medium: 1, low: 2 }
    return list.sort((a, b) => (rank[a.priority] ?? 3) - (rank[b.priority] ?? 3) || (b.demand_frequency || 0) - (a.demand_frequency || 0))
      .reduce((out, item) => ((out[item.priority || 'other'] ||= []).push(item), out), {})
  }, [gaps.missing_skills, gaps.partial_skills])
  const missing = gaps.missing_skills || []
  const topGaps = [...missing].sort((a, b) => ({ high: 0, medium: 1, low: 2 }[a.priority] ?? 3) - ({ high: 0, medium: 1, low: 2 }[b.priority] ?? 3) || (b.demand_frequency || 0) - (a.demand_frequency || 0)).slice(0, 5)
  const recommendations = recommendationsFor(gaps, report.roadmap)
  const paragraph = assessmentText({ profile, gaps, role: report.target_role, sampleSize: market.sample_size, score: report.readiness_score })
  const conclusion = report.readiness_score == null
    ? 'Your next step is to strengthen evidence for the most relevant skills and review this assessment when a sufficient market sample is available.'
    : report.readiness_score >= 75
      ? 'Your resume shows strong technical coverage in this sample. Focus on the high-demand areas above and demonstrate them in practical work.'
      : 'Your resume has a useful foundation, with clear opportunities to build evidence in the high-demand areas above. Follow the roadmap in priority order.'
  const detailed = [...(gaps.matched_skills || []), ...(gaps.partial_skills || []), ...(gaps.missing_skills || [])]
  return <div className="cr-assessment">
    <section className="cr-assessment-head"><div><p className="cr-eyebrow">Career assessment · {report.target_role || 'Target role'}</p><h2>Skill Gaps</h2><p>Resume-based technical skill coverage. This score is not a placement probability.</p></div><ReadinessRing value={report.readiness_score} /></section>
    <section className="cr-assessment-section"><h3>Where you stand</h3><p>{paragraph}</p><div className="cr-counts"><span>{gaps.matched_skills?.length || 0} matched</span><span>{gaps.partial_skills?.length || 0} partial</span><span>{missing.length} not found in resume</span><span>{market.sample_size ?? 0} postings analyzed</span></div></section>
    <section className="cr-assessment-section"><h3>Your biggest skill gaps</h3>
      {topGaps.length ? <div className="cr-top-gaps">{topGaps.map((skill, index) => <div className="cr-top-gap" key={`${skill.market_skill}-${index}`}>
        <div className="cr-demand-label"><strong>{skill.market_skill}</strong><span>{demandLabel(skill, market.sample_size)}{skill.priority ? ` · ${skill.priority} priority` : ''}</span></div>
        <div className="cr-demand-track"><span style={{ width: `${Math.max(0, Math.min(100, (skill.demand_frequency || 0) * 100))}%` }} /></div>
        {skill.unmet_prerequisites?.length > 0 && <p>Start with {skill.unmet_prerequisites.join(', ')}.</p>}
      </div>)}</div> : <p>{market.sample_size ? 'No missing technical requirements were found in this report.' : 'There is not enough validated market evidence to identify skill gaps yet.'}</p>}
    </section>
    <section className="cr-assessment-section"><h3>What you should do next</h3>{recommendations.length ? <ol className="cr-next-steps">{recommendations.map((item, index) => <li key={index}>{item}</li>)}</ol> : <p>Review your matched skills and add project evidence to your resume where relevant.</p>}</section>
    <section className="cr-assessment-conclusion"><h3>Overall assessment</h3><p>{conclusion}</p>{report.readiness_score == null && <small>Score unavailable: at least ten valid analyzed postings and eligible technical demand are required. This report contains {market.sample_size ?? 0} analyzed postings.</small>}</section>
    <details className="cr-comparison"><summary>Detailed skill comparison and scoring</summary>
      <div className="cr-counts"><span>{gaps.matched_skills?.length || 0} matched</span><span>{gaps.partial_skills?.length || 0} partial</span><span>{missing.length} not found in resume</span></div>
      <GapList title="Matched skills" items={gaps.matched_skills} /><GapList title="Partial matches" items={gaps.partial_skills} /><GapList title="Not found in resume" items={missing} />
      {!detailed.length && <p>No validated technical market requirements are available for comparison.</p>}
      <p className="cr-scoring-note">{gaps.scoring_method || report.scoring_method || 'Readiness measures resume-based technical skill coverage against eligible job-market requirements.'}</p>
      <p>Demand is calculated from successfully analyzed postings in this report. A skill not found in the resume may still be known by the student.</p>
    </details>
  </div>
}

function WeeklyAssessment({ analysisId, weekNumber, modules = [], getAssessment, getAttempt, submitAssessment }) {
  const [opened, setOpened] = useState(false)
  const [assessment, setAssessment] = useState(null)
  const [answers, setAnswers] = useState({})
  const [result, setResult] = useState(null)
  const [loading, setLoading] = useState(false)
  const [busyMessage, setBusyMessage] = useState('')
  const [error, setError] = useState('')
  const questionCount = assessment?.questions?.length || 0
  const answeredCount = assessment?.questions?.filter(question => Number.isInteger(answers[question.id])).length || 0
  const allAnswered = questionCount > 0 && answeredCount === questionCount
  async function open() {
    setOpened(true)
    if (assessment) return
    setLoading(true)
    setBusyMessage('Loading assessment…')
    setError('')
    try { setAssessment(await getAssessment(analysisId, weekNumber)) }
    catch { setError('The assessment could not be loaded. Try again.') }
    finally { setLoading(false); setBusyMessage('') }
  }
  async function submit(event) {
    event.preventDefault()
    if (!allAnswered) {
      setError('Please choose one answer for every question before submitting.')
      return
    }
    setLoading(true)
    setBusyMessage('Submitting answers…')
    setError('')
    try {
      const saved = await submitAssessment(analysisId, weekNumber, { answers: assessment.questions.map(question => ({ question_id: question.id, selected_option: answers[question.id] })) })
      setResult(saved)
      setAssessment(current => ({ ...current, attempts: [saved, ...(current.attempts || [])] }))
    } catch (failure) { setError(failure?.message || 'Your answers could not be saved. Please try submitting again.') }
    finally { setLoading(false); setBusyMessage('') }
  }
  async function reviewAttempt(attemptId) {
    setLoading(true)
    setBusyMessage('Loading saved result…')
    setError('')
    try { setResult(await getAttempt(analysisId, weekNumber, attemptId)) }
    catch { setError('That saved assessment result could not be loaded.') }
    finally { setLoading(false); setBusyMessage('') }
  }
  return <section className="cr-week-assessment">
    <div className="cr-week-assessment-head"><div><h3>Weekly assessment</h3><p>{assessment?.attempts?.length || 0} previous attempt{assessment?.attempts?.length === 1 ? '' : 's'}</p></div>
      {!opened && <button type="button" disabled={!analysisId} onClick={open}>Start assessment</button>}
      {opened && !result && assessment && <button type="button" onClick={() => { setResult(null); setAnswers({}) }}>Retake</button>}
    </div>
    {assessment?.attempts?.length > 0 && <details className="cr-attempt-history"><summary>Previous assessment results ({assessment.attempts.length})</summary><ul>{assessment.attempts.map(attempt => <li key={attempt.attempt_number}>Attempt {attempt.attempt_number}: {attempt.score}/{attempt.total_questions} ({attempt.percentage}%) · {new Date(attempt.created_at).toLocaleDateString()} <button type="button" onClick={() => reviewAttempt(attempt.attempt_id)}>Review</button></li>)}</ul></details>}
    {loading && <p role="status">{busyMessage || 'Please wait…'}</p>}
    {error && <p role="alert">{error}</p>}
    {opened && assessment && !result && !loading && <form onSubmit={submit} className="cr-quiz">
      {assessment.questions.map((question, index) => <fieldset key={question.id}><legend>{index + 1}. {question.prompt}</legend><small>{question.difficulty}</small>
        {question.options.map((option, optionIndex) => <label key={optionIndex}><input type="radio" name={question.id} checked={answers[question.id] === optionIndex} onChange={() => setAnswers(current => ({ ...current, [question.id]: optionIndex }))} />{option}</label>)}
      </fieldset>)}
      {!allAnswered && <p className="cr-quiz-progress" role="status">Answered {answeredCount} of {questionCount}. Select one option for each question to submit.</p>}
      <button type="submit" disabled={loading || !allAnswered}>Submit answers</button>
    </form>}
    {result && <div className="cr-quiz-result"><h4>{result.score}/{result.total_questions} · {result.percentage}%</h4><p>{result.passed ? 'Recommended threshold met (70%).' : 'Review the topics below and try again when ready.'}</p>
      {result.topics_to_review?.length > 0 && <p><strong>Topics to revisit:</strong> {result.topics_to_review.join(', ')}</p>}
      {result.recommended_module_ids?.length > 0 && <p><strong>Recommended modules:</strong> {result.recommended_module_ids.map(id => <a key={id} href={`#${id}`}>{modules.find(module => module.id === id)?.title || id}</a>)}</p>}
      {result.answers.map((answer, index) => <article key={answer.question_id}><h5>{index + 1}. {answer.is_correct ? 'Correct' : 'Review'} · {answer.prompt}</h5><p>Your answer: {answer.options[answer.selected_option]}</p>{!answer.is_correct && <p>Correct answer: {answer.options[answer.correct_option]}</p>}<p>{answer.explanation}</p></article>)}
      <button type="button" onClick={() => { setResult(null); setAnswers({}) }}>Retake assessment</button>
    </div>}
  </section>
}

function Roadmap({ roadmap, plan, analysisId, progress = [], onSaveProgress, getAssessment, getAttempt, submitAssessment }) {
  const [saving, setSaving] = useState(false)
  const [saveError, setSaveError] = useState('')
  const weeks = roadmap.weeks || []
  const done = new Set(progress.filter(item => item.completed).map(item => item.task_key))
  const sections = [['objective', 'learning_objectives', 'Learning objectives'], ['exercise', 'practical_exercises', 'Practical exercises'], ['milestone', 'measurable_milestones', 'Milestones']]
  async function toggle(taskKey, completed) {
    if (saving) return
    const next = new Set(done)
    completed ? next.add(taskKey) : next.delete(taskKey)
    const taskStates = weeks.flatMap((week, weekIndex) => sections.flatMap(([kind, field]) => (week[field] || []).map((_, taskIndex) => {
      const key = `w${weekIndex + 1}:${kind}:${taskIndex + 1}`
      return { task_key: key, completed: next.has(key) }
    })))
    setSaving(true)
    setSaveError('')
    try {
      await onSaveProgress?.(analysisId, { roadmap_version: 'roadmap-v1', completed_tasks: taskStates })
    } catch {
      setSaveError('Learning progress could not be saved. Your previous saved progress is unchanged.')
    } finally { setSaving(false) }
  }
  async function togglePlan(taskKey, completed) {
    if (saving) return
    const next = new Set(done)
    completed ? next.add(taskKey) : next.delete(taskKey)
    const moduleId = taskKey.split(':')[0]
    const states = planTaskStates(plan, progress).map(item => item.task_key === taskKey ? { ...item, completed } : item)
    setSaving(true)
    setSaveError('')
    try {
      await onSaveProgress?.(analysisId, { plan_version: plan.plan_version, completed_tasks: states, last_accessed_module: moduleId })
    } catch { setSaveError('Learning progress could not be saved. Your previous saved progress is unchanged.') }
    finally { setSaving(false) }
  }
  if (plan?.weeks?.length) return <section className="cr-section cr-learning-plan" id="roadmap"><header><h2>Personalized learning roadmap</h2><p>Built from your saved Mentor roadmap. Learning completion is self-reported and separate from career readiness.</p></header>
    {plan.weeks.map(week => {
      const weekKey = `w${week.week_number}:week`
      const required = week.modules.flatMap(module => [`${module.id}:exercise`, ...module.concepts.map(concept => `${module.id}:concept:${concept.id}`)])
      const weekPercent = required.length ? Math.round(required.filter(key => done.has(key)).length / required.length * 100) : 0
      return <article className="cr-learning-week" key={week.week_number}>
        <header><div><p className="cr-eyebrow">Week {week.week_number}</p><h3>{week.objective}</h3></div><span>{done.has(weekKey) ? 'Completed' : `${weekPercent}% complete`}</span></header>
        <div className="cr-week-progress"><span style={{ width: `${done.has(weekKey) ? 100 : weekPercent}%` }} /></div>
        <div className="cr-learning-modules">{week.modules.map(module => {
          const moduleKey = `${module.id}:module`
          const exerciseKey = `${module.id}:exercise`
          return <article className="cr-learning-module" id={module.id} key={module.id}>
            <header><div><p className="cr-eyebrow">{module.estimated_hours == null ? 'Study time not estimated' : `${module.estimated_hours} hours · within weekly plan`}</p><h4>{module.title}</h4><p>{module.objective}</p></div><span>{done.has(moduleKey) ? 'Module complete' : 'In progress'}</span></header>
            <h5>Concepts</h5>
            <ul>{module.concepts.map(concept => { const key = `${module.id}:concept:${concept.id}`; return <li key={key}><label><input type="checkbox" checked={done.has(key)} disabled={!analysisId || !onSaveProgress || saving} onChange={event => togglePlan(key, event.target.checked)} /><span><strong>{concept.title}</strong><small>{concept.guidance}</small></span></label></li> })}</ul>
            <div className="cr-learning-resources"><h5>Learning resource</h5>{module.resources.map(resource => <a key={resource.url} href={resource.url} target="_blank" rel="noopener noreferrer">{resource.label}</a>)}</div>
            <label className="cr-exercise-check"><input type="checkbox" checked={done.has(exerciseKey)} disabled={!analysisId || !onSaveProgress || saving} onChange={event => togglePlan(exerciseKey, event.target.checked)} /><span><strong>Practical exercise</strong><small>{module.practical_exercise}</small></span></label>
            <button type="button" className="cr-module-access" disabled={!analysisId || !onSaveProgress} onClick={() => onSaveProgress(analysisId, { plan_version: plan.plan_version, completed_tasks: planTaskStates(plan, progress), last_accessed_module: module.id })}>Continue this module</button>
          </article>
        })}</div>
        <WeeklyAssessment analysisId={analysisId} weekNumber={week.week_number} modules={week.modules} getAssessment={getAssessment} getAttempt={getAttempt} submitAssessment={submitAssessment} />
      </article>
    })}
  </section>
  return <section className="cr-section" id="roadmap"><h2>Learning roadmap</h2>
    <p>Weekly study budget: {roadmap.available_hours_per_week == null ? 'Not specified' : `${roadmap.available_hours_per_week} hours`}</p>
    {analysisId && <p>{done.size} learning tasks completed</p>}
    {saveError && <p role="alert">{saveError}</p>}
    {weeks.length ? <ol className="cr-weeks">{weeks.map((week, index) => <li key={week.week_number ?? index}><details open={index === 0}>
      <summary><span className="cr-week-number">Week {week.week_number ?? index + 1}</span><strong>{week.skills_to_learn?.join(', ') || week.learning_objectives?.[0] || 'Learning and practice'}</strong><span>{roadmap.available_hours_per_week == null ? 'Not specified' : `${week.estimated_hours ?? roadmap.available_hours_per_week} hours`}</span></summary>
      <List title="Skills" items={week.skills_to_learn} />
      {sections.map(([kind, field, label]) => week[field]?.length > 0 && <div className="cr-task-group" key={field}><h3>{label}</h3>{week[field].map((task, taskIndex) => { const key = `w${index + 1}:${kind}:${taskIndex + 1}`; return <label className="cr-task" key={key}><input type="checkbox" checked={done.has(key)} disabled={!analysisId || !onSaveProgress || saving} onChange={event => toggle(key, event.target.checked)} /><span>{task}</span></label> })}</div>)}
    </details></li>)}</ol> : <p>No roadmap weeks were returned.</p>}
  </section>
}

function planTaskStates(plan, progress) {
  const completed = new Set(progress.filter(item => item.completed).map(item => item.task_key))
  const keys = []
  for (const week of plan.weeks || []) {
    keys.push(`w${week.week_number}:week`)
    for (const module of week.modules || []) {
      keys.push(`${module.id}:module`, `${module.id}:exercise`)
      for (const concept of module.concepts || []) keys.push(`${module.id}:concept:${concept.id}`)
    }
  }
  return keys.map(task_key => ({ task_key, completed: completed.has(task_key) }))
}

export default function CareerResults({ base, result, onClear, section = 'results', onSaveProgress, onSaveLearningProgress, getWeeklyAssessment, getAssessmentAttempt, submitWeeklyAssessment }) {
  const navigate = useNavigate()
  const [title, description] = meta[section] || meta.results
  if (!result?.report) return <div className="cr-empty"><h1>{title}</h1><p>No analysis is available in this session yet.</p><Link to={base + '/resume'}>Analyze a resume</Link></div>
  const report = result.report
  const market = report.market_research || {}
  const gaps = report.gap_report || {}
  const roadmap = report.roadmap || {}
  const profile = report.student_profile?.source_profile || report.student_profile || {}
  const synthetic = result.execution_mode === 'synthetic_demo' || result.data_mode === 'synthetic'
  const warnings = [...new Set([...(report.warnings || []), ...(market.warnings || []), ...(gaps.warnings || []), ...(roadmap.warnings || [])])]
  const all = section === 'results'
  return <article className="cr-page"><header className="ds-page-head"><h1>{title}</h1><p>{description}</p></header>
    {synthetic && <aside className="cr-synthetic"><strong>Synthetic demonstration</strong><p>Fictional candidate and postings. This report does not assess your account or resume.</p></aside>}
    <nav className="cr-actions" aria-label="Report navigation"><Link to={base + '/resume'}>Resume analysis</Link>
      {Object.entries(meta).map(([key, value]) => key !== section && <Link key={key} to={base + '/' + key}>{value[0]}</Link>)}
      <button type="button" onClick={() => { onClear(); navigate(base + '/resume') }}>Start a new analysis</button>
    </nav>
    {all && <Summary report={report} market={market} gaps={gaps} result={result} />}
    {all && <Profile profile={profile} />}
    {(all || section === 'market-insights') && <Market market={market} synthetic={synthetic} warnings={warnings} />}
    {(all || section === 'skill-gaps') && <Gaps report={report} gaps={gaps} market={market} />}
    {(all || section === 'learning-roadmap') && <Roadmap roadmap={roadmap} plan={result.learning_plan} analysisId={result.analysis_id} progress={result.learning_progress || []} onSaveProgress={onSaveLearningProgress} getAssessment={getWeeklyAssessment} getAttempt={getAssessmentAttempt} submitAssessment={submitWeeklyAssessment} />}
    {(warnings.length > 0 || report.readiness_score == null) && <section className="cr-about"><h2><CircleHelp size={17} /> About this analysis</h2>
      {synthetic && <p className="cr-critical">This is a fictional sample and does not assess your resume.</p>}
      {report.readiness_score == null && <p className="cr-critical">A readiness score is unavailable. It requires at least ten valid analyzed postings and eligible technical skills.</p>}
      {warnings.some(item => /incomplete|excluded.*posting/i.test(item)) && <p>Some job postings could not be validated, so they were excluded from the results.</p>}
      <details className="cr-warnings"><summary>Technical details</summary><List title="Analysis notes" items={warnings} /></details>
    </section>}
  </article>
}
