import { Blocks, ChartNoAxesCombined, Route } from 'lucide-react'

const items = [
  { title: '4 Specialized AI Agents', icon: Blocks, color: 'pink' },
  { title: 'Job Market Intelligence', icon: ChartNoAxesCombined, color: 'yellow' },
  { title: 'Personalized Career Roadmap', icon: Route, color: 'blue' },
]
export default function Highlights() {
  return <section aria-label="Platform highlights" className="career-highlights">
    <ul>{items.map(({ title, icon: Icon, color }) => <li key={title}><span style={{backgroundColor: 'var(--color-'+color+')'}}><Icon size={23} strokeWidth={2.2}/></span>{title}</li>)}</ul>
  </section>
}
