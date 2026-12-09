import { useRef } from 'react'
import { FileText, CirclePlay } from 'lucide-react'
import { Button, Heading } from '../components/ui/Primitives'
import CareerNav from '../components/landing/CareerNav'
import Highlights from '../components/landing/Highlights'
import { useEntrance } from '../animations/useEntrance'
import '../styles/landing.css'

export default function LandingPage() {
  const art = useRef(null)
  useEntrance(art)
  return <main className="career-page" id="home">
    <section className="career-hero" aria-labelledby="career-heading">
      <CareerNav />
      <div className="hero-spread"><div className="hero-copy">
        <Heading as="h1" id="career-heading">STOP GUESSING.<br/>START BUILDING<br/><span>YOUR CAREER.</span></Heading>
        <p id="about">Discover your strengths, identify in-demand skills and build a personalized roadmap toward your dream career.</p>
        <div className="hero-actions"><Button href="#resume" className="button resume-link"><FileText size={19}/>Analyze My Resume</Button><Button href="#how-it-works" className="button how-link"><CirclePlay size={19}/>See How It Works</Button></div>
      </div><div ref={art} className="hero-art"><img className="pilot" src="/assets/mascots/graduate.svg" width="560" height="510" alt="A smiling graduate in sunglasses leaps from a laptop, resume in hand."/></div></div>
    </section>
    <Highlights/>
  </main>
}
