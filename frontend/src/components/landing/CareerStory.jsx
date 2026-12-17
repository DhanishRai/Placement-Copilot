import { ScanText, Telescope, ListFilter, Route, FileText, Sparkles } from 'lucide-react'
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
  return <section className="feature-section px-grid" id="features" aria-labelledby="features-title">
    <h2 id="features-title">
      Y<b className="px-lemon">O</b>UR CAREER <b className="px-lemon">PA</b>RTNER,<br />
      NOT JUST A T<b className="px-blue">O</b>O<b className="px-blue">L</b>.
    </h2>
    <div className="feature-stage">
      <div className="feature-cluster feature-cluster--tr" aria-hidden="true">
        <span className="fc-lg fc-lemon" /><span className="fc-md fc-blue" /><span className="fc-sm fc-lemon" />
        <span className="fc-xs fc-blue" /><span className="fc-xs fc-lemon" /><span className="fc-sm fc-blue" />
      </div>
      <div className="feature-cluster feature-cluster--bl" aria-hidden="true">
        <span className="fc-lg fc-lemon" /><span className="fc-md fc-blue" /><span className="fc-sm fc-lemon" />
        <span className="fc-xs fc-blue" /><span className="fc-xs fc-lemon" /><span className="fc-sm fc-blue" />
      </div>
      <ul className="feature-deck">{features.map(([Icon, title, copy]) =>
        <li key={title}>
          <span className="feature-badge" aria-hidden="true"><Icon strokeWidth={1.75} /></span>
          <div><h3>{title}</h3><p>{copy}</p></div>
        </li>)}</ul>
    </div>
  </section>
}

const hubNodes = [
  { side: 'left', slot: 'top', Icon: FileText, label: 'Resume Input' },
  { side: 'left', slot: 'mid', Icon: ScanText, label: 'Profiler Agent' },
  { side: 'left', slot: 'bot', Icon: Telescope, label: 'Market Research' },
  { side: 'right', slot: 'top', Icon: Sparkles, label: 'Skill Matching' },
  { side: 'right', slot: 'mid', Icon: ListFilter, label: 'Gap Analysis' },
  { side: 'right', slot: 'bot', Icon: Route, label: '8-Week Roadmap' },
]

export function Collaboration() {
  return <section className="circuit-section px-grid" aria-labelledby="platform-heading">
    <div className="circuit-head">
      <h2 id="platform-heading">
        F<b className="px-lemon">O</b>UR AGEN<b className="px-blue">T</b>S.<br />
        ONE C<b className="px-blue">A</b>REER G<b className="px-lemon">O</b>AL.
      </h2>
      <p>Each agent answers a different question about your preparation. Together, their findings connect your resume to a plan for one target role.</p>
    </div>

    <div className="circuit-stage" role="img" aria-label="Circuit diagram connecting Resume Input, Profiler Agent, Market Research, Skill Matching, Gap Analysis and 8-Week Roadmap to the Career Co-Pilot hub">
      <svg className="circuit-wires" viewBox="0 0 1000 420" preserveAspectRatio="none" aria-hidden="true">
        {/* Left 3 traces */}
        <path d="M235 88 H365 L445 190 H465" />
        <path d="M125 210 H465" />
        <path d="M265 332 H375 L445 230 H465" />
        {/* Right 3 traces */}
        <path d="M765 88 H635 L555 190 H535" />
        <path d="M875 210 H535" />
        <path d="M735 332 H625 L555 230 H535" />
      </svg>

      {/* Scattered pixel specks */}
      <span className="circuit-speck speck-1" aria-hidden="true" />
      <span className="circuit-speck speck-2" aria-hidden="true" />
      <span className="circuit-speck speck-3" aria-hidden="true" />
      <span className="circuit-speck speck-4" aria-hidden="true" />
      <span className="circuit-speck speck-5" aria-hidden="true" />
      <span className="circuit-speck speck-6" aria-hidden="true" />
      <span className="circuit-speck speck-7" aria-hidden="true" />
      <span className="circuit-speck speck-8" aria-hidden="true" />

      <div className="circuit-hub" title="Career Co-Pilot">
        <PixelMark />
      </div>

      {hubNodes.map(({ side, slot, Icon, label }) => (
        <div key={label} className={`circuit-node circuit-node--${side}-${slot}`} title={label}>
          <span className="circuit-tile"><Icon aria-hidden="true" strokeWidth={1.75} /></span>
          <span className="circuit-label">{label}</span>
        </div>
      ))}
    </div>
  </section>
}

export function Benefits() {
  return <section className="editorial-split benefits" aria-labelledby="benefits-title">
    <h2 id="benefits-title">Make study time<br /><em>count.</em></h2>
    <div><h3>Use the experience you have</h3><p>A course project can demonstrate SQL or statistical reasoning. Start with that evidence when deciding what belongs on your resume.</p>
    <h3>Choose your next learning task</h3><p>If your target role calls for reporting skills, practice building a report before starting another general course. A role-specific plan gives each study session a purpose.</p></div>
  </section>
}
