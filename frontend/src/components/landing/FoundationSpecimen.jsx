import { useRef } from 'react'
import { AudioLines, PanelsTopLeft } from 'lucide-react'
import { Section, Label, Heading, Button } from '../ui/Primitives'
import Pilot from '../mascots/Pilot'
import { useEntrance } from '../../animations/useEntrance'

export default function FoundationSpecimen() {
  const art = useRef(null)
  useEntrance(art)
  return <Section className="specimen" aria-labelledby="specimen-heading">
    <div className="specimen-copy">
      <Label><i className="square" /> Design foundation</Label>
      <Heading as="h1" id="specimen-heading">CAREER<br/><span>CO-PILOT</span><em>.</em></Heading>
      <p>A multi-agent system for personalized career readiness. The visual foundation for your next career move.</p>
      <Button href="#toolkit"><PanelsTopLeft size={18}/> Explore the toolkit</Button>
    </div>
    <figure className="art" ref={art}>
      <span aria-hidden="true" className="reg tl">+</span><span aria-hidden="true" className="reg tr">+</span>
      <Pilot /><figcaption><AudioLines size={15}/> MEET PILOT</figcaption>
      <span aria-hidden="true" className="reg bl">+</span><span aria-hidden="true" className="reg br">+</span>
    </figure>
  </Section>
}
