import { Heading } from '../ui/Primitives'
import { Doodle } from '../mascots/Doodle'
import { Arm, Head, ink, lime, paper } from '../mascots/Character'
import { Resume } from '../mascots/Props'
import '../../styles/story.css'

export function ProblemStatement() {
  return <section className="direction-story" aria-labelledby="direction-heading">
    <div className="direction-art">
      <Doodle name="books" className="direction-books"/>
      <img src="/assets/mascots/confused.svg" width="340" height="334" loading="lazy" alt="The graduate scratches their head beneath two question marks."/>
    </div>
    <Heading id="direction-heading">GOT THE DEGREE?<br/>BUT NOT THE <mark>DIRECTION?</mark></Heading>
    <p>Students often struggle to understand which skills employers expect, what they are missing and where to begin their placement preparation.</p>
  </section>
}

function PortfolioIllustration() {
  return <svg className="portfolio-art" viewBox="0 0 470 360" role="img" aria-label="The graduate holds up a resume from an open career portfolio." fill={paper} stroke={ink} strokeWidth="4" strokeLinejoin="round" strokeLinecap="round">
    <g transform="rotate(-4 230 219)">
      <path fill={ink} d="M67 160v-42q0-9 10-9h84l24 21h173q10 0 10 12v166H67Z"/>
      <path fill={lime} d="M93 289 83 135l224-9 15 170Z"/>
      <Head transform="translate(231 183) rotate(-4)"/>
      <Arm side="left" upper="M153 199q-22 9-37-5" lower="M116 194q-11-11-15-25" hand="translate(101 169) rotate(-20)" prop={<Resume transform="translate(79 137) rotate(-17)"/>}/>
      <path fill={ink} d="M52 218q-2-9 8-9h97l18 14h199q12 0 10 11l-8 86q-1 8-10 8H83q-10 0-12-9Z"/>
      <path fill={lime} d="M48 211q-2-9 8-9h96l19 14h199q10 0 9 10l-9 86q-1 8-10 8H78q-9 0-11-9Z"/>
      <path fill="none" strokeWidth="2" d="m81 303 35 0m5 0h7m216-70h18"/>
      <g transform="rotate(4 276 270)">
        <rect x="244" y="250" width="68" height="36" rx="2"/>
        <path fill="none" strokeWidth="3" d="m252 267 5 5 9-12m8 5h28m-28 7h16"/>
      </g>
      <Arm side="right" upper="M313 190q23-4 29 7" lower="M342 197q9 16-1 24" hand="translate(341 221) rotate(167)"/>
    </g>
    <Doodle name="star" x="369" y="61" width="35" height="35"/>
  </svg>
}

export function PlatformIntroduction() {
  return <section className="platform-story" id="how-it-works" aria-labelledby="platform-heading" tabIndex="-1">
    <div className="platform-art"><PortfolioIllustration/></div>
    <div className="platform-copy">
      <Heading id="platform-heading">YOUR RESUME IS<br/>JUST THE BEGINNING.</Heading>
      <p>Career Co-Pilot compares the skills on your resume with what employers ask for in your target role. Your roadmap shows what to learn next and where to start.</p>
    </div>
  </section>
}

const features = [
  { title: 'KNOW YOUR GAPS.', text: 'Discover the skills you already have and identify what you need to improve.', pose: 'analyzing', alt: 'The graduate checks a resume with a magnifying glass.', width: 366, height: 325 },
  { title: 'KNOW THE MARKET.', text: 'Understand the skills and qualifications employers are looking for.', pose: 'market', alt: 'The graduate points out an upward trend on an employment chart.', width: 424, height: 323 },
  { title: 'BUILD YOUR FUTURE.', text: 'Follow a personalized learning roadmap designed around your career goals.', pose: 'roadmap', alt: 'The graduate follows a folded map with a compass.', width: 405, height: 332 },
]

export function CoreFeatures() {
  return <section className="core-features" id="features" aria-label="Core features" tabIndex="-1">
    {features.map(({ title, text, pose, alt, width, height }) =>
      <article className={`feature-poster poster-${pose}`} key={pose} id={pose === 'analyzing' ? 'resume' : undefined}>
        <div className="poster-stage"><img src={`/assets/mascots/${pose}.svg`} loading="lazy" width={width} height={height} alt={alt}/></div>
        <div className="poster-copy"><Heading>{title}</Heading><p>{text}</p></div>
      </article>
    )}
  </section>
}
