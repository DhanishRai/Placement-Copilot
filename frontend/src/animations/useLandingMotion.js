import { useLayoutEffect } from 'react'
import gsap from 'gsap'
import { ScrollTrigger } from 'gsap/ScrollTrigger'

gsap.registerPlugin(ScrollTrigger)

export function useLandingMotion(ref) {
  useLayoutEffect(() => {
    const page = ref.current
    const media = gsap.matchMedia(page)
    media.add('(prefers-reduced-motion: no-preference)', () => {
      const find = selector => page.querySelector(selector)
      const all = selector => Array.from(page.querySelectorAll(selector))
      function entrance(trigger) {
        return gsap.timeline({
          defaults: { duration: .55, ease: 'power2.out' },
          scrollTrigger: { trigger, start: 'top 96%', once: true },
        })
      }
      entrance(find('.hero-copy'))
        .from(all('#career-heading > :not(br)'), { opacity: 0, y: 18, stagger: .085 })
        .from(find('.hero-actions'), { opacity: 0, y: 9 }, .28)

      entrance(find('#direction-heading')).from(find('#direction-heading'), { opacity: 0, y: 18 })
      entrance(find('.platform-story'))
        .from(find('.portfolio-art'), { opacity: 0, y: 12 })
        .from(find('.platform-copy'), { opacity: 0, y: 14 }, .12)

      all('.feature-poster').forEach((card, i) => {
        entrance(card).from(card, { y: 16, opacity: 0 }, i * .075)
      })

      all('.process-list li').forEach((card, i) => {
        entrance(card).from(card, { y: 13, opacity: 0 }, i * .055)
          .from(card.querySelector('.process-top span'), { scale: .86, rotation: -5, transformOrigin: 'left center', ease: 'back.out(1.3)' }, i * .055 + .08)
      })
      entrance(find('.report-metrics'))
        .from(all('.report-metrics dd'), { opacity: 0, y: 7, stagger: .08 })
        .from(find('.match-track span'), { scaleX: 0, transformOrigin: 'left center', duration: .8 }, .06)
      entrance(find('.sample-timeline')).from(all('.sample-timeline li'), { opacity: 0, y: 6, stagger: .12 })

      // Font swaps, responsive reflow and accordion changes can move later triggers.
      let refreshTimer
      const observer = new ResizeObserver(() => {
        clearTimeout(refreshTimer)
        refreshTimer = setTimeout(() => ScrollTrigger.refresh(), 100)
      })
      observer.observe(page)
      return () => {
        observer.disconnect()
        clearTimeout(refreshTimer)
      }
    })
    return () => media.revert()
  }, [ref])
}
