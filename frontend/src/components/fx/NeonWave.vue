<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { fetchAndComputePeaks } from '../../composables/audioPlayback'
import { formatClock } from '../../composables/formatCreated'

const props = defineProps<{ src: string; time: number; length: number }>()
const emit = defineEmits<{ seek: [seconds: number] }>()
const canvas = ref<HTMLCanvasElement | null>(null)
const hover = ref<number | null>(null)
let peaks: number[] = []

function draw() {
  const el = canvas.value
  const g = el?.getContext('2d')
  if (!el || !g || !el.clientWidth) return
  const scale = Math.min(devicePixelRatio || 1, 2)
  const width = el.clientWidth
  const height = el.clientHeight
  el.width = width * scale
  el.height = height * scale
  g.scale(scale, scale)
  const count = Math.max(24, Math.floor(width / 5))
  const at = props.length ? props.time / props.length : 0
  const lit = g.createLinearGradient(0, 0, width, 0)
  lit.addColorStop(0, '#12e7ff')
  lit.addColorStop(0.5, '#8a5bff')
  lit.addColorStop(1, '#ff2fc4')
  for (let i = 0; i < count; i++) {
    const x = (i / count) * width
    const value = peaks.length ? peaks[Math.min(peaks.length - 1, Math.floor((i / count) * peaks.length))] : 0.08
    const h = Math.max(2, value * height * 0.92)
    const played = i / count <= at
    const pointed = hover.value != null && i / count <= hover.value && !played
    g.fillStyle = played ? lit : pointed ? 'rgba(190,170,255,.55)' : 'rgba(150,130,255,.28)'
    if (played) {
      g.globalAlpha = 0.18
      g.fillRect(x - 1.5, (height - h) / 2 - 2, 6, h + 4)
      g.globalAlpha = 1
    }
    g.beginPath()
    g.roundRect(x, (height - h) / 2, 3, h, 1.5)
    g.fill()
  }
}
async function load() {
  peaks = []
  draw()
  const src = props.src
  if (!src) return
  try {
    const next = await fetchAndComputePeaks(src, 220, true)
    if (src === props.src) peaks = next
  } catch { /* the plain line stays, and it still seeks */ }
  draw()
}
const ratio = (e: PointerEvent) => {
  const box = canvas.value!.getBoundingClientRect()
  return Math.min(1, Math.max(0, (e.clientX - box.left) / box.width))
}
function press(e: PointerEvent) {
  ;(e.target as HTMLElement).setPointerCapture(e.pointerId)
  emit('seek', ratio(e) * props.length)
}
function move(e: PointerEvent) {
  hover.value = ratio(e)
  if (e.buttons & 1) emit('seek', hover.value * props.length)
  draw()
}
function key(e: KeyboardEvent) {
  const step = { ArrowLeft: -5, ArrowRight: 5, PageDown: -20, PageUp: 20 }[e.key]
  if (!step) return
  e.preventDefault()
  emit('seek', Math.min(props.length, Math.max(0, props.time + step)))
}
let observer: ResizeObserver | null = null
onMounted(() => {
  observer = new ResizeObserver(draw)
  if (canvas.value) observer.observe(canvas.value)
  void load()
})
onBeforeUnmount(() => observer?.disconnect())
watch(() => props.src, load)
watch(() => [props.time, props.length], draw)
</script>

<template>
  <canvas
    ref="canvas" class="wave" role="slider" tabindex="0" aria-label="Posizione nel brano" aria-valuemin="0"
    :aria-valuemax="Math.round(length)" :aria-valuenow="Math.round(time)" :aria-valuetext="formatClock(time)"
    @pointerdown="press" @pointermove="move" @pointerleave="hover = null; draw()" @keydown="key"
  ></canvas>
</template>

<style scoped>
.wave { display: block; width: 100%; height: 100%; cursor: pointer; touch-action: none; }
</style>
