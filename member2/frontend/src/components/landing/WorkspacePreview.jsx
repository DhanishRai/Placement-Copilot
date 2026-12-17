import { LayoutDashboard, ScanText, Route, ArrowUpRight } from 'lucide-react'
import PixelMark from '../ui/PixelMark'

const milestones = [
  ['01', 'SQL foundations', 'Weeks 1–3'],
  ['02', 'Power BI reporting', 'Weeks 4–6'],
  ['03', 'Statistics in practice', 'Weeks 7–8'],
]

export default function WorkspacePreview() {
  return <section className="workspace-preview" aria-labelledby="workspace-title">
    <header className="workspace-bar"><span><PixelMark />Career workspace</span><strong>Sample data</strong></header>
    <div className="workspace-layout">
      <aside className="workspace-side" aria-label="Preview sections">
        <ul><li><LayoutDashboard />Overview</li><li><ScanText />Skill profile</li><li><Route />Learning roadmap</li></ul>
      </aside>
      <div className="workspace-content">
        <header><p>Target role / Data Analyst</p><h2 id="workspace-title">Career readiness overview</h2></header>
        <div className="workspace-panels">
          <div className="workspace-match"><h3>Skill match</h3><strong>72<span>%</span></strong>
            <div className="skill-meter" aria-hidden="true"><i /></div>
          </div>
          <div className="workspace-gaps"><h3>Missing skills</h3><strong>5</strong><p>Priorities include SQL, Power BI and statistics.</p></div>
        </div>
        <div className="workspace-roadmap"><h3>Learning roadmap <ArrowUpRight aria-hidden="true" size={17} /></h3>
          <ol>{milestones.map(([step, skill, weeks]) => <li key={step}><i>{step}</i><div><b>{skill}</b><p>{weeks}</p></div></li>)}</ol>
        </div>
      </div>
    </div>
  </section>
}
