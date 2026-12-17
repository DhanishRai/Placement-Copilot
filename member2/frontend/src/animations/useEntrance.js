import { useLayoutEffect } from 'react'
import gsap from 'gsap'
import { ScrollTrigger } from 'gsap/ScrollTrigger'

gsap.registerPlugin(ScrollTrigger)

export function useEntrance(ref) {
  useLayoutEffect(() => {
    const media = gsap.matchMedia()
    media.add('(prefers-reduced-motion: no-preference)', () => {
      const target = ref.current
      const duration = parseFloat(getComputedStyle(target).getPropertyValue('--motion-enter')) / 1000
      gsap.from(target.querySelector('.pilot'), {
        y: 14, rotation: -2, duration, ease: 'power2.out',
        scrollTrigger: { trigger: target, start: 'top 95%', once: true },
      })
    })
    return () => media.revert()
  }, [ref])
}
