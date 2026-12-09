import { useState } from 'react'
import { Palette, Type, MousePointer2 } from 'lucide-react'
import { Button, Heading, Section } from '../ui/Primitives'

const panels = [{ name: 'Colors', icon: Palette }, { name: 'Typography', icon: Type }, { name: 'Controls', icon: MousePointer2 }]
const colors = ['Lime', 'Pink', 'Yellow', 'Blue', 'Lavender', 'Ink', 'White']

export default function Toolkit() {
  const [active, setActive] = useState('Colors')
  const [pressed, setPressed] = useState(false)
  return <Section id="toolkit" aria-labelledby="toolkit-heading">
    <div className="tool-head"><Heading id="toolkit-heading">THE TOOLKIT</Heading>
      <div className="switcher" role="group" aria-label="Choose a specimen">
        {panels.map(({ name, icon: Icon }) => <button key={name} type="button" aria-pressed={name === active} onClick={() => setActive(name)}><Icon size={16}/>{name}</button>)}
      </div>
    </div>
    {active === 'Colors' && <ul className="swatches">{colors.map(name => {
      const token = '--color-' + name.toLowerCase()
      const hex = getComputedStyle(document.documentElement).getPropertyValue(token).trim().toUpperCase()
      return <li key={name}><div style={{background: `var(${token})`}}/><strong>{name}</strong><code>{hex}</code></li>
    })}</ul>}
    {active === 'Typography' && <div className="type-sample"><div><small>ANTON · DISPLAY</small><Heading as="p">YOUR NEXT MOVE</Heading></div><div><small>DM SANS · BODY</small><p>Practice your pitch. Prepare for the interview.</p></div></div>}
    {active === 'Controls' && <div className="control-sample"><Button aria-pressed={pressed} onClick={() => setPressed(!pressed)}><MousePointer2 size={16}/>{pressed ? 'Selected' : 'Select sample'}</Button><p>Interactive button specimen</p></div>}
  </Section>
}
