import { useEffect, useRef, useState } from 'react'
import { Menu, X } from 'lucide-react'
import { Button } from '../ui/Primitives'

export default function CareerNav() {
  const [open, setOpen] = useState(false)
  const toggle = useRef(null)
  const nav = useRef(null)
  useEffect(() => {
    if (!open) return
    const closeOutside = e => { if (!nav.current.contains(e.target)) setOpen(false) }
    const closeEscape = e => {
      if (e.key === 'Escape') { setOpen(false); toggle.current.focus() }
    }
    document.addEventListener('pointerdown', closeOutside)
    document.addEventListener('keydown', closeEscape)
    return () => {
      document.removeEventListener('pointerdown', closeOutside)
      document.removeEventListener('keydown', closeEscape)
    }
  }, [open])
  return <nav ref={nav} className="career-nav" aria-label="Main navigation" onBlur={e => {
    if (!e.currentTarget.contains(e.relatedTarget)) setOpen(false)
  }}>
    <a className="career-brand" href="#home" onClick={() => setOpen(false)}><img src="/assets/doodles/mark.svg" alt="" width="39" height="39"/>Career Co-Pilot</a>
    <div className="nav-links" id="career-links" data-open={open}>
      {[['Home','home'],['Features','features'],['How It Works','how-it-works'],['About','about']].map(([label,id]) =>
        <a key={id} href={'#'+id} onClick={() => setOpen(false)}>{label}</a>)}
    </div>
    <Button href="#resume" className="button nav-start" onClick={() => setOpen(false)}>Get Started</Button>
    <button ref={toggle} className="menu-toggle" type="button" aria-label={open ? 'Close menu' : 'Open menu'} aria-controls="career-links" aria-expanded={open} onClick={() => setOpen(!open)}>{open ? <X/> : <Menu/>}</button>
  </nav>
}
