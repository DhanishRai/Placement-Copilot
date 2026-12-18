import { Link, useNavigate } from 'react-router-dom'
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

function GapList({ title, items }) {
  return <List title={title} items={items} render={skill => <>
    <strong>{skill.market_skill}</strong> <span>· {skill.priority} priority</span>
    {skill.student_skill && <span> · Resume: {skill.student_skill}</span>}
    {skill.posting_count > 0 && <span> · {skill.posting_count} posting{skill.posting_count === 1 ? '' : 's'}</span>}
    {skill.match_method && <span> · {skill.match_method} match</span>}
    {skill.student_evidence_origins?.length > 0 && <p>Resume origins: {skill.student_evidence_origins.join(', ')}</p>}
    {skill.rationale && <p>{skill.rationale}</p>}
  </>} />
}

function Summary({ report, market, gaps, result }) {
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
    <List title="Technical skills" items={profile.technical_skills} render={item => <><strong>{item.name}</strong> · {item.origin}{item.evidence && <p>Evidence: {item.evidence}</p>}</>} />
    <List title="Soft skills" items={profile.soft_skills} render={item => <><strong>{item.name}</strong> · {item.origin}{item.evidence && <p>Evidence: {item.evidence}</p>}</>} />
    <List title="Education" items={profile.education} render={item => [item.degree, item.institution, item.graduation_year, item.cgpa == null ? null : `CGPA ${item.cgpa}${item.cgpa_scale ? `/${item.cgpa_scale}` : ''}`].filter(Boolean).join(' · ')} />
    <List title="Projects" items={profile.projects} /><List title="Certifications" items={profile.certifications} />
    <List title="Internships" items={profile.internships} /><List title="Work experience" items={profile.work_experience} />
    {!profile.technical_skills?.length && <p>No technical skills were verified from this resume.</p>}
  </section>
}

function Market({ market, synthetic, warnings }) {
  const skills = [...(market.skills || [])].sort((a, b) => b.posting_count - a.posting_count)
  const postingsById = new Map((market.postings || []).map(post => [post.source_id, post]))
  return <section className="cr-section"><h2>Market evidence</h2>
    <p>{synthetic ? 'Fictional postings for demonstration only.' : 'Counts include successfully analyzed postings only.'} {market.sample_size ?? 0} analyzed posting{market.sample_size === 1 ? '' : 's'}.</p>
    <div className="cr-demand" aria-label="Ranked skill demand">{skills.map(skill => <div className="cr-demand-row" key={skill.name}>
      <div className="cr-demand-label"><strong>{skill.name}</strong><span>{skill.posting_count}/{market.sample_size} · {Math.round(skill.demand_frequency * 100)}% · {skill.category}</span></div>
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
    </div>)}</div>
    {!skills.length && <p>No validated skill requirements were extracted from this sample.</p>}
    <List title="Original posting sources" items={market.postings} render={post => <>{post.title}{post.company && <> · {post.company}</>}{post.location && <> · {post.location}</>}{post.source && <> · {post.source}</>}{post.source_url && <a href={post.source_url} target="_blank" rel="noopener noreferrer"> View source</a>}</>} />
    <p className="cr-method">{warnings.some(item => item.includes('Deterministic technical vocabulary')) ? 'Method: explicit technical vocabulary matches in original descriptions. Other skills may be missed.' : 'Method: structured analysis with posting-level evidence validation.'} Retrieved {market.retrieved_at ? new Date(market.retrieved_at).toLocaleString() : 'at an unavailable time'}.</p>
  </section>
}

function Gaps({ report, gaps, market }) {
  return <><section className="cr-section"><h2>Technical readiness</h2>
    <p className="cr-score">{report.readiness_score == null ? 'Unavailable for this sample' : `${report.readiness_score}%`}</p>
    <p>Resume-based technical skill coverage against eligible job-market requirements. This is not a placement probability.</p>
    <p><strong>Scoring method:</strong> {gaps.scoring_method || report.scoring_method || 'See report methodology.'}</p>
    {report.readiness_score == null && <p>At least ten successfully analyzed relevant postings and eligible technical demand are required. Current sample: {market.sample_size ?? 0}.</p>}
  </section><section className="cr-section"><h2>Skill comparison</h2>
    <GapList title="Matched" items={gaps.matched_skills} /><GapList title="Partial" items={gaps.partial_skills} /><GapList title="Missing" items={gaps.missing_skills} />
    {!gaps.skill_matches?.length && <p>No validated technical market requirements are available for gap analysis. This does not mean there are no skills to learn.</p>}
  </section></>
}

function Roadmap({ roadmap }) {
  return <section className="cr-section" id="roadmap"><h2>Learning roadmap</h2>
    <p>Weekly study budget: {roadmap.available_hours_per_week == null ? 'Not specified' : `${roadmap.available_hours_per_week} hours`}</p>
    {roadmap.weeks?.length ? <ol className="cr-weeks">{roadmap.weeks.map((week, index) => <li key={week.week_number}><details open={index === 0}>
      <summary>Week {week.week_number}<span>{roadmap.available_hours_per_week == null ? 'Hours not specified' : `${week.estimated_hours} study hours`}</span></summary>
      <List title="Skills" items={week.skills_to_learn} /><List title="Objectives" items={week.learning_objectives} />
      <List title="Exercises" items={week.practical_exercises} /><List title="Milestones" items={week.measurable_milestones} />
    </details></li>)}</ol> : <p>No roadmap weeks were returned.</p>}
  </section>
}

export default function CareerResults({ base, result, onClear, section = 'results' }) {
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
    {(all || section === 'learning-roadmap') && <Roadmap roadmap={roadmap} />}
    {warnings.length > 0 && <details className="cr-warnings"><summary>Warnings and technical limitations ({warnings.length})</summary><List title="Complete details" items={warnings} /></details>}
  </article>
}
