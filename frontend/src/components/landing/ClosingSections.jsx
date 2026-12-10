import { useRef, useState } from 'react'
import { Plus } from 'lucide-react'
import { Button, Heading } from '../ui/Primitives'
import '../../styles/closing.css'

const comparison = [
  ['Personalized resume analysis', 'Reviews the skills and projects on your resume.', 'Examples and checklists for reviewing your own resume.'],
  ['Current job-market insights', 'Examines current requirements for your target role.', 'A snapshot of hiring requirements at publication.'],
  ['Role-specific skill-gap identification', 'Compares your skills with those the role calls for.', 'Role descriptions you compare with your own experience.'],
  ['Personalized learning roadmap', 'Builds a learning plan around your skill gaps.', 'A fixed study plan you adapt yourself.'],
  ['Market-driven skill prioritization', 'Prioritizes skills employers seek for your role.', 'A topic sequence set by the author.'],
]

export function Comparison() {
  return <section className="career-comparison" aria-labelledby="comparison-title">
    <Heading id="comparison-title">PREPARE SMARTER.<br/><span>NOT JUST HARDER.</span></Heading>
    <table>
      <caption className="sr-only">Planned Career Co-Pilot capabilities compared with static placement preparation guides</caption>
      <thead><tr><th scope="col">Preparation task</th><th scope="col">Career Co-Pilot <small>Planned</small></th><th scope="col">Static prep guides</th></tr></thead>
      <tbody>{comparison.map(([task, planned, traditional]) => <tr key={task}>
        <th scope="row">{task}</th><td>{planned}</td><td>{traditional}</td>
      </tr>)}</tbody>
    </table>
  </section>
}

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
  return <section className="career-faq" id="faq" aria-labelledby="faq-title">
    <div className="faq-heading"><img src="/assets/doodles/speech.svg" alt="" width="65" height="65"/><Heading id="faq-title">GOT QUESTIONS?</Heading></div>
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
  return <section className="journey-close" aria-labelledby="journey-title">
    <div><Heading id="journey-title">YOUR FUTURE<br/>WON'T WAIT.</Heading>
      <p>Take the first step toward a more focused career preparation journey.</p>
      <Button to="/login">Start Your Career Journey</Button>
    </div>
    <img className="object-contain" src="/assets/mascots/originals/peeking.png" width="530" height="362" loading="lazy" alt="The graduate peeks over a lime ledge."/>
  </section>
}

export function CareerFooter() {
  return <footer className="career-footer"><div className="footer-inner">
    <img className="footer-peek object-contain" src="/assets/mascots/originals/peeking.png" width="530" height="362" loading="lazy" alt="The graduate peeks over the footer."/>
    <div className="footer-columns"><div>
      <a className="career-brand" href="#home"><img src="/assets/doodles/mark.svg" alt="" width="41" height="41"/>Career Co-Pilot</a>
      <p>Personalized career preparation, from your first resume to a learning plan for your target role.</p>
    </div>
    <nav aria-label="Footer platform navigation"><h2>Platform</h2><a href="#features">Features</a><a href="#how-it-works">How It Works</a><a href="#platform-heading">About the Project</a></nav>
    <div><h2>Contact</h2><p>Contact details have yet to be published for this project.</p></div></div>
    <p className="footer-copyright">© {new Date().getFullYear()} Career Co-Pilot</p>
  </div></footer>
}
