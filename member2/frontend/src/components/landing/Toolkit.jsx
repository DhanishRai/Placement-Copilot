import { useState } from 'react'
import { PixelButton, PixelInput } from '../ui/PixelControls'

const panels = ['Colors', 'Typography', 'Controls']
const colors = [
  ['Ivory White', '--color-ivory'],
  ['Rich Black', '--color-rich-black'],
  ['Electric Blue', '--color-electric'],
  ['Lemon Zest', '--color-lemon'],
]

export default function Toolkit() {
  const [active, setActive] = useState('Colors')
  const [pressed, setPressed] = useState(false)
  return <section className="px-panel px-toolkit" id="toolkit" aria-labelledby="toolkit-heading">
    <div className="px-toolbar">
      <h2 className="px-heading" id="toolkit-heading">The toolkit</h2>
      <div className="px-options" role="group" aria-label="Choose a specimen">
        {panels.map(name => <PixelButton key={name} variant="secondary" aria-pressed={name === active}
          onClick={() => setActive(name)}>{name}</PixelButton>)}
      </div>
    </div>
    {active === 'Colors' && <ul className="px-samples">{colors.map(([name, token]) =>
      <li key={token}><div className="px-swatch" style={{ backgroundColor: `var(${token})` }} />
        <strong>{name}</strong><code>{getComputedStyle(document.documentElement).getPropertyValue(token).trim().toUpperCase()}</code>
      </li>)}</ul>}
    {active === 'Typography' && <div className="px-samples">
      <div><p className="px-heading">Epilogue</p><p>Headings and body copy</p></div>
      <div><p className="px-label">Psygen</p><p>Pixel accents and short labels</p></div>
    </div>}
    {active === 'Controls' && <div className="px-controls">
      <PixelInput label="Target role" placeholder="Data analyst" />
      <PixelButton aria-pressed={pressed} onClick={() => setPressed(!pressed)}>{pressed ? 'Selected' : 'Select sample'}</PixelButton>
    </div>}
  </section>
}
