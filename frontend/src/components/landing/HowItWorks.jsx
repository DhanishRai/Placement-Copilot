import { Button, Heading } from '../ui/Primitives'
import { Compass, MapProp, Resume } from '../mascots/Props'
import { ink, paper } from '../mascots/Character'

const steps = [
  { title: 'Upload Your Resume', agent: 'The Profiler Agent identifies your skills, education and projects.', color: 'pink', art: <Resume transform="translate(49 49) rotate(-12) scale(.62)"/> },
  { title: 'Explore the Market', agent: 'The Market Research Agent analyzes requirements for your target role.', color: 'yellow', art: <g transform="rotate(6 48 48)"><path d="M12 19h73v56H12zM50 76v9m-16 0h33"/><path fill="var(--color-blue)" d="M22 66V54h9v12zm17 0V47h9v19zm17 0V40h9v26z"/><path fill="none" d="m21 46 18-14 10 4 20-12m-10 0h11v10"/></g> },
  { title: 'Discover Your Skill Gaps', agent: 'The Gap Analysis Agent identifies missing and high-priority skills.', color: 'blue', art: <g transform="rotate(-12 48 48)"><path d="M18 14h49v69H18z"/><path d="m25 30 4 4 7-10m4 6h17m-32 15h20m-20 10h13" fill="none"/><path fill={ink} d="m62 60 18 19-6 6-19-20z"/><circle cx="54" cy="54" r="18" fill="var(--color-lime)"/><circle cx="54" cy="54" r="12"/><path d="m48 54 4 4 8-9" fill="none"/></g> },
  { title: 'Get Your Roadmap', agent: 'The Mentor Agent generates a personalized learning plan.', color: 'lime', art: <><g transform="translate(-40 -93) scale(.71)"><MapProp/></g><g transform="translate(-158 -57) scale(.6)"><Compass/></g></> },
]

export default function HowItWorks() {
  return <section className="process-section" id="how-it-works" tabIndex="-1" aria-labelledby="process-title">
    <div className="process-intro">
      <Heading id="process-title">YOUR NEXT JOB.<br/>FOUR SIMPLE STEPS.</Heading>
      <p>Start with your resume. Follow four agents from the skills you already have to a learning plan for the role you want.</p>
      <Button href="#resume">Get Started</Button>
    </div>
    <ol className="process-list">
      {steps.map(({title, agent, color, art}, index) => <li key={title} style={{'--step-color': 'var(--color-'+color+')'}}>
        <div className="process-top"><span>STEP 0{index + 1}</span>
          <svg viewBox="0 0 96 96" aria-hidden="true" fill={paper} stroke={ink} strokeWidth="3.2" strokeLinejoin="round" strokeLinecap="round">{art}</svg>
        </div>
        <h3>{title}</h3><p>{agent}</p>
      </li>)}
    </ol>
  </section>
}
