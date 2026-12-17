import { ArrowRight } from 'lucide-react'
import CareerNav from './CareerNav'
import WorkspacePreview from './WorkspacePreview'
import { PixelButton } from '../ui/PixelControls'
import '../../styles/career-intro.css'

export default function CareerIntro() {
  return <section className="career-intro px-system px-grid" aria-labelledby="career-heading">
    <div className="intro-checkers intro-checkers--tl" aria-hidden="true">
      <span /><span /><span /><span />
    </div>
    <div className="intro-checkers intro-checkers--tr" aria-hidden="true">
      <span /><span /><span /><span />
    </div>
    <CareerNav />
    <div className="career-pitch">
      <p className="pitch-pill"><i aria-hidden="true" />AI-Powered Career Readiness</p>
      <h1 id="career-heading">
        Y<b className="px-lemon">OU</b>R A<b>I</b> CO-PIL<b>O</b>T<br />
        FOR C<b>AR</b>EER GR<b className="px-lemon">OW</b>TH.
      </h1>
      <p id="about">Analyze your resume, spot skill gaps and see what employers need. Build a personalized learning roadmap for your next role.</p>
      <div className="pitch-actions">
        <PixelButton to="/login">Get Started <ArrowRight size={17} /></PixelButton>
        <PixelButton variant="secondary" className="pitch-demo" href="#how-it-works">How It Works</PixelButton>
      </div>
    </div>
    <WorkspacePreview />
  </section>
}
