const steps = [
  ['Upload your resume', 'Start with the education, skills and projects you can demonstrate.'],
  ['Select your target role', 'Choose the career you want to prepare for.'],
  ['Analyze your profile and the market', 'The Profiler Agent extracts your experience. The Market Research Agent gathers requirements for the selected role.'],
  ['Identify skill gaps', 'The Gap Analysis Agent compares those requirements with the evidence in your profile.'],
  ['Generate your learning roadmap', 'The Mentor Agent uses the prioritized gaps to organize your next learning tasks.'],
]

export default function HowItWorks() {
  return <section className="editorial-split" id="how-it-works" aria-labelledby="process-title">
    <div><h2 id="process-title">How it works.</h2><p>The planned workflow follows your resume through five steps. Try the built-in example below.</p><a className="editorial-link" href="#resume">Explore a sample report ↓</a></div>
    <ol className="journey-steps">{steps.map(([title, copy], i) => <li key={title}><span aria-hidden="true">0{i + 1}</span><div><h3>{title}</h3><p>{copy}</p></div></li>)}</ol>
  </section>
}
