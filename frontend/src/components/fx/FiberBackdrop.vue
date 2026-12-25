<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref } from 'vue'
import { createFibers } from '../../fx/fibers'
import type { Fibers } from '../../fx/fibers'
import { fx, onFrame, onLevelChange, signal } from '../../fx/reactor'

const props = defineProps<{ quiet?: boolean }>()
const canvas = ref<HTMLCanvasElement | null>(null)
let fibers: Fibers | null = null
const stops: (() => void)[] = []
const state = { x: 0.5, y: 0.5, px: 0, py: 0, phase: 0, bass: 0, high: 0, brightness: 1, reveal: 1, burst: 0, outwards: true }

function draw(now: number, dt: number) {
  if (!fibers || !canvas.value) return
  const ease = 1 - Math.exp(-4 * dt)
  const targetX = props.quiet ? 0.5 : signal.focusX
  const targetY = props.quiet ? -0.1 : signal.focusY
  state.x += (targetX - state.x) * (dt ? ease : 1)
  state.y += (targetY - state.y) * (dt ? ease : 1)
  state.px += (signal.pointerX - state.px) * ease * 0.6
  state.py += (signal.pointerY - state.py) * ease * 0.6
  const work = fx.mode === 'work'
  state.outwards = !work
  state.phase += dt * (work ? -0.55 : fx.mode === 'play' ? 0.22 + signal.bass * 1.1 : 0.12)
  state.bass = fx.mode === 'idle' ? 0.06 : Math.min(1, signal.bass * 1.1 + signal.beat * 0.25)
  state.high = fx.mode === 'play' ? signal.high : 0.1
  state.brightness = props.quiet ? 0.42 : 1
  state.reveal = signal.reveal
  state.burst = signal.burst > 0 ? 1 - signal.burst : 0
  fibers.resize(Math.min(fx.level === 'full' ? 0.85 : 0.5, 1500 / Math.max(1, canvas.value.clientWidth)))
  fibers.draw(now, state)
}
onMounted(() => {
  if (!canvas.value) return
  state.x = signal.focusX
  state.y = signal.focusY
  fibers = createFibers(canvas.value)
  const still = () => requestAnimationFrame(() => draw(4, 0))
  addEventListener('resize', still)
  stops.push(onFrame(draw), onLevelChange(still), () => removeEventListener('resize', still))
  setTimeout(still, 400)
})
onBeforeUnmount(() => {
  stops.forEach((stop) => stop())
  fibers?.destroy()
})
</script>

<template><canvas ref="canvas" class="fibers" aria-hidden="true"></canvas></template>

<style scoped>
.fibers { position: fixed; inset: 0; z-index: -1; width: 100%; height: 100%; background: #05030f; pointer-events: none; }
</style>
