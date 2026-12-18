import { Link, useNavigate } from 'react-router-dom'
import { useEffect, useMemo, useState } from 'react'
import { ChartColumn, CircleHelp, ExternalLink, Route, Sparkles, Target } from 'lucide-react'
import './career-results.css'

const meta = {
  results: ['Your career review', 'A clear view of your experience, role requirements, and next steps.'],
  'market-insights': ['Market Insights', 'What employers asked for in the postings reviewed for your target role.'],
  'skill-gaps': ['Skill Gaps', 'Where your resume already shows evidence and what you could build next.'],
  'learning-roadmap': ['Learning Roadmap', 'A step-by-step plan based on your current priorities.'],
}

function friendlyRoadmapText(value) {
  const text = String(value || '').trim()
  return text
    .replace(/^Practical mini-project:\s*/i, 'Try this: ')
    .replace(/^Project milestone:\s*/i, 'Project task: ')
    .replace(/^Capstone project \(Part 1\):\s*/i, 'Capstone task: ')
    .replace(/^Milestone:\s*/i, '')
    .replace(/^Use this week's objective to identify the task, information it uses, and expected result:\s*/i, 'Start by naming the task, what information you need, and what a useful result should look like: ')
    .replace(/^Work through the Mentor exercise in order, identifying its preparation, main action, and output:\s*/i, 'Follow this exercise one step at a time, then check the result: ')
    .replace(/^Compare a representative result with the week's stated milestone:\s*/i, 'Compare your result with this week’s goal: ')
    .replace(/^Repeat the process on a small role-relevant example and explain the input, action, and result for:\s*/i, 'Try this on another role-related example and explain what the result tells you: ')
    .replace(/^Reinforce (.+) through applied (.+) practice\.$/i, 'Build confidence with $1 by using it in a $2 task.')
    .replace(/^Mini-project:\s*combine (.+) with prior matched skills in a small (.+) task\.$/i, 'Use $1 with a skill you already know to complete a small $2 example.')
    .replace(/^Complete a documented (.+) mini-project with reproducible output\.$/i, 'Finish the $1 example, check the result, and write a short note about your steps.')
    .replace(/^Complete and self-review one reproducible (.+) exercise with clear README notes\.$/i, 'Finish the $1 exercise, check its result, and write a short note about what you learned.')
    .replace(/^Milestone:\s*produce a working (.+) script or artifact with at least 3 verified test cases\.$/i, 'Complete the $1 exercise, check its output against the task, and explain what you found.')
    .replace(/^Build foundational (.+) proficiency required before dependent (.+) topics\.$/i, 'Before you move on to $2, start with the basics of $1.')
    .replace(/^Bridge from (.+) to (.+) for (.+) workflows\.$/i, 'Build from your experience with $1 toward using $2 in $3 tasks.')
    .replace(/^Learn core (.+) concepts and apply them to (.+) tasks\.$/i, 'Learn the key ideas in $1, then use them in a $2 task.')
}

function moduleObjective(value) {
  const text = String(value || '').trim()
  return text
    .replace(/^Build on the resume-listed (.+?) experience with role-specific practice\./i, 'You listed $1 on your resume. Build on that experience with practice for your target role.')
    .replace(/\s*Address prerequisites first:\s*[^.]*\.?/i, '')
}

function prerequisiteNote(value) {
  const match = String(value || '').match(/Address prerequisites first:\s*([^.]*)/i)
  return match?.[1]?.trim() || ''
}

function List({ title, items, render = item => item }) {
  if (!items?.length) return null
  return <div className="cr-list"><h3>{title}</h3><ul>{items.map((item, index) => <li key={index}>{render(item)}</li>)}</ul></div>
}

export function ReadinessRing({ value, label = 'Resume skill coverage' }) {
  const valid = typeof value === 'number' && Number.isFinite(value) && value >= 0 && value <= 100
  const progress = valid ? value : 0
  return <div className="cr-ring-wrap"><div className="cr-ring" role="img" aria-label={valid ? `${label}: ${value}%` : `${label}: not available`} style={{ '--ring-progress': `${progress * 3.6}deg` }}><div><strong>{valid ? `${value}%` : '—'}</strong><small>{valid ? label : 'Not available'}</small></div></div></div>
}

function GapList({ title, items }) {
  return <List title={title} items={items} render={skill => <>
    <strong>{skill.market_skill}</strong> <span>· {skill.priority} priority</span>
    {skill.status === 'matched' && <span> · Found in your resume</span>}
    {skill.status === 'partial' && <span> · Some related experience found</span>}
    {skill.posting_count > 0 && <span> · {skill.posting_count}{Number.isInteger(skill.sample_size) ? ` of ${skill.sample_size}` : ''} jobs · {Math.round((skill.demand_frequency || 0) * 100)}%</span>}
    {skill.unmet_prerequisites?.length > 0 && <p>Before this, review {skill.unmet_prerequisites.join(', ')}.</p>}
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
  const alignment = sampleSize >= 10 ? `We compared your resume with ${sampleSize} analyzed postings for this role. This sample is a useful snapshot, not a picture of every employer.` : `We compared your resume with ${sampleSize ?? 0} analyzed postings. This small sample offers an early guide, not a full view of the market.`
  const strengthSentence = strengths.length
    ? `Your resume shows evidence of ${strengths.join(', ')}, giving you a starting point for ${role || 'your target role'}.`
    : `Your resume provides a starting profile for ${role || 'your target role'}, although no matched technical strengths are available in this report.`
  const coverageSentence = score == null
    ? 'A technical coverage score is not available for this sample. That does not mean you are unqualified.'
    : `Your technical coverage score is ${score}%. It reflects skills shown in your resume against this sample; it does not measure your full ability or predict hiring.`
  const gapSentence = missing.length || partial.length
    ? `${missing.length} skills were not listed in your resume, and ${partial.length} have related evidence. These are good areas to review, not proof that you do not know them.`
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
    if (prereqs.length) items.push(`Before you focus on ${skill.market_skill}, review ${prereqs.join(' and ')}.`)
    else if (week?.practical_exercises?.[0]) items.push(friendlyRoadmapText(week.practical_exercises[0]))
    else items.push(`Try a small ${skill.market_skill} exercise, then compare your result with the job-posting examples.`)
    if (items.length === 3) break
  }
  for (const week of roadmap?.weeks || []) {
    if (items.length >= 3) break
    const task = week.practical_exercises?.[0] || week.learning_objectives?.[0]
    if (task && !items.includes(friendlyRoadmapText(task))) items.push(friendlyRoadmapText(task))
  }
  return items.slice(0, 3)
}

export function Summary({ report, market, gaps, result }) {
  const priorities = [...(gaps.missing_skills || []), ...(gaps.partial_skills || [])]
    .sort((a, b) => (b.priority_score || 0) - (a.priority_score || 0)).slice(0, 5)
  const observedSkills = (market.skills || []).slice().sort((a, b) => b.posting_count - a.posting_count).slice(0, 3).map(item => item.name)
  const finding = market.sample_size
    ? observedSkills.length
      ? `In the ${market.sample_size} postings reviewed for ${report.target_role || 'your target role'}, ${observedSkills.join(', ')} came up most often. This is a snapshot of this sample, not the whole job market.`
      : `We reviewed ${market.sample_size} postings for ${report.target_role || 'your target role'}, but could not confirm skill patterns in this sample.`
    : `We could not confirm job-market patterns for ${report.target_role || 'your target role'} in this report. Your resume findings are still available below.`
  return <section className="cr-section"><h2>Your career snapshot</h2><p>{finding}</p><dl className="cr-facts">
    <div><dt>Target role</dt><dd>{report.target_role}</dd></div>
    <div><dt>Location searched</dt><dd>{report.target_location || 'Not specified'}</dd></div>
    <div><dt>Resume evidence coverage</dt><dd>{report.readiness_score == null ? 'Not available for this sample' : `${report.readiness_score}%`}</dd></div>
    <div><dt>Analyzed postings</dt><dd>{market.sample_size ?? 'Unavailable'}</dd></div>
    <div><dt>Matched skills</dt><dd>{gaps.matched_skills?.length ?? 0}</dd></div>
    <div><dt>Missing skills</dt><dd>{gaps.missing_skills?.length ?? 0}</dd></div>
    <div><dt>Postings retrieved</dt><dd>{market.retrieved_at ? new Date(market.retrieved_at).toLocaleString() : 'Date unavailable'}</dd></div>
    <div><dt>Report type</dt><dd>{result.execution_mode === 'synthetic_demo' || market.data_mode === 'synthetic' ? 'Fictional demonstration' : market.data_mode === 'cached' ? 'Saved market snapshot' : market.data_mode === 'live' ? 'Live postings' : 'Unavailable'}</dd></div>
  </dl><List title="Top learning priorities" items={priorities} render={item => `${item.market_skill} · ${item.priority} priority · ${Math.round((item.demand_frequency || 0) * 100)}% observed demand`} /></section>
}

export function Profile({ profile }) {
  return <section className="cr-section"><h2>What we found in your resume</h2><p>These are the skills and experience we could identify in the document you shared.</p>
    <TagList title="Technical skills" items={profile.technical_skills} />
    <TagList title="Soft skills" items={profile.soft_skills} />
    <List title="Education" items={profile.education} render={item => [item.degree, item.institution, item.graduation_year, item.cgpa == null ? null : `Grade average (CGPA): ${item.cgpa}${item.cgpa_scale ? `/${item.cgpa_scale}` : ''}`].filter(Boolean).join(' · ')} />
    <List title="Projects" items={profile.projects} /><List title="Certifications" items={profile.certifications} />
    <List title="Internships" items={profile.internships} /><List title="Work experience" items={profile.work_experience} />
    {!profile.technical_skills?.length && <p>We couldn’t confirm technical skills from this resume. This does not mean you do not have them; you may want to make your tools and projects clearer.</p>}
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
  const leadingSkills = skills.slice(0, 3).map(skill => skill.name)
  const finding = market.sample_size
    ? leadingSkills.length
      ? `Across the ${market.sample_size} postings reviewed, ${leadingSkills.join(', ')} appeared most often. Use these findings as a guide for this sample; they may not reflect every employer.`
      : `We reviewed ${market.sample_size} postings, but no skill requirements passed validation. There is not enough evidence to summarize demand.`
    : 'No usable postings were available, so this report cannot summarize demand for the role.'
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
  return <section className="cr-section"><h2 className="cr-title-icon"><ChartColumn size={20} aria-hidden="true" /> Market Insights</h2><p>{finding}</p>
    <div className="cr-market-meta"><span><strong>{market.sample_size ?? 0}</strong> job postings reviewed</span><span>{market.data_mode === 'synthetic' ? 'Fictional demonstration' : market.data_mode === 'cached' ? 'Saved market snapshot' : market.data_mode === 'live' ? 'Live postings' : 'Market data'}{market.retrieved_at ? ` · Retrieved ${new Date(market.retrieved_at).toLocaleDateString()}` : ''}</span></div>
    <p>{synthetic ? 'These postings are fictional and are shown for demonstration only.' : 'Demand reflects only the postings reviewed here, not the entire job market.'}</p>
    <h3 className="cr-subhead">Skills mentioned most often in this sample</h3><div className="cr-demand" aria-label="Ranked skill demand">{topSkills.map(skillRow)}</div>
    {additionalSkills.length > 0 && <details className="cr-more"><summary>Show {additionalSkills.length} more skills</summary><div className="cr-demand">{additionalSkills.map(skillRow)}</div></details>}
    {!skills.length && <p>No validated skill requirements were extracted from this sample.</p>}
    <h3 className="cr-subhead">Relevant job postings</h3><div className="cr-jobs">{topPostings.map(postingCard)}</div>
    {morePostings.length > 0 && <details className="cr-more"><summary>Show {morePostings.length} more postings</summary><div className="cr-jobs">{morePostings.map(postingCard)}</div></details>}
    <details className="cr-method"><summary>How we reviewed these postings</summary><p>{warnings.some(item => item.includes('Deterministic technical vocabulary')) ? 'We looked for specific technical terms in the original descriptions. This method can miss skills written in other ways.' : 'We checked each listed skill against its job-posting evidence before including it.'} Retrieved {market.retrieved_at ? new Date(market.retrieved_at).toLocaleString() : 'at an unavailable time'}.</p></details>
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
    ? 'Your resume gives you a starting point. Add clear examples of relevant technical work, and revisit the comparison when more validated job evidence is available.'
    : report.readiness_score >= 75
      ? 'Your resume shows strong technical coverage in this sample. Focus on the high-demand areas above and demonstrate them in practical work.'
    : 'You have a useful foundation, and the skills above point to practical areas for growth. Work through your roadmap in order and add project examples as you go.'
  const detailed = [...(gaps.matched_skills || []), ...(gaps.partial_skills || []), ...(gaps.missing_skills || [])]
  return <div className="cr-assessment">
    <section className="cr-assessment-head"><div><p className="cr-eyebrow">Career assessment · {report.target_role || 'Target role'}</p><h2 className="cr-title-icon"><Target size={20} aria-hidden="true" /> Skill Gaps</h2><p>Resume-based technical skill coverage. This score is not a placement probability.</p></div><ReadinessRing value={report.readiness_score} /></section>
    <section className="cr-assessment-section"><h3>Where you stand</h3><p>{paragraph}</p><div className="cr-counts"><span>{gaps.matched_skills?.length || 0} strengths with resume evidence</span><span>{gaps.partial_skills?.length || 0} related matches</span><span>{missing.length} skills not found in the resume</span><span>{market.sample_size ?? 0} postings reviewed</span></div></section>
    <section className="cr-assessment-section"><h3>Your biggest skill gaps</h3>
      {missing.length > 0 && <p>These skills were not mentioned in your resume. That does not tell us whether you know them. The bars show how often each appeared in this analyzed sample.</p>}
      {topGaps.length ? <div className="cr-top-gaps">{topGaps.map((skill, index) => <div className="cr-top-gap" key={`${skill.market_skill}-${index}`}>
        <div className="cr-demand-label"><strong>{skill.market_skill}</strong><span>{demandLabel(skill, market.sample_size)}{skill.priority ? ` · ${skill.priority} priority` : ''}</span></div>
        <div className="cr-demand-track"><span style={{ width: `${Math.max(0, Math.min(100, (skill.demand_frequency || 0) * 100))}%` }} /></div>
        <p>{skill.rationale || (Number.isInteger(skill.posting_count) ? `This skill appeared in ${skill.posting_count} of the analyzed postings, so it may be useful to review for this role.` : 'This skill was identified as a priority in your report.')}</p>
        {skill.unmet_prerequisites?.length > 0 && <p>Before this, review {skill.unmet_prerequisites.join(', ')}.</p>}
      </div>)}</div> : <p>{market.sample_size ? 'No missing technical requirements were found in this report.' : 'There is not enough validated market evidence to identify skill gaps yet.'}</p>}
    </section>
    <section className="cr-assessment-section"><h3>What you should do next</h3>{recommendations.length ? <ol className="cr-next-steps">{recommendations.map((item, index) => <li key={index}>{item}</li>)}</ol> : <p>Review your matched skills and add project evidence to your resume where relevant.</p>}</section>
    <section className="cr-assessment-conclusion"><h3>Overall assessment</h3><p>{conclusion}</p>{report.readiness_score == null && <small>A coverage score needs at least ten analyzed postings and eligible technical skills. This report includes {market.sample_size ?? 0} postings.</small>}</section>
    <details className="cr-comparison"><summary>Detailed skill comparison and scoring</summary>
      <div className="cr-counts"><span>{gaps.matched_skills?.length || 0} matched</span><span>{gaps.partial_skills?.length || 0} partial</span><span>{missing.length} not found in resume</span></div>
      <GapList title="Matched skills" items={gaps.matched_skills} /><GapList title="Partial matches" items={gaps.partial_skills} /><GapList title="Not found in resume" items={missing} />
      {!detailed.length && <p>No technical skill requirements passed validation in this sample.</p>}
      <p className="cr-scoring-note">{gaps.scoring_method || report.scoring_method || 'This score compares technical skills shown in your resume with eligible requirements in the analyzed job postings.'}</p>
      <p>Demand comes from the postings reviewed for this report. If a skill is not listed in your resume, that does not tell us whether you know it.</p>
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
    <div className="cr-week-assessment-head"><div><h3>Test your understanding</h3><p>{assessment?.attempts?.length || 0} previous attempt{assessment?.attempts?.length === 1 ? '' : 's'}</p></div>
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
      {result.answers.map((answer, index) => <article key={answer.question_id}><h5>{index + 1}. {answer.is_correct ? 'You got this right' : 'A point to review'} · {answer.prompt}</h5><p>Your answer: {answer.options[answer.selected_option]}</p>{!answer.is_correct && <p>Best answer: {answer.options[answer.correct_option]}</p>}<p><strong>Why:</strong> {answer.explanation}</p></article>)}
      <button type="button" onClick={() => { setResult(null); setAnswers({}) }}>Retake assessment</button>
    </div>}
  </section>
}

function Roadmap({ roadmap, plan, analysisId, progress = [], onSaveProgress, getAssessment, getAttempt, submitAssessment }) {
  const [saving, setSaving] = useState(false)
  const [saveError, setSaveError] = useState('')
  const [optimisticDone, setOptimisticDone] = useState(() => new Set(progress.filter(item => item.completed).map(item => item.task_key)))
  const [selectedWeek, setSelectedWeek] = useState(() => plan?.weeks?.[0]?.week_number || 1)
  const [showAllWeeks, setShowAllWeeks] = useState(false)

  useEffect(() => {
    setOptimisticDone(new Set(progress.filter(item => item.completed).map(item => item.task_key)))
  }, [progress])

  const weeks = roadmap.weeks || []
  const done = optimisticDone
  const sections = [['objective', 'learning_objectives', 'Learning objectives'], ['exercise', 'practical_exercises', 'Practical exercises'], ['milestone', 'measurable_milestones', 'Milestones']]

  async function toggle(taskKey, completed) {
    if (saving) return
    const previous = new Set(done)
    const next = new Set(done)
    completed ? next.add(taskKey) : next.delete(taskKey)
    setOptimisticDone(next)
    const taskStates = weeks.flatMap((week, weekIndex) => sections.flatMap(([kind, field]) => (week[field] || []).map((_, taskIndex) => {
      const key = `w${weekIndex + 1}:${kind}:${taskIndex + 1}`
      return { task_key: key, completed: next.has(key) }
    })))
    setSaving(true)
    setSaveError('')
    try {
      await onSaveProgress?.(analysisId, { roadmap_version: 'roadmap-v1', completed_tasks: taskStates })
    } catch {
      setOptimisticDone(previous)
      setSaveError('Learning progress could not be saved. Your previous saved progress is unchanged.')
    } finally { setSaving(false) }
  }

  async function togglePlan(taskKey, completed) {
    if (saving) return
    const previous = new Set(done)
    const next = new Set(done)
    completed ? next.add(taskKey) : next.delete(taskKey)

    for (const week of plan?.weeks || []) {
      for (const module of week.modules || []) {
        const modReq = [`${module.id}:exercise`, ...(module.concepts || []).map(c => `${module.id}:concept:${c.id}`)]
        if (modReq.length && modReq.every(k => next.has(k))) next.add(`${module.id}:module`)
        else next.delete(`${module.id}:module`)
      }
      const weekMods = (week.modules || []).map(m => `${m.id}:module`)
      if (weekMods.length && weekMods.every(k => next.has(k))) next.add(`w${week.week_number}:week`)
      else next.delete(`w${week.week_number}:week`)
    }

    setOptimisticDone(next)
    const moduleId = taskKey.split(':')[0]
    const states = planTaskStates(plan, [...next].map(task_key => ({ task_key, completed: true })))
    setSaving(true)
    setSaveError('')
    try {
      await onSaveProgress?.(analysisId, { plan_version: plan.plan_version, completed_tasks: states, last_accessed_module: moduleId })
    } catch {
      setOptimisticDone(previous)
      setSaveError('Learning progress could not be saved. Your previous saved progress is unchanged.')
    } finally { setSaving(false) }
  }

  if (plan?.weeks?.length) {
    const allRequired = plan.weeks.flatMap(week => week.modules.flatMap(module => [`${module.id}:exercise`, ...module.concepts.map(concept => `${module.id}:concept:${concept.id}`)]))
    const overallDone = allRequired.filter(key => done.has(key)).length
    const overallPercent = allRequired.length ? Math.round(overallDone / allRequired.length * 100) : 0
    const visibleWeeks = showAllWeeks ? plan.weeks : plan.weeks.filter(w => w.week_number === selectedWeek)

    return <section className="cr-section cr-learning-plan" id="roadmap">
      <header className="cr-learning-hero px-grid">
        <div>
          <p className="cr-eyebrow">
            <svg className="cr-px-accent" viewBox="0 0 36 12" aria-hidden="true" shapeRendering="crispEdges">
              <rect x="0" y="0" width="12" height="12" fill="#0101FF" />
              <rect x="12" y="6" width="6" height="6" fill="#E7EB1B" />
              <rect x="24" y="0" width="12" height="12" fill="#E7EB1B" />
            </svg>
            8-Week Structured Plan · {roadmap.available_hours_per_week == null ? 'Self-paced' : `${roadmap.available_hours_per_week} hrs / week`}
          </p>
          <h2 className="cr-title-icon"><Route size={20} aria-hidden="true" /> Your learning roadmap</h2>
          <p>This plan follows the priorities in your report. Mark each activity when you finish it; your learning progress is separate from your resume skill coverage.</p>
        </div>
        <div className="cr-learning-overall">
          <strong>{overallPercent}%</strong>
          <span>{overallDone} / {allRequired.length} tasks done</span>
          <div className="cr-week-progress" aria-hidden="true"><span style={{ width: `${overallPercent}%` }} /></div>
        </div>
      </header>

      <nav className="cr-week-tabs" aria-label="Select roadmap week">
        {plan.weeks.map(week => {
          const req = week.modules.flatMap(m => [`${m.id}:exercise`, ...m.concepts.map(c => `${m.id}:concept:${c.id}`)])
          const pct = req.length ? Math.round(req.filter(k => done.has(k)).length / req.length * 100) : 0
          const active = !showAllWeeks && selectedWeek === week.week_number
          return <button key={week.week_number} type="button" className={active ? 'cr-week-tab cr-week-tab--active' : 'cr-week-tab'} onClick={() => { setShowAllWeeks(false); setSelectedWeek(week.week_number) }}>
            <span>W{week.week_number}</span>
            <small>{pct === 100 ? 'Done' : `${pct}%`}</small>
          </button>
        })}
        <button type="button" className={showAllWeeks ? 'cr-week-tab cr-week-tab--active' : 'cr-week-tab'} onClick={() => setShowAllWeeks(v => !v)}>
          <span>All</span>
          <small>{plan.weeks.length} wks</small>
        </button>
      </nav>

      {saveError && <p role="alert" className="cr-save-error">{saveError}</p>}

      {visibleWeeks.map(week => {
        const weekKey = `w${week.week_number}:week`
        const required = week.modules.flatMap(module => [`${module.id}:exercise`, ...module.concepts.map(concept => `${module.id}:concept:${concept.id}`)])
        const weekPercent = required.length ? Math.round(required.filter(key => done.has(key)).length / required.length * 100) : 0
        return <article className="cr-learning-week" key={week.week_number}>
          <header>
            <div><p className="cr-eyebrow">Week {week.week_number}</p><h3>Your goal this week</h3><p>{friendlyRoadmapText(week.objective)}</p></div>
            <span className={done.has(weekKey) || weekPercent === 100 ? 'cr-status-pill cr-status-pill--done' : 'cr-status-pill'}>{done.has(weekKey) || weekPercent === 100 ? 'Completed' : `${weekPercent}% complete`}</span>
          </header>
          <div className="cr-week-progress"><span style={{ width: `${done.has(weekKey) ? 100 : weekPercent}%` }} /></div>
          <div className="cr-learning-modules">{week.modules.map(module => {
            const moduleKey = `${module.id}:module`
            const exerciseKey = `${module.id}:exercise`
            const prerequisite = prerequisiteNote(module.objective)
            const isComplete = done.has(moduleKey)
            return <article className="cr-learning-module" id={module.id} key={module.id}>
              <header>
                <div><p className="cr-eyebrow">{module.estimated_hours == null ? 'Hours not set' : `${module.estimated_hours} hours in your weekly plan`}</p><h4>{module.title}</h4><h5>What you’ll learn</h5><p>{moduleObjective(module.objective)}</p></div>
                <span className={isComplete ? 'cr-status-pill cr-status-pill--done' : 'cr-status-pill'}>{isComplete ? 'Complete' : 'In progress'}</span>
              </header>
              {prerequisite && <aside className="cr-prerequisite"><strong>Before you get started</strong><p>Review {prerequisite} first. This will make the next topic easier to follow.</p></aside>}
              <h5>Concepts to explore</h5>
              <ul>{module.concepts.map(concept => { const key = `${module.id}:concept:${concept.id}`; const checked = done.has(key); return <li key={key} className={checked ? 'cr-task-done' : ''}><label><input type="checkbox" checked={checked} disabled={!analysisId || !onSaveProgress} onChange={event => togglePlan(key, event.target.checked)} /><span><strong>{concept.title}</strong><small>{friendlyRoadmapText(concept.guidance)}</small></span></label></li> })}</ul>
              <div className="cr-learning-resources"><h5>Recommended tutorials</h5>{module.resources.map(resource => <a key={resource.url} href={resource.url} target="_blank" rel="noopener noreferrer">{resource.kind === 'youtube_search' ? `Find ${module.title} tutorials on YouTube · look for official or educational channels` : resource.label}</a>)}</div>
              <label className={`cr-exercise-check${done.has(exerciseKey) ? ' cr-task-done' : ''}`}><input type="checkbox" checked={done.has(exerciseKey)} disabled={!analysisId || !onSaveProgress} onChange={event => togglePlan(exerciseKey, event.target.checked)} /><span><strong>Try it yourself</strong><small>{friendlyRoadmapText(module.practical_exercise)}</small></span></label>
              <button type="button" className="cr-module-access" disabled={!analysisId || !onSaveProgress} onClick={() => onSaveProgress(analysisId, { plan_version: plan.plan_version, completed_tasks: planTaskStates(plan, [...done].map(task_key => ({ task_key, completed: true }))), last_accessed_module: module.id })}>Continue this module</button>
            </article>
          })}</div>
          {(roadmap.weeks?.find(item => item.week_number === week.week_number)?.measurable_milestones || []).length > 0 && <div className="cr-learning-goal"><h4 className="cr-title-icon"><Sparkles size={16} aria-hidden="true" /> Your learning goal</h4><ul>{roadmap.weeks.find(item => item.week_number === week.week_number).measurable_milestones.map((item, index) => <li key={`${week.week_number}-goal-${index}`}>{friendlyRoadmapText(item)}</li>)}</ul></div>}
          <WeeklyAssessment analysisId={analysisId} weekNumber={week.week_number} modules={week.modules} getAssessment={getAssessment} getAttempt={getAttempt} submitAssessment={submitAssessment} />
        </article>
      })}
    </section>
  }
  return <section className="cr-section" id="roadmap"><h2>Learning roadmap</h2>
    <p>Your study time: {roadmap.available_hours_per_week == null ? 'You have not set a weekly study budget.' : `${roadmap.available_hours_per_week} hours per week`}</p>
    {analysisId && <p>{done.size} learning tasks completed</p>}
    {saveError && <p role="alert" className="cr-save-error">{saveError}</p>}
    {weeks.length ? <ol className="cr-weeks">{weeks.map((week, index) => <li key={week.week_number ?? index}><details open={index === 0}>
      <summary><span className="cr-week-number">Week {week.week_number ?? index + 1}</span><strong>{week.skills_to_learn?.join(', ') || week.learning_objectives?.[0] || 'Learning and practice'}</strong><span>{roadmap.available_hours_per_week == null ? 'Not specified' : `${week.estimated_hours ?? roadmap.available_hours_per_week} hours`}</span></summary>
      <List title="What you’ll learn" items={week.skills_to_learn} render={friendlyRoadmapText} />
      {sections.map(([kind, field, label]) => week[field]?.length > 0 && <div className="cr-task-group" key={field}><h3>{{ objective: 'What you’ll learn', exercise: 'Try it yourself', milestone: 'Your learning goal' }[kind] || label}</h3>{week[field].map((task, taskIndex) => { const key = `w${index + 1}:${kind}:${taskIndex + 1}`; return <label className="cr-task" key={key}><input type="checkbox" checked={done.has(key)} disabled={!analysisId || !onSaveProgress} onChange={event => toggle(key, event.target.checked)} /><span>{friendlyRoadmapText(task)}</span></label> })}</div>)}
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
      {report.readiness_score == null && <p className="cr-critical">A technical coverage score is unavailable. It needs at least ten analyzed postings and eligible technical skills. This score is not a measure of your full ability.</p>}
      {warnings.some(item => /incomplete|excluded.*posting/i.test(item)) && <p>Some postings did not meet the evidence checks, so they were left out of the comparison.</p>}
      <details className="cr-warnings"><summary>Why this score may be limited</summary><p>The score compares resume evidence with eligible technical requirements in the analyzed sample. It does not prove what you know or predict whether you will be hired.</p><List title="Analysis notes" items={warnings} /></details>
    </section>}
  </article>
}
