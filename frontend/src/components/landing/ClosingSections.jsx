import { useRef, useState } from 'react'
import { Link } from 'react-router-dom'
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

const PIXEL_WAVE_CELLS = [
  // [col, row, w, h, tone] on a 48x12 grid (cell = 30px -> 1440x360)
  // Top scattered specks & blocks
  [10, 0, 0.35, 0.35, 'primary'], [26, 0, 1, 1, 'muted'], [38, 0, 1, 1, 'muted'], [44, 0, 0.4, 0.4, 'primary'],
  [3, 1, 0.4, 0.4, 'primary'], [4, 1.5, 1, 1, 'primary'], [17, 1, 0.35, 0.35, 'primary'],
  [25, 1, 1, 1, 'primary'], [33, 1, 1, 1, 'primary'], [35, 1, 1, 1, 'muted'], [40, 1, 1, 1, 'primary'], [45, 1, 1, 1, 'muted'],
  [0, 2, 1, 1, 'muted'], [7, 2, 1, 3, 'primary'], [15, 2, 1, 1, 'muted'], [16, 2, 1, 1, 'muted'],
  [21, 2, 1, 1, 'muted'], [24, 2, 1, 1, 'muted'], [27, 2, 1, 1, 'primary'], [34, 2, 1, 1, 'muted'],
  [37, 2, 1, 1, 'muted'], [42, 2, 1, 1, 'primary'],
  [1, 3, 1, 1, 'primary'], [4, 3, 1, 1, 'muted'], [13, 3, 1, 2, 'primary'], [14, 3, 1, 1, 'muted'],
  [25, 3, 3, 2, 'primary'], [30, 3, 2, 2, 'primary'], [32, 3, 1, 1, 'muted'], [36, 3, 1, 1, 'primary'],
  [39, 3, 2, 2, 'primary'], [43, 3, 1, 1, 'muted'], [46, 3, 2, 2, 'primary'],
  // Main dense wave (rows 4-8)
  [0, 4, 1, 4, 'primary'], [1, 4, 2, 1, 'primary'], [3, 4, 4, 1, 'muted'], [8, 4, 2, 1, 'primary'],
  [11, 4, 2, 2, 'primary'], [15, 4, 2, 1, 'primary'], [18, 4, 1, 1, 'muted'], [19, 4, 1, 1, 'primary'],
  [21, 4, 2, 2, 'primary'], [23, 4, 1, 1, 'muted'], [28, 4, 2, 3, 'primary'], [32, 4, 4, 2, 'primary'],
  [37, 4, 2, 1, 'primary'], [41, 4, 2, 1, 'muted'], [44, 4, 2, 1, 'primary'],
  [1, 5, 7, 2, 'primary'], [9, 5, 2, 2, 'primary'], [13, 5, 5, 2, 'primary'], [19, 5, 1, 1, 'muted'],
  [20, 5, 1, 1, 'primary'], [23, 5, 5, 3, 'primary'], [30, 5, 2, 2, 'primary'], [36, 5, 1, 2, 'primary'],
  [41, 5, 3, 2, 'primary'], [46, 5, 2, 3, 'primary'],
  [0, 6, 1, 3, 'primary'], [2, 6, 3, 1, 'muted'], [5, 6, 5, 2, 'primary'], [11, 6, 2, 2, 'primary'],
  [17, 6, 3, 2, 'primary'], [20, 6, 3, 2, 'primary'], [31, 6, 1, 1, 'primary'], [34, 6, 2, 2, 'primary'],
  [37, 6, 4, 1, 'primary'], [44, 6, 2, 1, 'primary'],
  [1, 7, 2, 2, 'primary'], [4, 7, 7, 2, 'primary'], [12, 7, 4, 2, 'primary'], [16, 7, 4, 1, 'primary'],
  [20, 7, 3, 1, 'primary'], [28, 7, 3, 1, 'primary'], [33, 7, 1, 1, 'primary'], [36, 7, 6, 1, 'primary'],
  [42, 7, 3, 1, 'muted'], [45, 7, 3, 1, 'primary'],
  [1, 8, 2, 1, 'primary'], [4, 8, 4, 1, 'primary'], [9, 8, 2, 1, 'primary'], [13, 8, 5, 1, 'primary'],
  [18, 8, 3, 1, 'primary'], [24, 8, 1, 1, 'muted'], [26, 8, 3, 1, 'primary'], [31, 8, 2, 1, 'primary'],
  [35, 8, 2, 1, 'muted'], [38, 8, 2, 1, 'primary'], [41, 8, 1, 1, 'muted'], [46, 8, 2, 1, 'primary'],
  // Bottom scattered blocks & specks
  [0, 9, 1, 1, 'primary'], [2, 9, 1, 1, 'muted'], [5, 9, 1, 1, 'primary'], [8, 9, 1, 1, 'muted'],
  [11, 9, 1, 1, 'primary'], [15, 9, 1, 1, 'muted'], [21, 9, 1, 2, 'primary'], [25, 9, 1, 1, 'primary'],
  [29, 9, 1, 1, 'muted'], [33, 9, 1, 1, 'primary'], [37, 9, 1, 1, 'muted'], [43, 9, 1, 1, 'primary'],
  [1, 10, 0.35, 0.35, 'primary'], [3, 10, 1, 1, 'muted'], [7, 10, 1, 1, 'primary'], [13, 10, 0.4, 0.4, 'primary'],
  [18, 10, 1, 1, 'muted'], [23, 10, 0.35, 0.35, 'primary'], [27, 10, 1, 1, 'primary'], [31, 10, 0.4, 0.4, 'primary'],
  [36, 10, 1, 1, 'primary'], [40, 10, 0.35, 0.35, 'primary'], [44, 10, 1, 1, 'muted'],
  [8, 11, 1, 1, 'muted'], [16, 11, 0.35, 0.35, 'primary'], [25, 11, 0.35, 0.35, 'primary'], [39, 11, 0.4, 0.4, 'primary'],
]

function PixelWave() {
  return <div className="closing-wave" aria-hidden="true">
    <svg viewBox="0 0 1440 360" preserveAspectRatio="xMidYMid slice" shapeRendering="crispEdges">
      {PIXEL_WAVE_CELLS.map(([col, row, w, h, tone], i) => (
        <rect
          key={i}
          x={col * 30}
          y={row * 30}
          width={w * 30}
          height={h * 30}
          className={tone === 'muted' ? 'wave-cell wave-cell--muted' : 'wave-cell'}
        />
      ))}
    </svg>
  </div>
}

export function FinalCTA() {
  return <section className="closing-cta px-shell" aria-labelledby="journey-title">
    <div className="closing-badge" aria-hidden="true"><PixelMark /></div>
    <h2 id="journey-title">YOUR FUTURE ST<b>A</b>RTS<br />W<b>I</b>TH A PL<b>A</b>N.</h2>
    <div className="closing-actions">
      <PixelButton to="/login">Get Started</PixelButton>
      <PixelButton variant="secondary" href="#how-it-works">How It Works</PixelButton>
    </div>
  </section>
}

export function CareerFooter() {
  return <>
    <PixelWave />
    <footer className="closing-footer px-shell">
      <div className="closing-brand">
        <a className="intro-brand" href="#home"><PixelMark />Career Co-Pilot</a>
        <p>A multi-agent career readiness workspace built to map your skills and guide your next move.</p>
        <p className="closing-copy">© {new Date().getFullYear()} Career Co-Pilot</p>
      </div>
      <div className="closing-columns">
        <div>
          <h3>Platform</h3>
          <a href="#features">Features</a>
          <a href="#how-it-works">How It Works</a>
          <a href="#resume">Sample Report</a>
          <a href="#faq">FAQ</a>
        </div>
        <div>
          <h3>Account</h3>
          <Link to="/login">Login</Link>
          <Link to="/signup">Sign Up</Link>
          <Link to="/dashboard">Dashboard</Link>
        </div>
        <div>
          <h3>Project</h3>
          <a href="#home">Home</a>
          <a href="#platform-heading">About</a>
          <Link to="/foundation">Design System</Link>
        </div>
      </div>
    </footer>
  </>
}
