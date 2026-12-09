import { useEffect, useState } from 'react'
import { Blocks, ChartNoAxesCombined, Route } from 'lucide-react'

const items = [
  { title: '4 Specialized AI Agents', icon: Blocks, color: 'pink' },
  { title: 'Job Market Intelligence', icon: ChartNoAxesCombined, color: 'yellow' },
  { title: 'Personalized Career Roadmap', icon: Route, color: 'blue' },
]
const notes = [
  { id: 'resume', title: 'Resume analysis', text: 'Your resume is the starting point for identifying strengths and skills to develop.' },
  { id: 'how-it-works', title: 'How it works', text: 'Start with your strengths, compare them with in-demand skills, and use the gaps to shape your career roadmap.' },
]
export default function Highlights() {
  const [hash, setHash] = useState(() => window.location.hash)
  useEffect(() => {
    const change = () => setHash(window.location.hash)
    window.addEventListener('hashchange', change)
    return () => window.removeEventListener('hashchange', change)
  }, [])
  useEffect(() => {
    if (notes.some(note => '#' + note.id === hash)) {
      document.getElementById(hash.slice(1))?.focus()
    }
  }, [hash])
  return <section id="features" aria-label="Platform highlights" className="career-highlights">
    <ul>{items.map(({ title, icon: Icon, color }) => <li key={title}><span style={{backgroundColor: 'var(--color-'+color+')'}}><Icon size={23} strokeWidth={2.2}/></span>{title}</li>)}</ul>
    {notes.map(({ id, title, text }) => <div key={id} id={id} hidden={hash !== '#'+id} tabIndex="-1" className="highlight-note"><strong>{title}</strong><p>{text}</p></div>)}
  </section>
}
