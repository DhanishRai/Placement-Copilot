import CareerIntro from '../components/landing/CareerIntro'
import { ProblemStatement, CoreFeatures, Collaboration, Benefits } from '../components/landing/CareerStory'
import HowItWorks from '../components/landing/HowItWorks'
import ResumePreview from '../components/landing/ResumePreview'
import { CareerFAQ, FinalCTA, CareerFooter } from '../components/landing/ClosingSections'
import '../styles/landing.css'
import '../styles/preview.css'

export default function LandingPage() {
  return <div className="px-system"><main id="home">
    <CareerIntro />
    <div className="career-editorial px-shell">
      <ProblemStatement />
      <CoreFeatures />
      <Collaboration />
      <HowItWorks />
      <ResumePreview />
      <Benefits />
      <CareerFAQ />
      <FinalCTA />
    </div>
  </main><CareerFooter /></div>
}
