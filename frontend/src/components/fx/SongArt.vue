<script setup lang="ts">
// A song's cover, drawn from the song itself: a harmonograph figure whose shape comes from the key and tempo (two
// notes a fifth apart draw a 3:2 figure) and whose colours and small differences come from the take.
import { onMounted, ref, watch } from 'vue'

const props = defineProps<{ seed: number; bpm?: number | null; songKey?: string; size?: number }>()
const canvas = ref<HTMLCanvasElement | null>(null)

const PAIRS = [['#12e7ff', '#ff2fc4'], ['#ff2fc4', '#7b4dff'], ['#7b4dff', '#12e7ff'], ['#fff04a', '#ff2fc4'], ['#2bffb0', '#4d7bff'], ['#ff6a3d', '#c43dff']]
const RATIOS: [number, number][] = [[2, 3], [3, 4], [3, 5], [4, 5], [5, 6], [1, 2], [5, 8], [2, 5]]
function draw() {
  const el = canvas.value
  const g = el?.getContext('2d')
  if (!el || !g) return
  const n = (props.size ?? 80) * 2
  el.width = el.height = n
  let seed = (props.seed * 2654435761) >>> 0 || 1
  const random = () => { seed ^= seed << 13; seed >>>= 0; seed ^= seed >>> 17; seed ^= seed << 5; seed >>>= 0; return seed / 4294967296 }
  for (let i = 0; i < 5; i++) random()
  const keys = 'CDEFGAB'.indexOf((props.songKey ?? '').charAt(0).toUpperCase())
  const [a, b] = RATIOS[keys >= 0 ? keys : Math.floor(random() * RATIOS.length)]
  const [from, to] = PAIRS[Math.floor(random() * PAIRS.length)]
  const back = g.createRadialGradient(n * (0.3 + random() * 0.4), n * (0.3 + random() * 0.4), 0, n / 2, n / 2, n * 0.8)
  back.addColorStop(0, `${to}66`)
  back.addColorStop(0.55, '#150a33')
  back.addColorStop(1, '#07041a')
  g.fillStyle = back
  g.fillRect(0, 0, n, n)
  g.globalCompositeOperation = 'lighter'
  const line = g.createLinearGradient(0, 0, n, n)
  line.addColorStop(0, from)
  line.addColorStop(1, to)
  g.strokeStyle = line
  const phase = random() * Math.PI
  const phase2 = random() * Math.PI
  const detune = 0.004 + random() * 0.012
  // Busy figures (5:8) get fewer turns, or the strands close up into a solid block.
  const turns = Math.round((((props.bpm || 100) / 100) * 9 + 5) * Math.min(1, 6 / (a + b)))
  const path = new Path2D()
  const steps = turns * 240
  for (let i = 0; i <= steps; i++) {
    const t = (i / 240) * Math.PI * 2
    const fade = 1 - (i / steps) * 0.72
    const x = n / 2 + n * 0.42 * fade * Math.sin(a * t * (1 + detune) + phase)
    const y = n / 2 + n * 0.42 * fade * Math.sin(b * t + phase2)
    if (i) path.lineTo(x, y); else path.moveTo(x, y)
  }
  for (const [width, alpha] of [[n * 0.03, 0.05], [n * 0.012, 0.16], [n * 0.0045, 0.85]]) {
    g.lineWidth = width
    g.globalAlpha = alpha
    g.stroke(path)
  }
}
onMounted(draw)
watch(() => [props.seed, props.bpm, props.songKey, props.size], draw)
</script>

<template><canvas ref="canvas" class="song-art" aria-hidden="true"></canvas></template>

<style scoped>
.song-art { display: block; width: 100%; height: 100%; }
</style>
