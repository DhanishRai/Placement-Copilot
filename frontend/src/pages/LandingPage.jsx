import { useRef } from 'react'
import CareerIntro from '../components/landing/CareerIntro'
import Highlights from '../components/landing/Highlights'
import { ProblemStatement, PlatformIntroduction, CoreFeatures } from '../components/landing/CareerStory'
import HowItWorks from '../components/landing/HowItWorks'
import ResumePreview from '../components/landing/ResumePreview'
import { Comparison, CareerFAQ, FinalCTA, CareerFooter } from '../components/landing/ClosingSections'
import { useLandingMotion } from '../animations/useLandingMotion'
import '../styles/landing.css'
import '../styles/preview.css'

export default function LandingPage() {
  const page = useRef(null)
  useLandingMotion(page)
  return <div ref={page}><main id="home">
    <CareerIntro />
    <div className="career-page">
    <Highlights/>
    <ProblemStatement/>
    <PlatformIntroduction/>
    <CoreFeatures/>
    <HowItWorks/>
    <ResumePreview/>
    <Comparison/>
    <CareerFAQ/>
    <FinalCTA/>
    </div>
  </main><CareerFooter/></div>
}
