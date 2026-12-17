import { ScanText, Telescope, ListFilter, Route } from 'lucide-react'
import PixelMark from '../ui/PixelMark'

const features = [
  [ScanText, 'Resume Analysis', 'Build a profile from your education, projects and the skills your resume demonstrates.'],
  [Telescope, 'Market Research', 'Find the tools and qualifications employers ask for in your target role.'],
  [ListFilter, 'Skill Gap Analysis', 'Compare role requirements with your profile to see which skills need work.'],
  [Route, 'Personalized Career Roadmap', 'Put those gaps in a learning sequence that builds on what you already know.'],
]

export function ProblemStatement() {
  return <section className="editorial-split" aria-labelledby="direction-heading">
    <h2 id="direction-heading">A degree is a starting point.<br /><em>What comes next?</em></h2>
    <p>Two job postings can ask for different tools under the same title. For a student preparing for placements, it can be hard to tell which requirements matter, where coursework already counts and what to learn before applying.</p>
  </section>
}

export function CoreFeatures() {
  return <section className="feature-section" id="features" aria-labelledby="features-title">
    <h2 id="features-title">YOUR CAREER PARTNER,<br />NOT JUST A TOOL.</h2>
    <ul className="feature-deck">{features.map(([Icon, title, copy]) =>
      <li key={title}><Icon aria-hidden="true" strokeWidth={1.5} /><h3>{title}</h3><p>{copy}</p></li>)}</ul>
  </section>
}

export function Collaboration() {
  return <section className="editorial-split" aria-labelledby="platform-heading">
    <div><h2 id="platform-heading">FOUR AGENTS.<br />ONE CAREER GOAL.</h2>
      <p>Each agent answers a different question about your preparation. Together, their findings connect your resume to a plan for one target role.</p></div>
    <figure className="agent-figure">
      <div className="agent-map px-grid" role="img" aria-label="Conceptual role map connecting the Profiler, Market Research, Gap Analysis and Mentor agents to Career Co-Pilot">
        <svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true"><path d="M25 18V34H50V66H25V82 M75 18V34H50 M50 66H75V82" fill="none" stroke="currentColor" vectorEffect="non-scaling-stroke" /></svg>
        {['Profiler Agent','Market Research Agent','Gap Analysis Agent','Mentor Agent'].map(name => <span key={name}>{name}</span>)}
        <b><PixelMark />Career Co-Pilot</b>
      </div>
      <figcaption>Conceptual role map. The five steps below show the planned execution order.</figcaption>
    </figure>
  </section>
}

export function Benefits() {
  return <section className="editorial-split benefits" aria-labelledby="benefits-title">
    <h2 id="benefits-title">Make study time<br /><em>count.</em></h2>
    <div><h3>Use the experience you have</h3><p>A course project can demonstrate SQL or statistical reasoning. Start with that evidence when deciding what belongs on your resume.</p>
    <h3>Choose your next learning task</h3><p>If your target role calls for reporting skills, practice building a report before starting another general course. A role-specific plan gives each study session a purpose.</p></div>
  </section>
}
