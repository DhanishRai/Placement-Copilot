import { useEffect, useRef } from 'react'

const LOOKAHEAD = 5

export default function AnimatedMascot({ frames, fps, width, height, alt }) {
  const canvasRef = useRef(null)

  useEffect(() => {
    const canvas = canvasRef.current
    const ctx = canvas.getContext('2d')
    if (!ctx || !window.createImageBitmap) return

    const controller = new AbortController()
    const motion = matchMedia('(prefers-reduced-motion: reduce)')
    const blobs = new Array(frames.length)
    const decoded = new Map()
    const pending = new Set()
    let wanted = new Set()
    let intersecting = false
    let loading = false
    let ready = false
    let failed = false
    let callback = 0
    let previousTime = null
    let elapsed = 0
    let shown = -1

    const active = () => intersecting && !document.hidden && !motion.matches &&
      !controller.signal.aborted && !failed
    const frameAt = () => Math.floor(elapsed * fps / 1000) % frames.length

    function stop() {
      cancelAnimationFrame(callback)
      callback = 0
      previousTime = null
    }

    function showPoster() {
      delete canvas.dataset.playing
      shown = -1
    }

    function fail() {
      if (controller.signal.aborted) return
      failed = true
      stop()
      showPoster()
      controller.abort()
      for (const bitmap of decoded.values()) bitmap.close()
      decoded.clear()
      blobs.fill(null)
    }

    function schedule() {
      if (active() && !callback) callback = requestAnimationFrame(tick)
    }

    function prepareWindow(first) {
      // Keep compressed frames for the loop, and only a few decoded RGBA surfaces.
      wanted = new Set(Array.from({ length: Math.min(LOOKAHEAD, frames.length) },
        (_, offset) => (first + offset) % frames.length))
      for (const [index, bitmap] of decoded) {
        if (!wanted.has(index)) {
          bitmap.close()
          decoded.delete(index)
        }
      }
      for (const index of wanted) {
        if (decoded.has(index) || pending.has(index)) continue
        pending.add(index)
        createImageBitmap(blobs[index]).then(bitmap => {
          pending.delete(index)
          if (controller.signal.aborted || !wanted.has(index)) bitmap.close()
          else decoded.set(index, bitmap)
          if (decoded.size === wanted.size) schedule()
        }).catch(fail)
      }
      if (decoded.size === wanted.size) schedule()
    }

    function tick(now) {
      callback = 0
      if (!active()) return
      if (previousTime !== null) elapsed += now - previousTime
      previousTime = now
      const index = frameAt()
      if (index !== shown) {
        const bitmap = decoded.get(index)
        if (bitmap) {
          ctx.clearRect(0, 0, width, height)
          ctx.drawImage(bitmap, 0, 0)
          if (shown < 0) canvas.dataset.playing = ''
          shown = index
        }
        prepareWindow(index)
      }
      schedule()
    }

    async function preload() {
      loading = true
      let next = 0
      async function worker() {
        while (!controller.signal.aborted && next < frames.length) {
          const index = next++
          const response = await fetch(frames[index], { signal: controller.signal, cache: 'force-cache' })
          if (!response.ok) throw new Error('Frame unavailable')
          blobs[index] = await response.blob()
        }
      }
      try {
        await Promise.all(Array.from({ length: 4 }, worker))
        ready = true
        if (active()) prepareWindow(frameAt())
      } catch {
        fail()
      }
    }

    function sync() {
      if (!active()) {
        stop()
        if (motion.matches) { elapsed = 0; showPoster() }
      } else if (ready) prepareWindow(frameAt())
      else if (!loading) preload()
    }
    const observer = new IntersectionObserver(([entry]) => {
      intersecting = entry.isIntersecting
      sync()
    })
    observer.observe(canvas)
    document.addEventListener('visibilitychange', sync)
    motion.addEventListener('change', sync)
    return () => {
      stop()
      controller.abort()
      observer.disconnect()
      motion.removeEventListener('change', sync)
      document.removeEventListener('visibilitychange', sync)
      for (const bitmap of decoded.values()) bitmap.close()
      showPoster()
    }
  }, [frames, fps, width, height])

  return <>
    <canvas ref={canvasRef} className="hero-mascot-media" width={width} height={height} aria-hidden="true"/>
    <img className="hero-mascot-media" src={frames[0]} width={width} height={height}
      fetchPriority="high" alt={alt}/>
  </>
}
