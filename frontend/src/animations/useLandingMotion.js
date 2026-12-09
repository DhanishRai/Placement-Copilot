import { useLayoutEffect } from 'react'
import gsap from 'gsap'
import { ScrollTrigger } from 'gsap/ScrollTrigger'
import { heroPose, inspectPose, marketPose, peekPose, portfolioPose, puzzledPose, walkPose } from './mascotMotion'

gsap.registerPlugin(ScrollTrigger)

export function useLandingMotion(ref) {
  useLayoutEffect(() => {
    const page = ref.current
    const media = gsap.matchMedia(page)
    media.add('(prefers-reduced-motion: no-preference)', () => {
      const find = selector => page.querySelector(selector)
      const all = selector => Array.from(page.querySelectorAll(selector))
      const performances = []
      function perform(selector, makeTimeline) {
        const art = find(selector)
        const timeline = makeTimeline(art)
        const trigger = ScrollTrigger.create({
          trigger: art, start: 'top bottom', end: 'bottom top',
          onToggle: self => timeline.paused(!self.isActive || document.hidden),
        })
        timeline.paused(!trigger.isActive || document.hidden)
        performances.push({ timeline, trigger })
      }
      function entrance(trigger) {
        return gsap.timeline({
          defaults: { duration: .55, ease: 'power2.out' },
          scrollTrigger: { trigger, start: 'top 96%', once: true },
        })
      }
      entrance(find('.hero-copy'))
        .from(all('#career-heading > :not(br)'), { opacity: 0, y: 18, stagger: .085 })
        .from(find('.hero-actions'), { opacity: 0, y: 9 }, .28)
      perform('.hero-art .pilot', heroPose)

      entrance(find('#direction-heading')).from(find('#direction-heading'), { opacity: 0, y: 18 })
      entrance(find('.puzzled-mascot')).from(all('.puzzled-mascot [data-part="doodles"] > g'), { y: 6, opacity: 0, stagger: .17 })
      perform('.puzzled-mascot', puzzledPose)
      entrance(find('.platform-story'))
        .from(find('.portfolio-art'), { opacity: 0, y: 12 })
        .from(find('.platform-copy'), { opacity: 0, y: 14 }, .12)
      perform('.portfolio-art', portfolioPose)

      all('.feature-poster').forEach((card, i) => {
        entrance(card).from(card, { y: 16, opacity: 0 }, i * .075)
      })
      perform('.poster-analyzing .poster-stage > svg', inspectPose)
      perform('.poster-market .poster-stage > svg', marketPose)
      perform('.poster-roadmap .poster-stage > svg', walkPose)

      all('.process-list li').forEach((card, i) => {
        entrance(card).from(card, { y: 13, opacity: 0 }, i * .055)
          .from(card.querySelector('.process-top span'), { scale: .86, rotation: -5, transformOrigin: 'left center', ease: 'back.out(1.3)' }, i * .055 + .08)
      })
      entrance(find('.report-metrics'))
        .from(all('.report-metrics dd'), { opacity: 0, y: 7, stagger: .08 })
        .from(find('.match-track span'), { scaleX: 0, transformOrigin: 'left center', duration: .8 }, .06)
      entrance(find('.sample-timeline')).from(all('.sample-timeline li'), { opacity: 0, y: 6, stagger: .12 })
      perform('.footer-peek', peekPose)

      function syncVisibility() {
        performances.forEach(({ timeline, trigger }) => timeline.paused(document.hidden || !trigger.isActive))
      }
      document.addEventListener('visibilitychange', syncVisibility)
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
        document.removeEventListener('visibilitychange', syncVisibility)
      }
    })
    media.add('(min-width: 60rem) and (pointer: fine) and (prefers-reduced-motion: no-preference)', () => {
      const art = page.querySelector('.portfolio-art > g')
      gsap.fromTo(art, { y: 4 }, { y: -4, ease: 'none',
        scrollTrigger: { trigger: art.closest('.platform-story'), start: 'top bottom', end: 'bottom top', scrub: true },
      })
    })
    return () => media.revert()
  }, [ref])
}
