import { Layers3 } from 'lucide-react'
import FoundationSpecimen from '../components/landing/FoundationSpecimen'
import Toolkit from '../components/landing/Toolkit'

export default function FoundationPage() {
  return <>
    <header className="mast"><div className="shell row">
      <a className="brand" href="#main"><img src="/assets/doodles/mark.svg" alt="" width="41" height="41"/>Career Co-Pilot</a>
      <span className="edition"><Layers3 size={15}/> Foundation kit <b>v0.1</b></span>
    </div></header>
    <main id="main" className="shell"><FoundationSpecimen/><Toolkit/></main>
  </>
}
