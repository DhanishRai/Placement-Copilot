import { useEffect, useRef, useState } from 'react'
import { Menu, X } from 'lucide-react'
import { PixelButton } from '../ui/PixelControls'
import PixelMark from '../ui/PixelMark'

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
  return <nav ref={nav} className="intro-nav" aria-label="Main navigation" onBlur={e => {
    if (!e.currentTarget.contains(e.relatedTarget)) setOpen(false)
  }}>
    <a className="intro-brand" href="#home" onClick={() => setOpen(false)}><PixelMark />Career Co-Pilot</a>
    <div className="intro-links" id="career-links" data-open={open}>
      {[['Home','home'],['Features','features'],['How It Works','how-it-works'],['About','about']].map(([label,id]) =>
        <a key={id} href={'#'+id} onClick={() => setOpen(false)}>{label}</a>)}
    </div>
    <PixelButton to="/login" className="intro-start" onClick={() => setOpen(false)}>Get Started</PixelButton>
    <button ref={toggle} className="intro-toggle" type="button" aria-label={open ? 'Close menu' : 'Open menu'} aria-controls="career-links" aria-expanded={open} onClick={() => setOpen(!open)}>{open ? <X/> : <Menu/>}</button>
  </nav>
}
