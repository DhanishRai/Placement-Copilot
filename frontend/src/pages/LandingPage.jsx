import { useRef } from 'react'
import CareerIntro from '../components/landing/CareerIntro'
import { ProblemStatement, CoreFeatures, Collaboration, Benefits } from '../components/landing/CareerStory'
import HowItWorks from '../components/landing/HowItWorks'
import ResumePreview from '../components/landing/ResumePreview'
import { CareerFAQ, FinalCTA, CareerFooter } from '../components/landing/ClosingSections'
import { useLandingMotion } from '../animations/useLandingMotion'
import '../styles/landing.css'
import '../styles/preview.css'

export default function LandingPage() {
  const rootRef = useRef(null)
  useLandingMotion(rootRef)
  return <div className="px-system" ref={rootRef}><main id="home">
    <CareerIntro />
    <div className="career-editorial px-shell">
      <ProblemStatement />
      <CoreFeatures />
      <Collaboration />
      <HowItWorks />
      <ResumePreview />
      <Benefits />
      <CareerFAQ />
    </div>
    <div className="career-closing px-grid">
      <FinalCTA />
      <CareerFooter />
    </div>
  </main></div>
}
