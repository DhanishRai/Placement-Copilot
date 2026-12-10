import AnimatedMascot from './AnimatedMascot'

const runningFrames = Array.from({ length: 64 }, (_, i) =>
  `/assets/mascots/running/frame_${String(i + 1).padStart(3, '0')}.webp`)

export default function HeroMascot() {
  return <div className="hero-art">
    <AnimatedMascot frames={runningFrames} fps={8} width={640} height={640}
      alt="A grinning mascot in a bow tie and oversized sneakers runs in place, resume in hand."/>
  </div>
}
