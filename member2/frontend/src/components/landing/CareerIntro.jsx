import { ArrowRight } from 'lucide-react'
import CareerNav from './CareerNav'
import WorkspacePreview from './WorkspacePreview'
import { PixelButton } from '../ui/PixelControls'
import '../../styles/career-intro.css'

export default function CareerIntro() {
  return <section className="career-intro px-system px-grid" aria-labelledby="career-heading">
    <CareerNav />
    <div className="career-pitch">
      <h1 id="career-heading">YOUR A<b>I</b> CO-PILOT<br />FOR CAREER GR<b>O</b>WTH.</h1>
      <p id="about">Analyze your resume, spot skill gaps and see what employers need. Build a personalized learning roadmap for your next role.</p>
      <div className="pitch-actions"><PixelButton to="/login">Get Started <ArrowRight size={17} /></PixelButton>
        <PixelButton variant="secondary" href="#how-it-works">How It Works</PixelButton></div>
    </div>
    <WorkspacePreview />
  </section>
}
