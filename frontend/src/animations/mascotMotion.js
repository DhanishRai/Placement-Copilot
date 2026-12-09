import gsap from 'gsap'

const part = (art, name) => art.querySelector(`[data-part="${name}"]`)

// Rotate in the drawing's local coordinates. A forearm's first path begins
// precisely at its elbow; hand-held props inherit the same transformation.
function swing(timeline, art, name, angle, duration, at, pivot, repeats = 1) {
  const node = part(art, name)
  if (!pivot) {
    const { x, y } = node.querySelector('path').getPointAtLength(0)
    pivot = `${x} ${y}`
  }
  timeline.fromTo(node, { attr: { transform: `rotate(0 ${pivot})` } }, {
    attr: { transform: `rotate(${angle} ${pivot})` }, duration,
    ease: 'sine.inOut', repeat: repeats, yoyo: true, immediateRender: false,
  }, at)
}

export function heroPose(art) {
  const tl = gsap.timeline({ paused: true, repeat: 1, repeatDelay: .8 })
  const body = part(art, 'body')
  tl.set(body, { svgOrigin: '247 323' }, 0)
    .to(body, { scaleX: 1.025, scaleY: .96, y: 4, duration: .24, ease: 'sine.in' })
    .to(body, { scaleX: .985, scaleY: 1.018, y: -14, duration: .38, ease: 'power2.out' })
    .to(body, { scaleX: 1.018, scaleY: .98, y: 2, duration: .38, ease: 'sine.in' })
    .to(body, { scaleX: 1, scaleY: 1, y: 0, duration: .25 })
  swing(tl, art, 'right-arm', 5, .47, .12)
  swing(tl, art, 'right-forearm', -12, .22, .24, undefined, 3)
  swing(tl, art, 'left-arm', 5, .52, .12)
  swing(tl, art, 'left-leg', 12, .42, .22)
  swing(tl, art, 'right-leg', -10, .43, .19)
  swing(tl, art, 'graduation-cap', -2.5, .4, .28, '0 -76')
  swing(tl, art, 'tassel', 10, .32, .37, '79 -97')
  tl.to(part(art,'doodles').children, { y: -4, x: 2, duration: .66, stagger: .09, repeat: 1, yoyo: true, ease: 'sine.inOut' }, 0)
  return tl
}

export function puzzledPose(art) {
  const tl = gsap.timeline({ paused: true, repeat: 1, repeatDelay: .7 })
  swing(tl, art, 'face-rig', -3, .68, 0, '0 32')
  swing(tl, art, 'right-forearm', 5, .19, .32, undefined, 3)
  return tl
}

export function inspectPose(art) {
  const tl = gsap.timeline({ paused: true, repeat: 1, repeatDelay: .45 })
  swing(tl, art, 'left-forearm', 7, .72, 0)
  swing(tl, art, 'face-rig', -2, .73, .08, '0 20')
  return tl
}

export function marketPose(art) {
  const tl = gsap.timeline({ paused: true })
  tl.from(part(art,'bars').children, { scaleY: .04, transformOrigin: '50% 100%', duration: .56, stagger: .12, ease: 'power2.out' })
  swing(tl, art, 'right-forearm', -7, .48, .1)
  return tl
}

export function walkPose(art) {
  const tl = gsap.timeline({ paused: true, repeat: 2 })
  swing(tl, art, 'left-leg', -13, .36, 0)
  swing(tl, art, 'right-leg', 12, .36, 0)
  swing(tl, art, 'left-arm', -3, .36, 0)
  swing(tl, art, 'right-arm', 3, .36, 0)
  tl.to(part(art,'body'), { y: -3, duration: .36, repeat: 1, yoyo: true, ease: 'sine.inOut' }, 0)
  return tl
}

export function portfolioPose(art) {
  const tl = gsap.timeline({ paused: true })
  swing(tl, art, 'face-rig', 3, .8, 0, '0 26')
  swing(tl, art, 'left-forearm', -3, .7, .12)
  return tl
}

export function peekPose(art) {
  const tl = gsap.timeline({ paused: true })
  tl.from(part(art,'face-rig'), { y: 155, duration: .75, ease: 'power3.out' })
    .from([part(art,'left-arm'), part(art,'right-arm')], { y: 50, opacity: 0, duration: .46, stagger: .09, ease: 'power2.out' }, .19)
  swing(tl, art, 'right-forearm', -9, .28, .84, undefined, 3)
  tl.to(part(art,'mouth'), { scaleY: 1.12, transformOrigin: '50% 5%', duration: .35, repeat: 1, yoyo: true }, .94)
  return tl
}
