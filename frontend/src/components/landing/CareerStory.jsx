import { Heading } from '../ui/Primitives'
import { Doodle } from '../mascots/Doodle'
import '../../styles/story.css'

export function ProblemStatement() {
  return <section className="direction-story" aria-labelledby="direction-heading">
    <div className="direction-art">
      <Doodle name="books" className="direction-books"/>
      <img className="puzzled-mascot object-contain" src="/assets/mascots/originals/confused.png" width="444" height="497" loading="lazy" alt="The graduate considers a cloud of question marks."/>
    </div>
    <Heading id="direction-heading">GOT THE DEGREE?<br/>BUT NOT THE <mark>DIRECTION?</mark></Heading>
    <p>Students often struggle to understand which skills employers expect, what they are missing and where to begin their placement preparation.</p>
  </section>
}

export function PlatformIntroduction() {
  return <section className="platform-story" aria-labelledby="platform-heading">
    <div className="platform-art"><img className="portfolio-art object-contain" src="/assets/mascots/originals/trophy.png" width="468" height="490" loading="lazy" alt="The graduate celebrates with a trophy."/></div>
    <div className="platform-copy">
      <Heading id="platform-heading">YOUR RESUME IS<br/>JUST THE BEGINNING.</Heading>
      <p>Career Co-Pilot compares the skills on your resume with what employers ask for in your target role. Your roadmap shows what to learn next and where to start.</p>
    </div>
  </section>
}

const features = [
  { title: 'KNOW YOUR GAPS.', text: 'Discover the skills you already have and identify what you need to improve.', pose: 'analyzing', alt: 'The graduate checks a resume with a magnifying glass.', width: 481, height: 465 },
  { title: 'KNOW THE MARKET.', text: 'Understand the skills and qualifications employers are looking for.', pose: 'market' },
  { title: 'BUILD YOUR FUTURE.', text: 'Follow a personalized learning roadmap designed around your career goals.', pose: 'roadmap', alt: 'The graduate follows a folded map with a compass.', width: 514, height: 449 },
]

export function CoreFeatures() {
  return <section className="core-features" id="features" aria-label="Core features" tabIndex="-1">
    {features.map(({ title, text, pose, alt, width, height }) =>
      <article className={`feature-poster poster-${pose}`} key={pose}>
        {alt && <div className="poster-stage"><img src={`/assets/mascots/originals/${pose}.png`} width={width} height={height} alt={alt} loading="lazy"/></div>}
        <div className="poster-copy"><Heading>{title}</Heading><p>{text}</p></div>
      </article>
    )}
  </section>
}
