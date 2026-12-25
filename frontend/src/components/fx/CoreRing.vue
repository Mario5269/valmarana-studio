<script setup lang="ts">
// The core of the stage: the spectrum around a disc. The arc is the position in the song, or how far the making is.
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { fx, onFrame, signal } from '../../fx/reactor'

const props = defineProps<{ progress: number }>()
const canvas = ref<HTMLCanvasElement | null>(null)
const tilt = ref<HTMLElement | null>(null)
const TAU = Math.PI * 2
let shown = 0
let turn = 0
interface Spark { a: number; r: number; v: number; life: number; hue: number; size: number }
const sparks: Spark[] = []

const STOPS = [[18, 231, 255], [123, 77, 255], [255, 47, 196], [123, 77, 255], [18, 231, 255]]
function colour(t: number, alpha: number): string {
  const x = (((t % 1) + 1) % 1) * (STOPS.length - 1)
  const i = Math.floor(x)
  const f = x - i
  const mix = (k: number) => Math.round(STOPS[i][k] + (STOPS[i + 1][k] - STOPS[i][k]) * f)
  return `rgba(${mix(0)},${mix(1)},${mix(2)},${alpha})`
}

function draw(now: number, dt: number) {
  const el = canvas.value
  const g = el?.getContext('2d')
  if (!el || !g || !el.clientWidth) return
  const scale = Math.min(devicePixelRatio || 1, 1.6)
  const n = Math.round(el.clientWidth * scale)
  if (el.width !== n) el.width = el.height = n
  g.setTransform(n / 2, 0, 0, n / 2, n / 2, n / 2) // the unit is the half side
  g.globalCompositeOperation = 'source-over'
  g.clearRect(-1, -1, 2, 2)
  g.globalCompositeOperation = 'lighter'
  g.lineCap = 'round'
  const work = fx.mode === 'work'
  turn += dt * (work ? 0.35 : 0.05 + signal.mid * 0.3)
  shown += (props.progress - shown) * (1 - Math.exp(-6 * dt))
  const pump = 1 + signal.beat * 0.035 + signal.bass * 0.05

  // spectrum, mirrored so the two halves meet at the top and at the bottom
  const inner = 0.585 * pump
  const count = signal.spectrum.length
  for (let i = 0; i < count; i++) {
    const value = signal.spectrum[i]
    const length = 0.012 + value * 0.34
    for (const side of [1, -1]) {
      const a = Math.PI / 2 + side * ((i + 0.5) / count) * Math.PI
      const cos = Math.cos(a)
      const sin = Math.sin(a)
      const line = (width: number, alpha: number) => {
        g.strokeStyle = colour((i / count) * 0.55 + Math.sin(now * 0.21) * 0.06, alpha)
        g.lineWidth = width
        g.beginPath()
        g.moveTo(cos * inner, sin * inner)
        g.lineTo(cos * (inner + length), sin * (inner + length))
        g.stroke()
      }
      if (fx.level === 'full') line(0.034, 0.05 + value * 0.16)
      line(0.0095, 0.55 + value * 0.45)
    }
  }

  // the arc
  const radius = 0.535
  g.lineWidth = 0.006
  g.strokeStyle = 'rgba(150,130,255,.22)'
  g.beginPath()
  g.arc(0, 0, radius, 0, TAU)
  g.stroke()
  if (shown > 0.001) {
    const end = -Math.PI / 2 + TAU * Math.min(1, shown)
    for (const [width, alpha] of [[0.05, 0.10], [0.024, 0.28], [0.010, 1]]) {
      g.strokeStyle = work ? `rgba(255,240,74,${alpha})` : `rgba(18,231,255,${alpha})`
      g.lineWidth = width
      g.beginPath()
      g.arc(0, 0, radius, -Math.PI / 2, end)
      g.stroke()
    }
    g.fillStyle = '#fff'
    g.beginPath()
    g.arc(Math.cos(end) * radius, Math.sin(end) * radius, 0.014, 0, TAU)
    g.fill()
  }

  // two broken rings that turn against each other
  for (const [r, parts, gap, speed, alpha] of [[0.965, 3, 0.5, 1, 0.5], [0.925, 7, 0.28, -1.7, 0.28]]) {
    g.lineWidth = 0.006
    for (let i = 0; i < parts; i++) {
      const start = turn * speed + (i / parts) * TAU
      g.strokeStyle = colour(i / parts + now * 0.02, alpha)
      g.beginPath()
      g.arc(0, 0, r, start, start + (TAU / parts) * (1 - gap))
      g.stroke()
    }
  }

  // sparks: thrown out by the beat, drawn in while a song is made
  const born = fx.level !== 'full' || !dt ? 0 : work ? (Math.random() < dt * 60 ? 1 : 0) : signal.beat > 0.95 ? 16 : Math.random() < signal.high * dt * 160 ? 1 : 0
  for (let i = 0; i < born && sparks.length < 160; i++) {
    sparks.push({ a: Math.random() * TAU, r: work ? 1 : 0.6, v: work ? -0.42 - Math.random() * 0.3 : 0.25 + Math.random() * 0.6, life: 1, hue: Math.random(), size: 0.004 + Math.random() * 0.008 })
  }
  for (let i = sparks.length - 1; i >= 0; i--) {
    const s = sparks[i]
    s.r += s.v * dt
    s.a += dt * (work ? 1.1 : 0.15)
    s.life -= dt * (work ? 0.95 : 1.3)
    if (s.life <= 0 || s.r < 0.55 || s.r > 1) { sparks.splice(i, 1); continue }
    const x = Math.cos(s.a) * s.r
    const y = Math.sin(s.a) * s.r
    g.fillStyle = colour(s.hue, s.life * 0.25)
    g.beginPath()
    g.arc(x, y, s.size * 2.8, 0, TAU)
    g.fill()
    g.fillStyle = `rgba(255,255,255,${s.life})`
    g.beginPath()
    g.arc(x, y, s.size * 0.8, 0, TAU)
    g.fill()
  }
  if (tilt.value && fx.level === 'full') {
    tilt.value.style.transform = `rotateY(${(signal.pointerX * 7).toFixed(2)}deg) rotateX(${(-signal.pointerY * 7).toFixed(2)}deg) scale(${(1 + signal.beat * 0.012).toFixed(4)})`
  }
}

let stop = () => {}
let observer: ResizeObserver | null = null
onMounted(() => {
  stop = onFrame(draw)
  observer = new ResizeObserver(() => draw(1, 0))
  if (canvas.value) observer.observe(canvas.value)
})
watch(() => props.progress, (value) => {
  if (fx.level !== 'off') return
  shown = value
  draw(1, 0)
})
onBeforeUnmount(() => { stop(); observer?.disconnect() })
</script>

<template>
  <div class="core">
    <div ref="tilt" class="tilt">
      <canvas ref="canvas" aria-hidden="true"></canvas>
      <div class="disc"><slot /></div>
    </div>
  </div>
</template>

<style scoped>
.core { aspect-ratio: 1; perspective: 60rem; }
.tilt { position: relative; width: 100%; height: 100%; transform-style: preserve-3d; will-change: transform; }
canvas { position: absolute; inset: 0; width: 100%; height: 100%; }
.disc { position: absolute; inset: 25.5%; border-radius: 50%; overflow: hidden; transform: translateZ(1.6rem); background: #0a0620; box-shadow: 0 0 3rem rgb(18 231 255 / .28), 0 0 7rem rgb(255 47 196 / .22); }
</style>
