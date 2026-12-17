const steps = [
  ['Upload your resume', 'Start with the education, skills and projects you can demonstrate.'],
  ['Select your target role', 'Choose the career you want to prepare for.'],
  ['Analyze your profile and the market', 'The Profiler Agent extracts your experience. The Market Research Agent gathers requirements for the selected role.'],
  ['Identify skill gaps', 'The Gap Analysis Agent compares those requirements with the evidence in your profile.'],
  ['Generate your learning roadmap', 'The Mentor Agent uses the prioritized gaps to organize your next learning tasks.'],
]

export default function HowItWorks() {
  return <section className="editorial-split" id="how-it-works" aria-labelledby="process-title">
    <div>
      <svg className="section-pixel-accent" viewBox="0 0 72 24" aria-hidden="true" shapeRendering="crispEdges">
        <rect x="0" y="12" width="12" height="12" fill="#0101FF" />
        <rect x="12" y="0" width="12" height="12" fill="#E7EB1B" />
        <rect x="24" y="12" width="12" height="12" fill="#E7EB1B" />
        <rect x="36" y="0" width="12" height="12" fill="#0101FF" />
        <rect x="60" y="12" width="12" height="12" fill="#E7EB1B" />
      </svg>
      <h2 id="process-title">How it works.</h2>
      <p>The planned workflow follows your resume through five steps. Try the built-in example below.</p>
      <a className="editorial-link" href="#resume">Explore a sample report ↓</a>
    </div>
    <ol className="journey-steps">{steps.map(([title, copy], i) => <li key={title}><span aria-hidden="true">0{i + 1}</span><div><h3>{title}</h3><p>{copy}</p></div></li>)}</ol>
  </section>
}
