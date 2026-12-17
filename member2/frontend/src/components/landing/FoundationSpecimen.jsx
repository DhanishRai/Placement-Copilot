import { ArrowDown } from 'lucide-react'
import { PixelButton } from '../ui/PixelControls'

export default function FoundationSpecimen() {
  return <section className="px-specimen" aria-labelledby="specimen-heading">
    <div className="px-stack">
      <h1 className="px-title" id="specimen-heading">Design<br />foundation.</h1>
      <p className="px-copy">The colors, typography and controls for Career Co-Pilot.</p>
      <PixelButton href="#toolkit">Explore the toolkit <ArrowDown size={16} aria-hidden="true" /></PixelButton>
    </div>
    <div className="px-glyph px-grid" aria-hidden="true">Aa</div>
  </section>
}
