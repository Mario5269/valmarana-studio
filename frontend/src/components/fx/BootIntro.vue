<script setup lang="ts">
// The opening, once per launch: the strands light up from the edges in, the sign flickers on, the studio appears.
// Any key or click skips it.
import { onBeforeUnmount, onMounted, ref } from 'vue'
import { fx, onFrame, signal } from '../../fx/reactor'

const emit = defineEmits<{ done: [] }>()
const leaving = ref(false)
const NAME = [...'Valmarana']
let stop = () => {}
let start = 0
let ended = false
let timer: ReturnType<typeof setTimeout> | undefined

function end() {
  if (ended) return
  ended = true
  signal.reveal = 1
  signal.burst = 1
  leaving.value = true
  emit('done')
  timer = setTimeout(() => stop(), 100)
}
onMounted(() => {
  signal.reveal = 0
  stop = onFrame((now) => {
    if (ended || now < 2) return
    start ||= now
    const t = Math.min(1, (now - start) / 2.3)
    signal.reveal = 1 - (1 - t) ** 3
  })
  timer = setTimeout(end, fx.level === 'off' ? 0 : 3500)
  addEventListener('keydown', end)
})
onBeforeUnmount(() => {
  stop()
  clearTimeout(timer)
  removeEventListener('keydown', end)
  signal.reveal = 1
})
</script>

<template>
  <div class="boot" :class="{ leaving }" @click="end">
    <svg viewBox="0 0 200 180" aria-hidden="true">
      <g fill="none" stroke-linecap="round" stroke-linejoin="round">
        <path class="glow" d="M34 26 L100 156 L166 26" /><path class="tube" d="M34 26 L100 156 L166 26" />
        <path class="glow in" d="M68 26 L100 90 L132 26" /><path class="tube in" d="M68 26 L100 90 L132 26" />
      </g>
    </svg>
    <p class="name" aria-label="Valmarana Studio"><span v-for="(letter, i) in NAME" :key="i" aria-hidden="true" :style="{ '--i': i }">{{ letter }}</span></p>
    <p class="by">Un progetto di Luise Mario</p>
  </div>
</template>

<style scoped>
.boot { position: fixed; inset: 0; z-index: 100; display: grid; place-content: center; justify-items: center; cursor: pointer; transition: opacity .7s ease, transform .9s cubic-bezier(.2,.8,.2,1); }
.boot.leaving { opacity: 0; transform: scale(1.35); pointer-events: none; }
svg { width: min(30vw, 17rem); overflow: visible; }
path { stroke-dasharray: 320; stroke-dashoffset: 320; animation: trace 1.15s .5s cubic-bezier(.6,0,.2,1) forwards; }
.tube { stroke: #eaffff; stroke-width: 5; }
.glow { stroke: #12e7ff; stroke-width: 15; filter: blur(9px); }
.in { animation-delay: .8s; }
.tube.in { stroke: #fff2fb; }
.glow.in { stroke: #ff2fc4; }
svg { animation: flicker 1.1s 1.75s steps(1) both; }
@keyframes trace { to { stroke-dashoffset: 0; } }
@keyframes flicker { 0% { opacity: 1; } 8% { opacity: .25; } 14% { opacity: 1; } 22% { opacity: .4; } 27% { opacity: 1; } 60% { opacity: .75; } 64%, 100% { opacity: 1; } }
.name { margin-top: 1.6rem; font: 700 clamp(2.2rem, 6.2vw, 5.4rem)/1 var(--font-display); letter-spacing: -.02em; color: #fff; text-shadow: 0 0 .12em #fff8, 0 0 .5em #ff2fc4, 0 0 1.4em #ff2fc488; }
.name span { display: inline-block; opacity: 0; animation: light .5s calc(1.35s + var(--i) * 65ms) both; }
@keyframes light { 0% { opacity: 0; } 30% { opacity: .9; } 45% { opacity: .15; } 100% { opacity: 1; } }
.by { margin-top: 1.1rem; font-size: 1rem; color: #b9b1e6; animation: light .8s 2.4s both; }
</style>
