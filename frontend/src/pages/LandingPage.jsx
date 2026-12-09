import { useRef } from 'react'
import { FileText, CirclePlay } from 'lucide-react'
import { Button, Heading } from '../components/ui/Primitives'
import CareerNav from '../components/landing/CareerNav'
import Highlights from '../components/landing/Highlights'
import { ProblemStatement, PlatformIntroduction, CoreFeatures } from '../components/landing/CareerStory'
import HowItWorks from '../components/landing/HowItWorks'
import ResumePreview from '../components/landing/ResumePreview'
import { Comparison, CareerFAQ, FinalCTA, CareerFooter } from '../components/landing/ClosingSections'
import { useLandingMotion } from '../animations/useLandingMotion'
import { Mascot } from '../components/mascots/Mascot'
import '../styles/landing.css'
import '../styles/preview.css'

export default function LandingPage() {
  const page = useRef(null)
  useLandingMotion(page)
  return <div ref={page}><main className="career-page" id="home">
    <section className="career-hero" aria-labelledby="career-heading">
      <CareerNav />
      <div className="hero-spread"><div className="hero-copy">
        <Heading as="h1" id="career-heading"><b>STOP GUESSING.</b><br/><b>START BUILDING</b><br/><span>YOUR CAREER.</span></Heading>
        <p id="about">Discover your strengths, identify in-demand skills and build a personalized roadmap toward your dream career.</p>
        <div className="hero-actions"><Button href="#resume" className="button resume-link"><FileText size={19}/>Analyze My Resume</Button><Button href="#how-it-works" className="button how-link"><CirclePlay size={19}/>See How It Works</Button></div>
      </div><div className="hero-art"><Mascot pose="hero" className="pilot"/></div></div>
    </section>
    <Highlights/>
    <ProblemStatement/>
    <PlatformIntroduction/>
    <CoreFeatures/>
    <HowItWorks/>
    <ResumePreview/>
    <Comparison/>
    <CareerFAQ/>
    <FinalCTA/>
  </main><CareerFooter/></div>
}
