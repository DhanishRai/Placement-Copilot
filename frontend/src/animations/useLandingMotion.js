import { useLayoutEffect } from 'react'
import gsap from 'gsap'
import { ScrollTrigger } from 'gsap/ScrollTrigger'

gsap.registerPlugin(ScrollTrigger)

export function useLandingMotion(rootRef) {
  useLayoutEffect(() => {
    const media = gsap.matchMedia()
    media.add('(prefers-reduced-motion: no-preference)', () => {
      const root = rootRef.current
      if (!root) return

      // Hero entrance on initial load
      gsap.from(root.querySelectorAll('.pitch-pill, .career-pitch h1, #about, .pitch-actions'), {
        y: 20,
        opacity: 0,
        duration: 0.55,
        stagger: 0.08,
        ease: 'power3.out',
        clearProps: 'transform,opacity',
      })
      gsap.from(root.querySelector('.workspace-preview'), {
        y: 28,
        opacity: 0,
        duration: 0.65,
        delay: 0.22,
        ease: 'power3.out',
        clearProps: 'transform,opacity',
      })

      // Feature cards stagger on scroll
      const featureDeck = root.querySelector('.feature-deck')
      if (featureDeck) {
        gsap.from(featureDeck.querySelectorAll('li'), {
          y: 28,
          opacity: 0,
          duration: 0.5,
          stagger: 0.09,
          ease: 'power2.out',
          clearProps: 'opacity',
          scrollTrigger: { trigger: featureDeck, start: 'top 84%', once: true },
        })
      }

      // Circuit hub + radiating wires + nodes
      const circuit = root.querySelector('.circuit-stage')
      if (circuit) {
        const tl = gsap.timeline({
          scrollTrigger: { trigger: circuit, start: 'top 82%', once: true },
        })
        tl.from(circuit.querySelector('.circuit-hub'), {
          scale: 0.72,
          opacity: 0,
          duration: 0.45,
          ease: 'back.out(1.6)',
          clearProps: 'transform,opacity',
        })
        const wires = circuit.querySelectorAll('.circuit-wires path')
        wires.forEach(path => {
          const length = path.getTotalLength()
          gsap.set(path, { strokeDasharray: length, strokeDashoffset: length })
        })
        tl.to(wires, {
          strokeDashoffset: 0,
          duration: 0.55,
          stagger: 0.04,
          ease: 'power2.out',
        }, '-=0.2')
        tl.from(circuit.querySelectorAll('.circuit-node'), {
          scale: 0.85,
          opacity: 0,
          duration: 0.4,
          stagger: 0.06,
          ease: 'power2.out',
          clearProps: 'transform,opacity',
        }, '-=0.3')
      }

      // How It Works steps
      const steps = root.querySelector('.journey-steps')
      if (steps) {
        gsap.from(steps.querySelectorAll('li'), {
          x: 20,
          opacity: 0,
          duration: 0.45,
          stagger: 0.08,
          ease: 'power2.out',
          clearProps: 'transform,opacity',
          scrollTrigger: { trigger: steps, start: 'top 84%', once: true },
        })
      }

      // Closing pixel wave cascade
      const wave = root.querySelector('.closing-wave')
      if (wave) {
        gsap.from(wave.querySelectorAll('rect'), {
          scale: 0,
          transformOrigin: 'center center',
          opacity: 0,
          duration: 0.35,
          stagger: { amount: 0.55, from: 'random' },
          ease: 'power2.out',
          clearProps: 'transform,opacity',
          scrollTrigger: { trigger: wave, start: 'top 88%', once: true },
        })
      }
    })
    return () => media.revert()
  }, [rootRef])
}
