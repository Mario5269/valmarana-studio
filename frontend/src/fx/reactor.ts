// What every effect reads: the music's level now, what the studio is doing, and one shared animation loop.
import { reactive, watch } from 'vue'
import { getSharedAudioCtx } from '../composables/audioPlayback'

export type FxLevel = 'full' | 'lite' | 'off'
export type FxMode = 'idle' | 'play' | 'work'

const KEY = 'valmarana.effects.v1'
function savedLevel(): FxLevel {
  try {
    const saved = localStorage.getItem(KEY)
    if (saved === 'full' || saved === 'lite' || saved === 'off') return saved
  } catch { /* storage blocked: the default */ }
  return matchMedia('(prefers-reduced-motion: reduce)').matches ? 'off' : 'full'
}

export const fx = reactive({ level: savedLevel(), mode: 'idle' as FxMode })
watch(() => fx.level, (level) => {
  document.documentElement.dataset.fx = level
  try { localStorage.setItem(KEY, level) } catch { /* kept for this session */ }
}, { immediate: true })

const BINS = 96
/** Plain values on purpose: they change on every frame and must not wake Vue. */
export const signal = {
  bass: 0, mid: 0, high: 0,
  /** 1 on a beat, then it fades. */
  beat: 0,
  spectrum: new Float32Array(BINS),
  /** A song just landed: 1, then it fades. */
  burst: 0,
  reveal: 1,
  focusX: 0.5, focusY: 0.5,
  pointerX: 0, pointerY: 0,
}

// ---- the music ----
let analyser: AnalyserNode | null = null
let raw = new Uint8Array(0)
let average = 0
const wired = new WeakSet<HTMLAudioElement>()
/** Routes the player through an analyser. Called from a click, so the audio context may start. */
export function listen(audio: HTMLAudioElement): void {
  const context = getSharedAudioCtx()
  void context.resume()
  if (wired.has(audio)) return
  wired.add(audio)
  analyser = context.createAnalyser()
  analyser.fftSize = 2048
  analyser.smoothingTimeConstant = 0.72
  context.createMediaElementSource(audio).connect(analyser)
  analyser.connect(context.destination)
  raw = new Uint8Array(analyser.frequencyBinCount)
}

const toward = (from: number, to: number, rate: number, dt: number) => from + (to - from) * (1 - Math.exp(-rate * dt))
function measure(now: number, dt: number) {
  const s = signal.spectrum
  if (fx.mode === 'play' && analyser) {
    analyser.getByteFrequencyData(raw)
    // Bands of equal musical width, 40 Hz to 15 kHz.
    const hz = analyser.context.sampleRate / analyser.fftSize
    for (let i = 0; i < BINS; i++) {
      const from = Math.floor((40 * 375 ** (i / BINS)) / hz)
      const to = Math.max(from + 1, Math.floor((40 * 375 ** ((i + 1) / BINS)) / hz))
      let peak = 0
      for (let b = from; b < to; b++) peak = Math.max(peak, raw[b] ?? 0)
      const value = Math.max(0, peak / 255 - 0.12) / 0.88
      s[i] = toward(s[i], value * value, value * value > s[i] ? 38 : 11, dt)
    }
  } else {
    const work = fx.mode === 'work'
    for (let i = 0; i < BINS; i++) {
      const wave = work
        ? 0.10 + 0.30 * Math.max(0, Math.sin(i * 0.262 - now * 3.1)) ** 6
        : 0.05 + 0.05 * (1 + Math.sin(i * 0.196 + now * 0.7)) * (1 + Math.sin(i * 0.065 - now * 0.4)) * 0.5
      s[i] = toward(s[i], wave, 5, dt)
    }
  }
  const mean = (a: number, b: number) => { let sum = 0; for (let i = a; i < b; i++) sum += s[i]; return sum / (b - a) }
  signal.bass = mean(0, 18)
  signal.mid = mean(18, 62)
  signal.high = mean(62, BINS)
  average = toward(average, signal.bass, 1.6, dt)
  signal.beat = fx.mode === 'play' && signal.bass > 0.16 && signal.bass > average * 1.28 && signal.beat < 0.35 ? 1 : toward(signal.beat, 0, 5, dt)
  signal.burst = signal.burst > 0.002 ? signal.burst - dt * 0.55 * signal.burst - dt * 0.04 : 0
}
export function celebrate(): void {
  signal.burst = 1
}

// ---- the loop ----
type Frame = (now: number, dt: number) => void
const frames = new Set<Frame>()
let running = 0
let last = 0
/** While a song is being made the graphics card belongs to the engine, so the effects slow down. */
function pace(): number {
  if (fx.mode === 'work') return 1 / 24
  return fx.level === 'lite' ? 1 / 30 : 0
}
function loop(ms: number) {
  running = requestAnimationFrame(loop)
  const now = ms / 1000
  if (now - last < pace() - 0.002) return
  const dt = Math.min(0.1, now - last)
  last = now
  if (fx.level === 'off') return
  measure(now, dt)
  for (const frame of frames) frame(now, dt)
}
export function onFrame(frame: Frame): () => void {
  frames.add(frame)
  if (!running) running = requestAnimationFrame(loop)
  // With the effects off there is still one picture to draw.
  frame(1, 0.016)
  return () => {
    frames.delete(frame)
    if (!frames.size) {
      cancelAnimationFrame(running)
      running = 0
    }
  }
}
export function onLevelChange(run: () => void): () => void {
  return watch(() => fx.level, run)
}

addEventListener('pointermove', (e) => {
  signal.pointerX = (e.clientX / innerWidth) * 2 - 1
  signal.pointerY = (e.clientY / innerHeight) * 2 - 1
}, { passive: true })
