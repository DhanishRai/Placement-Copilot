import { useRef, useState } from 'react'
import { Plus } from 'lucide-react'
import PixelMark from '../ui/PixelMark'
import { PixelButton } from '../ui/PixelControls'

const questions = [
  ['How does the resume analyzer work?', 'The planned Profiler Agent will identify skills, education and projects in your resume. The preview uses a built-in example so you can explore a report without uploading a file.'],
  ['Who is this platform designed for?', 'Students and recent graduates preparing for placements can use it to plan what to learn for a specific role.'],
  ['How are skill gaps identified?', 'The Gap Analysis Agent will compare the skills listed on your resume with the requirements found for your target role. It will flag skills your resume doesn’t yet demonstrate.'],
  ['How is the learning roadmap generated?', 'The Mentor Agent will use your target role and priority skill gaps to organize recommended topics into a learning plan.'],
  ['Does the platform guarantee a placement?', 'No. Career Co-Pilot supports preparation. A skill-match score describes how closely a resume aligns with role requirements and does not predict a hiring outcome.'],
  ['What resume formats are supported?', 'PDF and DOCX are the planned formats. You can try either format with a built-in sample resume in the preview.'],
]

export function CareerFAQ() {
  const [open, setOpen] = useState(0)
  const buttons = useRef([])
  function moveFocus(event, index) {
    const last = questions.length - 1
    const targets = { Home: 0, End: last, ArrowDown: (index + 1) % questions.length, ArrowUp: (index + last) % questions.length }
    if (!Object.hasOwn(targets, event.key)) return
    event.preventDefault()
    buttons.current[targets[event.key]].focus()
  }
  return <section className="editorial-split career-faq" id="faq" aria-labelledby="faq-title">
    <h2 id="faq-title">Questions,<br /><em>answered.</em></h2>
    <div className="faq-list">{questions.map(([question, answer], i) => {
      const expanded = open === i
      return <div className="faq-item" data-expanded={expanded} key={question}>
        <h3><button type="button" ref={node => { buttons.current[i] = node }} id={`question-${i}`} aria-expanded={expanded}
          aria-controls={`answer-${i}`} onClick={() => setOpen(expanded ? null : i)} onKeyDown={event => moveFocus(event,i)}>
          {question}<Plus size={20} aria-hidden="true"/>
        </button></h3>
        <div className="faq-answer" id={`answer-${i}`} role="region" aria-labelledby={`question-${i}`} aria-hidden={!expanded}>
          <div><p>{answer}</p></div>
        </div>
      </div>
    })}</div>
  </section>
}

export function FinalCTA() {
  return <section className="editorial-close px-grid" aria-labelledby="journey-title">
    <h2 id="journey-title">YOUR FUTURE STARTS<br />WITH A PLAN.</h2>
    <PixelButton to="/login">Get Started</PixelButton>
  </section>
}

export function CareerFooter() {
  return <footer className="editorial-footer px-shell">
    <div><a className="intro-brand" href="#home"><PixelMark />Career Co-Pilot</a>
      <p>A multi-agent career readiness project for students preparing for placements.</p></div>
    <nav aria-label="Footer navigation"><a href="#home">Home</a><a href="#features">Features</a><a href="#how-it-works">How It Works</a><a href="#platform-heading">About the Project</a></nav>
    <p>© {new Date().getFullYear()} Career Co-Pilot</p>
  </footer>
}
