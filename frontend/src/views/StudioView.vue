<script setup lang="ts">
// "Crea": the whole path from an idea to a finished song on one screen. On the left the request (a plain description,
// or style and lyrics), on the right the songs, at the bottom the player. "Crea" starts the engine by itself.
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import * as tracksApi from '../api/tracks'
import type { SavedTrack } from '../api/tracks'
import type { GenerateMusicRequest } from '../api/aceStep'
import { chooseLyricist, getLyricist, writeSong } from '../api/lyricist'
import type { LyricistState } from '../api/lyricist'
import { useAceStepStore } from '../stores/aceStep'
import { useEnginesStore } from '../stores/engines'
import { useFeaturesStore } from '../stores/features'
import { useOrchestratorStore } from '../stores/orchestrator'
import { useYue2Store } from '../stores/yue2'
import { useSettingsStore } from '../stores/settings'
import { claimPlayback } from '../composables/audioPlayback'
import { formatClock } from '../composables/formatCreated'
import { cutAtPhrase } from '../utils/trackTitle'
import { QUALITY_PRESETS, stepsFor, titleFromLyrics } from '../utils/quality'
import type { QualityId } from '../utils/quality'
import { englishLanguageName, guessVocalLanguage, VOCAL_LANGUAGES, withLanguageTag } from '../utils/vocalLanguages'
import PlayIcon from '../components/shared/icons/PlayIcon.vue'
import PauseIcon from '../components/shared/icons/PauseIcon.vue'
import SparklesIcon from '../components/shared/icons/SparklesIcon.vue'
import TimelineIcon from '../components/shared/icons/TimelineIcon.vue'
import WaveIcon from '../components/shared/icons/WaveIcon.vue'
import MicIcon from '../components/shared/icons/MicIcon.vue'
import MixerIcon from '../components/shared/icons/MixerIcon.vue'
import PulseIcon from '../components/shared/icons/PulseIcon.vue'
import CoreRing from '../components/fx/CoreRing.vue'
import SongArt from '../components/fx/SongArt.vue'
import NeonWave from '../components/fx/NeonWave.vue'
import { celebrate, fx, listen, signal } from '../fx/reactor'
import type { FxLevel } from '../fx/reactor'
import composerImage from '../assets/brand/valmarana-composer.webp'

const ace = useAceStepStore()
const yue2 = useYue2Store()
const engines = useEnginesStore()
const features = useFeaturesStore()
const orchestrator = useOrchestratorStore()

// ---- the request ----
type Source = { kind: 'cover' | 'extend'; file: File; title: string; duration: number }
const mode = ref<'simple' | 'custom'>('simple')
const idea = ref('')
const title = ref('')
const style = ref('')
const lyrics = ref('')
const instrumental = ref(false)
const voice = ref<'' | 'female' | 'male'>('')
const language = ref('')
const quality = ref<QualityId>('high')
const engine = ref<'ace' | 'yue2'>('ace')
const minutes = ref(0)
const source = ref<Source | null>(null)
const closeness = ref(0.6)
const extendFrom = ref(0)
const extendBy = ref(60)
const busy = ref('')
const error = ref('')

const STYLES: [string, string][] = [
  ['Pop', 'modern pop'], ['Pop italiano', 'Italian pop'], ['Napoletana', 'Neapolitan song, mandolin, acoustic guitar'],
  ['Ballata', 'emotional piano ballad'], ['Rock', 'rock, electric guitars'], ['Cantautore', 'singer-songwriter, acoustic guitar'],
  ['Dance', 'dance pop, four-on-the-floor'], ['House', 'house, deep bass'], ['Afro house', 'afro house, organic percussion'],
  ['Techno', 'techno'], ['Synthwave', 'synthwave, analog synths'], ['Hip hop', 'hip hop, boom bap drums'], ['Trap', 'trap, 808 bass'],
  ['R&B', 'R&B, smooth groove'], ['Soul', 'soul, warm horns'], ['Funk', 'funk, slap bass'], ['Jazz', 'jazz, double bass, brushed drums'],
  ['Latina', 'latin pop, reggaeton groove'], ['Reggae', 'reggae'], ['Folk', 'folk, fingerpicked guitar'], ['Metal', 'metal, distorted guitars'],
  ['Orchestrale', 'cinematic orchestral, strings, brass'], ['Lo-fi', 'lo-fi hip hop'], ['Ambient', 'ambient, evolving pads'],
]
const picked = ref<string[]>([])
function toggleStyle(name: string) {
  picked.value = picked.value.includes(name) ? picked.value.filter((n) => n !== name) : [...picked.value, name]
}
const pickedTags = computed(() => STYLES.filter(([name]) => picked.value.includes(name)).map(([, tags]) => tags).join(', '))
const SECTIONS = ['[Intro]', '[Verse]', '[Pre-Chorus]', '[Chorus]', '[Bridge]', '[Instrumental Break]', '[Outro]']
const lyricsEl = ref<HTMLTextAreaElement | null>(null)
function insertSection(tag: string) {
  const el = lyricsEl.value
  const at = el?.selectionStart ?? lyrics.value.length
  const before = lyrics.value.slice(0, at)
  const block = `${before && !before.endsWith('\n') ? '\n' : ''}${before.trim() ? '\n' : ''}${tag}\n`
  lyrics.value = before + block + lyrics.value.slice(at)
  requestAnimationFrame(() => { el?.focus(); el?.setSelectionRange(at + block.length, at + block.length) })
}

const effectiveLanguage = computed(() => {
  if (language.value) return language.value
  const text = mode.value === 'custom' ? lyrics.value : idea.value
  return text.trim() ? guessVocalLanguage(text) : 'it'
})

// ---- the models ----
const parts = computed(() => engines.state?.engines.ace_step?.parts ?? [])
const isInstalled = (model: string) => model === 'acestep-v15-turbo' || parts.value.some((p) => p.id === model && p.installed)
const preset = computed(() => QUALITY_PRESETS.find((p) => p.id === quality.value)!)
const presetPart = computed(() => parts.value.find((p) => p.id === preset.value.model))
const presetReady = computed(() => isInstalled(preset.value.model))
const presetDownload = computed(() => (presetPart.value?.download?.status === 'running' ? presetPart.value.download : null))
const composer = computed(() => engines.state?.engines.ace_step?.settings?.lm_model?.replace('acestep-5Hz-lm-', '') ?? '')
const yue2Installed = computed(() => features.loaded && features.has('yue2'))
const gb = (bytes: number) => `${(bytes / 1e9).toLocaleString('it-IT', { maximumFractionDigits: 1 })} GB`

async function downloadPreset() {
  error.value = ''
  try {
    await engines.download(preset.value.model)
  } catch (e) {
    error.value = messageOf(e)
  }
}
async function installYue2() {
  if (!await features.install('yue2')) error.value = 'YuE2 si installa dall’app Valmarana Studio, non dal browser.'
}

// ---- who writes the words ----
const lyricist = ref<LyricistState>({ available: false, models: [], model: null })
const lyricistOn = ref(true)
async function pickLyricist(e: Event) {
  const name = (e.target as HTMLSelectElement).value
  lyricistOn.value = !!name
  if (name) lyricist.value = await chooseLyricist(name)
}
const writes = computed(() => lyricist.value.available && lyricistOn.value)
async function write(text: string) {
  busy.value = 'Scrivo il testo…'
  return writeSong({
    idea: text, language: englishLanguageName(effectiveLanguage.value), style: pickedTags.value,
    voice: voice.value === 'female' ? 'a woman' : voice.value === 'male' ? 'a man' : '',
  })
}
/** In "Personalizzata": the words from what is in the lyrics box (an idea, a few lines), to edit before singing them. */
async function draftLyrics() {
  error.value = ''
  try {
    const song = await write(lyrics.value.trim() || idea.value.trim())
    lyrics.value = song.lyrics
    if (!style.value.trim()) style.value = song.style
    if (!title.value.trim()) title.value = song.title
  } catch (e) {
    error.value = messageOf(e)
  } finally {
    busy.value = ''
  }
}

const messageOf = (e: unknown) => (e instanceof Error ? e.message : String(e))

async function startAce(model: string) {
  if (orchestrator.activeModel === 'ace_step' && orchestrator.statuses.ace_step?.status === 'running') return
  busy.value = 'Avvio il motore…'
  // The engine loads the model it is set to: the one this song needs, so it does not load two.
  if (engines.state?.engines.ace_step?.settings?.dit_model !== model) await engines.saveSettings('ace_step', { dit_model: model })
  await orchestrator.switchModel('ace_step')
  await ace.loadInventory()
}

// ---- create ----
const canCreate = computed(() => {
  if (busy.value) return false
  if (engine.value === 'ace' && !presetReady.value) return false
  if (source.value) return true
  if (mode.value === 'simple') return !!idea.value.trim()
  return instrumental.value ? !!(style.value.trim() || picked.value.length) : !!lyrics.value.trim()
})

function styleText(): string {
  const singer = instrumental.value ? 'instrumental' : voice.value === 'female' ? 'female vocal' : voice.value === 'male' ? 'male vocal' : ''
  return [style.value.trim(), pickedTags.value, singer].filter(Boolean).join(', ')
}

async function create() {
  error.value = ''
  const name = mode.value === 'custom' ? title.value.trim() : ''
  try {
    const song = mode.value === 'simple' && !source.value && !instrumental.value && writes.value ? await write(idea.value.trim()) : null
    if (engine.value === 'yue2' && !source.value) {
      if (orchestrator.activeModel !== 'yue2' || orchestrator.statuses.yue2?.status !== 'running') {
        busy.value = 'Avvio YuE2…'
        await orchestrator.switchModel('yue2')
      }
      busy.value = ''
      const words = song?.lyrics ?? lyrics.value.trim()
      const tags = withLanguageTag(song?.style || styleText() || 'pop', englishLanguageName(effectiveLanguage.value))
      const precisions = features.features.yue2_precisions as ('q8_0' | 'q4_0' | 'bf16')[]
      await yue2.generateBatch({
        lyrics: words, style: tags, cot: 'full', precision: precisions.includes('q8_0') ? 'q8_0' : precisions[0] ?? 'q8_0',
        baseSeed: 0, randomSeed: true, batchSize: 2, options: { style: tags, cot: 'full' },
        title: name || song?.title || titleFromLyrics(words) || 'Senza titolo',
      })
      return
    }

    const model = preset.value.model
    const req: GenerateMusicRequest = { model, inference_steps: stepsFor(model), batch_size: 2, audio_format: 'flac', use_random_seed: true }
    if (!instrumental.value) req.vocal_language = effectiveLanguage.value
    let shown = name
    const from = source.value
    if (from) {
      req.prompt = styleText() || idea.value.trim() || 'same style as the original'
      req.lyrics = instrumental.value ? '[Instrumental]' : lyrics.value.trim()
      if (from.kind === 'cover') {
        req.task_type = 'cover'
        req.audio_cover_strength = closeness.value
      } else {
        req.task_type = 'repaint'
        req.chunk_mask_mode = 'explicit'
        req.repainting_start = extendFrom.value
        req.repainting_end = extendFrom.value + extendBy.value
        req.batch_size = 1
      }
      shown = name || `${from.title} (${from.kind === 'cover' ? 'cover' : 'estesa'})`
    } else if (song) {
      req.prompt = song.style || styleText()
      req.lyrics = song.lyrics
      if (song.bpm) req.bpm = song.bpm
      if (song.key) req.key_scale = song.key
      shown = song.title || titleFromLyrics(song.lyrics)
    } else if (mode.value === 'simple') {
      const singer = instrumental.value ? 'Instrumental, no vocals.' : voice.value ? `${voice.value === 'female' ? 'Female' : 'Male'} vocal.` : ''
      req.sample_mode = true
      req.sample_query = [idea.value.trim(), pickedTags.value && `Style: ${pickedTags.value}.`, singer].filter(Boolean).join(' ')
      shown = name || cutAtPhrase(idea.value, 48)
    } else {
      req.prompt = styleText() || 'modern pop, polished production'
      req.lyrics = instrumental.value ? '[Instrumental]' : lyrics.value.trim()
      if (minutes.value) req.audio_duration = Math.round(minutes.value * 60)
      shown = name || (instrumental.value ? cutAtPhrase(style.value || picked.value.join(', '), 48) : titleFromLyrics(lyrics.value)) || 'Senza titolo'
    }
    await startAce(model)
    busy.value = 'Invio la richiesta…'
    await ace.submit(req, from?.file ?? null, shown, !!(name || from || song))
  } catch (e) {
    error.value = messageOf(e)
  } finally {
    busy.value = ''
  }
}

// ---- the songs ----
const saved = ref<SavedTrack[]>([])
const search = ref('')
const openLyrics = ref<number | null>(null)
const armed = ref<number | null>(null)
async function loadSongs() {
  // Newest first; of the takes made together, the recommended one leads.
  saved.value = (await tracksApi.listTracks()).sort((a, b) => {
    const together = !!a.params.batch && a.params.batch === b.params.batch
    return (together ? Number(!!b.params.best) - Number(!!a.params.best) : 0) || b.id - a.id
  })
}
const songs = computed(() => {
  const q = search.value.trim().toLowerCase()
  return q ? saved.value.filter((s) => `${s.title} ${s.lyrics} ${styleOf(s)}`.toLowerCase().includes(q)) : saved.value
})
const working = computed(() => [
  ...ace.jobs.filter((j) => j.saving || j.status === 'queued' || j.status === 'running' || (j.status === 'failed' && !j.id.startsWith('saved_')))
    .map((j) => ({ id: j.id, title: j.title, status: j.status, progress: j.progress as number | null, stage: j.saving ? 'Faccio il master…' : stageText(j.stage, j.status), error: j.error, stop: () => (j.status === 'failed' ? ace.removeJob(j.id) : ace.cancel(j.id)) })),
  ...yue2.jobs.filter((j) => j.status === 'queued' || j.status === 'running' || (j.status === 'failed' && !j.id.startsWith('saved_')))
    .map((j) => ({ id: j.id, title: j.title, status: j.status, progress: null as number | null, stage: j.status === 'queued' ? 'In coda' : 'YuE2 scrive lo spartito e canta…', error: j.error, stop: () => (j.status === 'failed' ? yue2.deleteJob(j) : yue2.cancel(j.id)) })),
])
function stageText(stage: string | undefined, status: string): string {
  if (status === 'queued') return 'In coda'
  const s = (stage || '').toLowerCase()
  if (s.includes('scor')) return 'Confronto le versioni…'
  if (s.includes('decod') || s.includes('vae')) return 'Rifinisco l’audio…'
  if (s.includes('diffus') || s.includes('dit') || s.includes('generating music')) return 'Suono e canto…'
  if (s.includes('lm') || s.includes('cot') || s.includes('phase') || s.includes('think')) return 'Compongo il brano…'
  return 'Preparo i modelli e compongo…'
}
// A finished song is in the library once every take has its database id.
const landed = computed(() => ace.jobs.filter((j) => j.finalized).reduce((n, j) => n + j.dbIds.length, 0) + yue2.jobs.filter((j) => j.dbId != null).length)
watch(landed, (now, before) => {
  void loadSongs()
  if (now > before) celebrate()
})

const str = (v: unknown) => (typeof v === 'string' ? v : '')
const styleOf = (s: SavedTrack) => str(s.params.caption) || str(s.params.style) || str(s.params.prompt) || str(s.params.sample_query)
const ENGINE_NAMES: Record<string, string> = { ace_step: 'ACE-Step', yue2: 'YuE2', stable_audio: 'Stable Audio', editor: 'Editor', upload: 'Caricato' }
const bpmOf = (s: SavedTrack) => (typeof s.params.bpm === 'number' ? s.params.bpm : null)
const keyOf = (s: SavedTrack) => str(s.params.key_scale)

async function fileOf(s: SavedTrack): Promise<File> {
  const resp = await fetch(s.audio_url)
  if (!resp.ok) throw new Error('Il file del brano non c’è più.')
  return new File([await resp.blob()], s.filename)
}
const createEl = ref<HTMLElement | null>(null)
const toTop = () => createEl.value?.scrollTo({ top: 0, behavior: 'smooth' })
async function useAsSource(s: SavedTrack, kind: Source['kind']) {
  error.value = ''
  try {
    const duration = s.duration_ms ? s.duration_ms / 1000 : await lengthOf(s.audio_url)
    source.value = { kind, file: await fileOf(s), title: s.title, duration }
    extendFrom.value = Math.max(1, Math.round(duration - 8))
    lyrics.value = kind === 'cover' ? s.lyrics : ''
    style.value = kind === 'extend' ? styleOf(s) : ''
    picked.value = []
    title.value = ''
    mode.value = 'custom'
    engine.value = 'ace'
    toTop()
  } catch (e) {
    error.value = messageOf(e)
  }
}
function lengthOf(url: string): Promise<number> {
  return new Promise((resolve, reject) => {
    const a = new Audio(url)
    a.addEventListener('loadedmetadata', () => resolve(a.duration || 0))
    a.addEventListener('error', () => reject(new Error('Questo file audio non si può leggere.')))
  })
}
async function onUpload(e: Event) {
  const input = e.target as HTMLInputElement
  const file = input.files?.[0]
  input.value = ''
  if (!file) return
  const url = URL.createObjectURL(file)
  try {
    const duration = await lengthOf(url)
    source.value = { kind: 'cover', file, title: file.name.replace(/\.[^.]+$/, ''), duration }
    extendFrom.value = Math.max(1, Math.round(duration - 8))
    mode.value = 'custom'
    engine.value = 'ace'
  } catch (err) {
    error.value = messageOf(err)
  } finally {
    URL.revokeObjectURL(url)
  }
}
function reuse(s: SavedTrack) {
  source.value = null
  mode.value = 'custom'
  title.value = s.title
  style.value = styleOf(s)
  picked.value = []
  instrumental.value = !s.lyrics || /^\[(inst|instrumental)\]$/i.test(s.lyrics.trim())
  lyrics.value = instrumental.value ? '' : s.lyrics
  toTop()
}
async function rename(s: SavedTrack, event: Event) {
  const next = (event.target as HTMLInputElement).value.trim()
  if (!next || next === s.title) return
  await tracksApi.renameTrack(s.id, next)
  s.title = next
}
async function remove(s: SavedTrack) {
  if (armed.value !== s.id) {
    armed.value = s.id
    setTimeout(() => { if (armed.value === s.id) armed.value = null }, 4000)
    return
  }
  armed.value = null
  if (current.value?.id === s.id) stopPlayer()
  await tracksApi.deleteTrack(s.id)
  await loadSongs()
}
async function download(s: SavedTrack, format: 'mp3' | 'wav') {
  await useSettingsStore().ensureArtist()
  const a = document.createElement('a')
  a.href = `/api/tracks/${s.id}/download?format=${format}`
  a.click()
}

// ---- the player ----
const audio = ref<HTMLAudioElement | null>(null)
const current = ref<SavedTrack | null>(null)
const playing = ref(false)
const time = ref(0)
const length = ref(0)
function play(s: SavedTrack) {
  const el = audio.value
  if (!el) return
  if (current.value?.id === s.id) {
    if (el.paused) { claimPlayback(el); void el.play() } else el.pause()
    return
  }
  listen(el)
  current.value = s
  time.value = 0
  length.value = s.duration_ms ? s.duration_ms / 1000 : 0
  el.src = s.audio_url
  claimPlayback(el)
  void el.play()
}
function step(by: number) {
  const i = songs.value.findIndex((s) => s.id === current.value?.id)
  const next = songs.value[i + by]
  if (i >= 0 && next) play(next)
}
function stopPlayer() {
  audio.value?.pause()
  current.value = null
}
function seek(seconds: number) {
  if (audio.value) audio.value.currentTime = seconds
}

// ---- the stage ----
const stageEl = ref<HTMLElement | null>(null)
const coreEl = ref<HTMLElement | null>(null)
const cinema = ref(false)
const job = computed(() => working.value.find((j) => j.status !== 'failed') ?? null)
const making = computed(() => !!busy.value || !!job.value)
watch([making, playing], () => { fx.mode = playing.value ? 'play' : making.value ? 'work' : 'idle' }, { immediate: true })
const ring = computed(() => {
  if (playing.value || (current.value && !making.value)) return length.value ? time.value / length.value : 0
  return job.value?.progress ? job.value.progress / 100 : 0
})
/** The strands of light meet behind the core, wherever the layout puts it. */
function aim() {
  const box = coreEl.value?.getBoundingClientRect()
  if (!box?.width) return
  signal.focusX = (box.left + box.width / 2) / innerWidth
  signal.focusY = (box.top + box.height / 2) / innerHeight
}
let watcher: ResizeObserver | null = null
async function toggleCinema(on = !cinema.value) {
  // Space must play or pause next, not press this button again.
  ;(document.activeElement as HTMLElement | null)?.blur()
  cinema.value = on
  await nextTick()
  aim()
  try {
    if (on) await document.documentElement.requestFullscreen()
    else if (document.fullscreenElement) await document.exitFullscreen()
  } catch { /* full screen refused: the view still fills the window */ }
}
const onFullscreen = () => { if (!document.fullscreenElement) cinema.value = false }
function onKey(e: KeyboardEvent) {
  if (e.key === 'Escape' && cinema.value) void toggleCinema(false)
  const typing = (e.target as HTMLElement).closest('input, textarea, select, button, a, summary, [role=slider]')
  if (e.code === 'Space' && !typing && current.value) { e.preventDefault(); play(current.value) }
}
const EFFECTS: Record<FxLevel, string> = { full: 'Massimi', lite: 'Leggeri', off: 'Spenti' }
function nextEffects() {
  fx.level = fx.level === 'full' ? 'lite' : fx.level === 'lite' ? 'off' : 'full'
}

onMounted(async () => {
  watcher = new ResizeObserver(aim)
  if (coreEl.value) watcher.observe(coreEl.value)
  if (stageEl.value) watcher.observe(stageEl.value)
  addEventListener('resize', aim)
  addEventListener('keydown', onKey)
  document.addEventListener('fullscreenchange', onFullscreen)
  aim()
  engines.watch()
  ace._ensurePolling()
  await Promise.allSettled([engines.load(), features.refresh(), loadSongs(), getLyricist().then((s) => { lyricist.value = s })])
  if (!presetReady.value) quality.value = isInstalled('acestep-v15-sft') ? 'high' : 'fast'
})
onBeforeUnmount(() => {
  engines.unwatch()
  watcher?.disconnect()
  removeEventListener('resize', aim)
  removeEventListener('keydown', onKey)
  document.removeEventListener('fullscreenchange', onFullscreen)
  fx.mode = 'idle'
})
</script>

<template>
  <div class="studio" :class="{ cinema }" lang="it">
    <aside class="rail">
      <span class="mark" role="img" aria-label="Valmarana Studio"><svg viewBox="0 0 200 180"><g fill="none" stroke-linecap="round" stroke-linejoin="round"><path class="a" d="M34 26 L100 156 L166 26" /><path class="b" d="M68 26 L100 90 L132 26" /></g></svg></span>
      <nav aria-label="Sezioni">
        <RouterLink to="/" class="on"><SparklesIcon />Crea</RouterLink>
        <RouterLink :to="{ name: 'editor-projects' }"><TimelineIcon />Editor</RouterLink>
        <RouterLink :to="{ name: 'ace-step' }"><WaveIcon />ACE-Step</RouterLink>
        <RouterLink v-if="yue2Installed" :to="{ name: 'yue2' }"><MicIcon />YuE2</RouterLink>
        <RouterLink :to="{ name: 'models', hash: '#ace-step' }"><MixerIcon />Modelli</RouterLink>
      </nav>
      <button type="button" class="effects" :title="`Effetti grafici: ${EFFECTS[fx.level].toLowerCase()}. Premi per cambiare`" @click="nextEffects"><PulseIcon />Effetti<small>{{ EFFECTS[fx.level] }}</small></button>
    </aside>

    <section ref="createEl" class="create glass" aria-label="Crea un brano">
      <div class="tabs" role="tablist">
        <button type="button" role="tab" :aria-selected="mode === 'simple'" :disabled="!!source" @click="mode = 'simple'; if (!writes) engine = 'ace'">Semplice</button>
        <button type="button" role="tab" :aria-selected="mode === 'custom'" @click="mode = 'custom'">Personalizzata</button>
      </div>

      <div v-if="source" class="source">
        <div class="row"><strong>{{ source.title }}</strong><button type="button" class="link" @click="source = null">Togli</button></div>
        <div class="seg">
          <button type="button" :aria-pressed="source.kind === 'cover'" @click="source.kind = 'cover'">Cover</button>
          <button type="button" :aria-pressed="source.kind === 'extend'" @click="source.kind = 'extend'">Estendi</button>
        </div>
        <label v-if="source.kind === 'cover'">Vicinanza all’originale: {{ Math.round(closeness * 100) }}%
          <input v-model.number="closeness" type="range" min="0.2" max="1" step="0.05"></label>
        <template v-else>
          <label>Riparti da {{ formatClock(extendFrom) }}
            <input v-model.number="extendFrom" type="range" min="1" :max="Math.max(2, Math.floor(source.duration))" step="1"></label>
          <label>Aggiungi {{ extendBy }} secondi
            <input v-model.number="extendBy" type="range" min="20" max="120" step="10"></label>
        </template>
      </div>

      <template v-if="mode === 'simple' && !source">
        <label class="field">Descrivi il brano
          <textarea v-model="idea" rows="5" placeholder="Una ballata pop italiana su due amici che si ritrovano a Napoli d’inverno, pianoforte e archi, ritornello che resta in testa"></textarea>
        </label>
      </template>
      <template v-else>
        <div v-if="!instrumental" class="field">
          <label for="lyrics">Testo</label>
          <textarea id="lyrics" ref="lyricsEl" v-model="lyrics" rows="11" class="lyrics" placeholder="[Verse]&#10;…&#10;&#10;[Chorus]&#10;…"></textarea>
          <div class="chips small"><button v-for="s in SECTIONS" :key="s" type="button" @click="insertSection(s)">{{ s }}</button><button v-if="lyricist.available" type="button" class="draft" :disabled="!!busy || !lyrics.trim()" title="Trasforma l’idea o i versi scritti qui in un testo completo" @click="draftLyrics">Completa il testo</button></div>
        </div>
        <label class="field">Stile
          <textarea v-model="style" rows="3" placeholder="Genere, strumenti, atmosfera, tipo di voce. In inglese il modello capisce meglio."></textarea>
        </label>
      </template>

      <details class="styles">
        <summary>Generi<span v-if="picked.length"> · {{ picked.join(', ') }}</span></summary>
        <div class="chips"><button v-for="[name] in STYLES" :key="name" type="button" :aria-pressed="picked.includes(name)" @click="toggleStyle(name)">{{ name }}</button></div>
      </details>

      <div class="options">
        <label class="check"><input v-model="instrumental" type="checkbox"> Strumentale</label>
        <label v-if="!instrumental">Voce
          <select v-model="voice"><option value="">Automatica</option><option value="female">Femminile</option><option value="male">Maschile</option></select></label>
        <label v-if="!instrumental">Lingua
          <select v-model="language"><option value="">Automatica</option><option v-for="l in VOCAL_LANGUAGES" :key="l.code" :value="l.code">{{ l.label }}</option></select></label>
        <label v-if="mode === 'custom' && !source && engine === 'ace'">Durata
          <select v-model.number="minutes"><option :value="0">Automatica</option><option v-for="m in [1, 2, 2.5, 3, 3.5, 4, 5]" :key="m" :value="m">{{ formatClock(m * 60) }}</option></select></label>
      </div>

      <label v-if="mode === 'simple' && !instrumental && !source && lyricist.available" class="field">Chi scrive il testo
        <select :value="lyricistOn ? lyricist.model ?? '' : ''" @change="pickLyricist"><option value="">Il compositore di ACE-Step</option><option v-for="m in lyricist.models" :key="m.name" :value="m.name">{{ m.name }} · {{ gb(m.bytes) }}</option></select></label>

      <label v-if="mode === 'custom'" class="field">Titolo
        <input v-model="title" type="text" maxlength="80" placeholder="Se lo lasci vuoto, lo prendo dal ritornello"></label>

      <div v-if="(mode === 'custom' || writes) && !source && !instrumental && yue2Installed" class="field">
        <span>Motore</span>
        <div class="seg"><button type="button" :aria-pressed="engine === 'ace'" @click="engine = 'ace'">ACE-Step</button><button type="button" :aria-pressed="engine === 'yue2'" @click="engine = 'yue2'">YuE2</button></div>
        <p v-if="engine === 'yue2'" class="note">I pesi di YuE2 sono CC BY-NC 4.0: uso non commerciale. Leggi la licenza prima di vendere un brano.</p>
      </div>

      <div v-if="engine === 'ace'" class="field">
        <span>Qualità</span>
        <div class="seg"><button v-for="p in QUALITY_PRESETS" :key="p.id" type="button" :aria-pressed="quality === p.id" @click="quality = p.id">{{ p.label }}</button></div>
        <p class="note">{{ preset.hint }}<template v-if="composer"> · compositore {{ composer }}</template></p>
        <div v-if="!presetReady" class="download">
          <template v-if="presetDownload">Scarico il modello: {{ gb(presetDownload.done) }} di {{ gb(presetDownload.total) }}</template>
          <button v-else type="button" @click="downloadPreset">Scarica il modello ({{ gb(preset.bytes) }})</button>
        </div>
      </div>

      <p v-if="error" class="error" role="alert">{{ error }}</p>
      <div class="go-box"><button type="button" class="go" :class="{ working: !!busy }" :disabled="!canCreate" @click="create"><span>{{ busy || (source ? (source.kind === 'cover' ? 'Crea la cover' : 'Estendi il brano') : 'Crea il brano') }}</span></button></div>
      <div class="row foot">
        <label class="link">Parti da un tuo audio<input type="file" accept="audio/*" class="sr-only" @change="onUpload"></label>
        <button v-if="features.loaded && !yue2Installed" type="button" class="link" @click="installYue2">Aggiungi il motore YuE2</button>
      </div>
    </section>

    <section ref="stageEl" class="stage" aria-label="In scena">
      <div ref="coreEl" class="core-box">
        <CoreRing :progress="ring">
          <SongArt v-if="current && (playing || !making)" :seed="current.id" :bpm="bpmOf(current)" :song-key="keyOf(current)" :size="320" />
          <img v-else :src="composerImage" alt="Il Compositore di Valmarana, con la V luminosa sulla cuffia">
        </CoreRing>
      </div>
      <div class="now" aria-live="polite">
        <template v-if="current && (playing || !making)">
          <h1>{{ current.title }}</h1>
          <p>{{ styleOf(current) }}</p>
          <div class="now-acts">
            <button type="button" @click="toggleCinema()">{{ cinema ? 'Torna allo studio' : 'A tutto schermo' }}</button>
            <span v-if="bpmOf(current)">{{ bpmOf(current) }} bpm</span><span v-if="keyOf(current)">{{ keyOf(current) }}</span>
          </div>
        </template>
        <template v-else-if="making">
          <h1>{{ job?.title || 'Il tuo brano' }}</h1>
          <p>{{ busy || job?.stage }}</p>
          <strong v-if="job?.progress" class="percent">{{ Math.round(job.progress) }}%</strong>
        </template>
        <template v-else>
          <h1>Che canzone hai in testa?</h1>
          <p>Descrivila qui accanto. Io scrivo, suono e canto.</p>
        </template>
      </div>
      <pre v-if="cinema && current?.lyrics" class="cinema-lyrics">{{ current.lyrics }}</pre>
    </section>

    <section class="songs glass" aria-label="I tuoi brani">
      <header class="row"><h2>I tuoi brani</h2><input v-model="search" type="search" placeholder="Cerca" aria-label="Cerca nei brani"></header>
      <div class="list">
        <article v-for="j in working" :key="j.id" class="song making">
          <div class="art pulse" aria-hidden="true"></div>
          <div class="info">
            <strong>{{ j.title }}</strong>
            <p v-if="j.status === 'failed'" class="error">{{ j.error }}</p>
            <template v-else><p class="tags">{{ j.stage }}</p><div v-if="j.progress != null" class="bar"><i :style="{ width: `${j.progress}%` }"></i></div></template>
          </div>
          <button v-if="j.status !== 'done'" type="button" class="link" @click="j.stop()">{{ j.status === 'failed' ? 'Chiudi' : 'Ferma' }}</button>
        </article>

        <p v-if="!songs.length && !working.length" class="empty">{{ search ? 'Nessun brano corrisponde alla ricerca.' : 'Qui arrivano i tuoi brani: due versioni per ogni richiesta.' }}</p>

        <article v-for="s in songs" :key="s.id" class="song" :class="{ current: current?.id === s.id }">
          <button type="button" class="art" :aria-label="current?.id === s.id && playing ? `Pausa: ${s.title}` : `Ascolta: ${s.title}`" @click="play(s)">
            <SongArt :seed="s.id" :bpm="bpmOf(s)" :song-key="keyOf(s)" :size="76" />
            <span><PauseIcon v-if="current?.id === s.id && playing" width="20" height="20" /><PlayIcon v-else width="20" height="20" /></span>
          </button>
          <div class="info">
            <div class="head">
              <input class="name" :value="s.title" :aria-label="`Titolo di ${s.title}`" @change="rename(s, $event)">
              <span v-if="s.params.best" class="best" title="Fra le versioni create insieme, è quella dove la voce segue meglio il testo">Consigliata</span>
            </div>
            <p class="tags" :title="styleOf(s)">{{ styleOf(s) || 'Senza stile' }}</p>
            <p class="meta"><span v-if="s.duration_ms">{{ formatClock(s.duration_ms / 1000) }}</span><span>{{ ENGINE_NAMES[s.model] ?? s.model }}</span></p>
            <div class="acts">
              <button v-if="s.lyrics" type="button" :aria-expanded="openLyrics === s.id" @click="openLyrics = openLyrics === s.id ? null : s.id">Testo</button>
              <button type="button" @click="useAsSource(s, 'extend')">Estendi</button>
              <button type="button" @click="useAsSource(s, 'cover')">Cover</button>
              <button type="button" @click="reuse(s)">Riusa</button>
              <button type="button" @click="download(s, 'mp3')">MP3</button>
              <button type="button" @click="download(s, 'wav')">WAV</button>
              <button type="button" class="del" @click="remove(s)">{{ armed === s.id ? 'Confermi?' : 'Elimina' }}</button>
            </div>
            <pre v-if="openLyrics === s.id">{{ s.lyrics }}</pre>
          </div>
        </article>
      </div>
    </section>

    <div v-show="current" class="player">
      <div class="art mini" aria-hidden="true"><SongArt v-if="current" :seed="current.id" :bpm="bpmOf(current)" :song-key="keyOf(current)" :size="56" /></div>
      <strong>{{ current?.title }}</strong>
      <div class="ctl">
        <button type="button" aria-label="Brano precedente" @click="step(-1)"><svg viewBox="0 0 24 24"><path d="M6 5v14M19 5.5v13L9 12z" /></svg></button>
        <button type="button" class="pp" :aria-label="playing ? 'Pausa' : 'Ascolta'" @click="current && play(current)"><PauseIcon v-if="playing" width="18" height="18" /><PlayIcon v-else width="18" height="18" /></button>
        <button type="button" aria-label="Brano successivo" @click="step(1)"><svg viewBox="0 0 24 24"><path d="M18 5v14M5 5.5v13L15 12z" /></svg></button>
      </div>
      <span class="clock">{{ formatClock(time) }}</span>
      <div class="wave-box"><NeonWave :src="current?.audio_url ?? ''" :time="time" :length="length" @seek="seek" /></div>
      <span class="clock">{{ formatClock(length) }}</span>
      <audio ref="audio" @play="playing = true" @pause="playing = false" @ended="step(1)" @timeupdate="time = audio?.currentTime || 0" @loadedmetadata="length = audio?.duration || length"></audio>
    </div>
  </div>
</template>

<style scoped>
.studio { display: grid; grid-template-columns: 5.75rem 23.5rem minmax(0, 1fr); grid-template-rows: minmax(15rem, 41%) minmax(0, 1fr) auto; grid-template-areas: "rail create stage" "rail create songs" "player player player"; gap: 1rem; height: 100svh; padding: 1rem 1rem 1rem 0; overflow: hidden; }
.glass { background: linear-gradient(160deg, rgb(20 13 52 / .88), rgb(8 5 26 / .9)); border: 1px solid rgb(122 100 255 / .28); border-radius: 1.4rem 1.4rem 1.4rem .35rem; box-shadow: inset 0 1px 0 rgb(190 180 255 / .12), 0 1.5rem 4rem rgb(0 0 0 / .45); }

.rail { grid-area: rail; display: flex; flex-direction: column; align-items: center; gap: 1.6rem; padding-top: .4rem; }
.mark { width: 3.4rem; }
.mark svg { display: block; overflow: visible; }
.mark path { stroke-width: 13; }
.mark .a { stroke: #7df4ff; filter: drop-shadow(0 0 9px #12e7ff) drop-shadow(0 0 26px #12e7ff); }
.mark .b { stroke: #ff8fe0; filter: drop-shadow(0 0 9px #ff2fc4) drop-shadow(0 0 26px #ff2fc4); }
.rail nav { display: grid; gap: .35rem; }
.rail nav a, .effects { display: grid; justify-items: center; gap: .3rem; width: 4.6rem; padding: .65rem 0; border-radius: .9rem; color: var(--color-text-dim); font-size: .74rem; font-weight: 600; text-decoration: none; transition: color .2s, background .2s; }
.rail :deep(svg:not(.mark svg)) { width: 1.35rem; height: 1.35rem; }
.rail nav a:hover, .effects:hover { color: #fff; background: rgb(122 100 255 / .18); }
.rail nav a.on { color: #fff; background: linear-gradient(180deg, rgb(18 231 255 / .24), rgb(18 231 255 / .06)); box-shadow: inset 0 0 0 1px rgb(18 231 255 / .55), 0 0 1.4rem rgb(18 231 255 / .25); }
.rail nav a.on :deep(svg) { color: var(--color-accent2); }
.effects { margin-top: auto; margin-bottom: .2rem; }
.effects small { font-size: .72rem; color: var(--color-accent2); font-weight: 500; }

.create { grid-area: create; display: flex; flex-direction: column; gap: .95rem; padding: 1.15rem 1.15rem 0; overflow-y: auto; scrollbar-gutter: stable; }
.tabs, .seg { display: flex; padding: .25rem; border-radius: .85rem; background: rgb(3 2 14 / .75); }
.tabs button, .seg button { flex: 1; padding: .5rem; border-radius: .65rem; font-size: .87rem; font-weight: 600; color: var(--color-text-dim); transition: color .2s, background .2s, box-shadow .2s; }
.tabs button:hover:not(:disabled), .seg button:hover { color: #fff; }
.tabs button[aria-selected='true'], .seg button[aria-pressed='true'] { color: #fff; background: rgb(122 77 255 / .42); box-shadow: inset 0 0 0 1px rgb(160 130 255 / .7), 0 0 1.1rem rgb(122 77 255 / .45); }
.tabs button:disabled { opacity: .4; }
.field { display: grid; gap: .42rem; font-size: .87rem; font-weight: 600; }
textarea, input[type='text'], input[type='search'], select { width: 100%; padding: .7rem .8rem; border: 1px solid rgb(122 100 255 / .38); border-radius: .8rem; background: rgb(3 2 14 / .72); color: var(--color-text); font-size: .94rem; line-height: 1.5; font-weight: 400; transition: border-color .2s, box-shadow .2s; }
textarea { resize: vertical; }
select option { background: #0d0a22; }
textarea:focus, input[type='text']:focus, input[type='search']:focus, select:focus { outline: none; border-color: var(--color-accent2); box-shadow: 0 0 0 1px var(--color-accent2), 0 0 1.6rem rgb(18 231 255 / .3); }
textarea::placeholder, input::placeholder { color: #9a92c4; font-style: italic; opacity: 1; }
.chips { display: flex; flex-wrap: wrap; gap: .4rem; padding-top: .6rem; }
.chips button { padding: .32rem .7rem; border-radius: 2rem; background: rgb(122 100 255 / .16); box-shadow: inset 0 0 0 1px rgb(122 100 255 / .4); font-size: .82rem; transition: background .15s, box-shadow .15s; }
.chips button:hover { background: rgb(122 100 255 / .34); }
.chips button[aria-pressed='true'] { background: rgb(255 47 196 / .28); box-shadow: inset 0 0 0 1px #ff6bd6, 0 0 1rem rgb(255 47 196 / .45); color: #fff; font-weight: 600; }
.chips.small { padding-top: 0; }
.chips.small button { font-size: .75rem; color: var(--color-text-dim); border-radius: .45rem; padding: .22rem .5rem; }
.chips.small .draft { color: var(--color-accent2); }
.chips.small .draft:disabled { opacity: .45; }
.styles summary { cursor: pointer; font-size: .87rem; font-weight: 600; }
.styles summary span { color: #ff8fe0; }
.options { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: .7rem; font-size: .87rem; font-weight: 600; align-items: end; }
.options label { display: grid; gap: .35rem; }
.options .check { grid-column: 1 / -1; display: flex; align-items: center; gap: .55rem; }
.check input { appearance: none; display: grid; place-content: center; width: 1.25rem; height: 1.25rem; border-radius: .4rem; background: rgb(3 2 14 / .75); box-shadow: inset 0 0 0 1px rgb(122 100 255 / .7); cursor: pointer; }
.check input:checked { background: var(--color-accent2); box-shadow: 0 0 1rem rgb(18 231 255 / .6); }
.check input:checked::before { content: ''; width: .4rem; height: .7rem; margin-top: -.12rem; border: solid #05030f; border-width: 0 .16rem .16rem 0; transform: rotate(45deg); }
.check input:focus-visible { outline: 2px solid #fff; outline-offset: 2px; }
.note { font-size: .79rem; font-weight: 400; color: var(--color-text-dim); }
.source { display: grid; gap: .7rem; padding: .85rem; border-radius: .9rem; background: rgb(255 47 196 / .1); box-shadow: inset 0 0 0 1px rgb(255 107 214 / .45); font-size: .87rem; }
.source label { display: grid; gap: .45rem; }
.row { display: flex; align-items: center; justify-content: space-between; gap: .75rem; }
.link { color: var(--color-accent2); font-size: .84rem; font-weight: 600; cursor: pointer; }
.link:hover { text-decoration: underline; }
.link:focus-within { outline: 2px solid var(--color-accent2); outline-offset: 3px; border-radius: .3rem; }
.foot { flex-wrap: wrap; padding-bottom: 1.1rem; }
.download { font-size: .84rem; font-weight: 500; }
.download button { width: 100%; padding: .6rem; border: 1px solid var(--color-accent2); border-radius: .7rem; color: var(--color-accent2); font-weight: 600; }
.error { padding: .6rem .75rem; border-radius: .7rem; background: rgb(255 60 90 / .16); color: #ffb9c6; font-size: .84rem; overflow-wrap: anywhere; white-space: normal; }

/* The one loud control: a light runs around its edge while it can be pressed. */
@property --turn { syntax: '<angle>'; inherits: false; initial-value: 0deg; }
.go-box { position: sticky; bottom: 0; z-index: 2; margin: 0 -.6rem; padding: .9rem .6rem .8rem; background: linear-gradient(transparent, #0c0824 32%); }
.go { display: block; width: 100%; isolation: isolate; border-radius: 1rem; padding: 2px; background: conic-gradient(from var(--turn), #ff2fc4, #7b4dff 25%, #12e7ff 50%, #7b4dff 75%, #ff2fc4); box-shadow: 0 0 2rem rgb(255 47 196 / .4), 0 0 3.5rem rgb(18 231 255 / .18); animation: around 4s linear infinite; }
.go span { display: block; padding: .95rem; border-radius: calc(1rem - 2px); background: linear-gradient(100deg, #b0128a, #5a22d6 55%, #0a7fb8); color: #fff; font: 600 1rem/1.2 var(--font-display); text-shadow: 0 1px .3rem rgb(5 3 15 / .75); transition: filter .2s; }
.go:hover:not(:disabled) span { filter: brightness(1.12) saturate(1.1); }
.go:active:not(:disabled) { transform: scale(.985); }
.go:disabled { background: rgb(122 100 255 / .3); box-shadow: none; animation: none; }
.go:disabled span { background: #17103c; color: #b9b1e6; text-shadow: none; }
.go.working { background: conic-gradient(from var(--turn), #fff04a, transparent 30% 100%); animation: around 1.1s linear infinite; }
@keyframes around { to { --turn: 360deg; } }

.stage { grid-area: stage; display: grid; grid-template-columns: auto minmax(0, 1fr); align-items: center; gap: clamp(1rem, 2.5vw, 2.5rem); min-width: 0; min-height: 0; container-type: size; }
.core-box { height: min(100cqh, 46cqw); aspect-ratio: 1; }
.core-box img { width: 100%; height: 100%; object-fit: cover; object-position: 50% 22%; }
.now { min-width: 0; padding-right: 1.5rem; }
.now h1 { font: 700 clamp(1.5rem, 5cqw, 3rem)/1.12 var(--font-display); letter-spacing: -.02em; text-wrap: balance; text-shadow: 0 0 2.2rem rgb(255 47 196 / .75), 0 .1rem 1rem #05030f; overflow-wrap: anywhere; }
.now p { margin-top: .8rem; max-width: 46ch; color: #d6d0f5; text-shadow: 0 0 .8rem #05030f, 0 0 .4rem #05030f; display: -webkit-box; -webkit-line-clamp: 3; -webkit-box-orient: vertical; overflow: hidden; }
.now-acts { display: flex; flex-wrap: wrap; align-items: center; gap: .5rem 1.1rem; margin-top: 1.1rem; font-size: .86rem; color: var(--color-text-dim); }
.now-acts button { padding: .5rem 1rem; border-radius: 2rem; color: #fff; font-weight: 600; background: rgb(18 231 255 / .14); box-shadow: inset 0 0 0 1px var(--color-accent2), 0 0 1.2rem rgb(18 231 255 / .25); }
.now-acts button:hover { background: rgb(18 231 255 / .32); }
.percent { display: block; margin-top: .6rem; font: 700 clamp(2rem, 8cqw, 4.6rem)/1 var(--font-display); color: #fff04a; text-shadow: 0 0 2rem rgb(255 240 74 / .6); font-variant-numeric: tabular-nums; }

.songs { grid-area: songs; display: flex; flex-direction: column; min-height: 0; padding: 1.1rem .5rem 0 1.15rem; border-radius: 1.4rem; }
.songs header { padding-right: .65rem; margin-bottom: .6rem; }
.songs h2 { font: 600 1.12rem/1.2 var(--font-display); }
.songs header input { max-width: 13rem; padding-block: .45rem; }
.list { flex: 1; overflow-y: auto; min-height: 0; padding: 0 .4rem .8rem 0; scrollbar-gutter: stable; }
.empty { padding: 2rem 0; color: var(--color-text-dim); }
.song { display: grid; grid-template-columns: 4.75rem minmax(0, 1fr); gap: .95rem; padding: .65rem; border-radius: 1rem; transition: background .2s, box-shadow .2s; }
.song.making { grid-template-columns: 4.75rem minmax(0, 1fr) auto; align-items: center; }
.song:hover { background: rgb(122 100 255 / .12); }
.song.current { background: linear-gradient(90deg, rgb(18 231 255 / .16), rgb(255 47 196 / .08)); box-shadow: inset 0 0 0 1px rgb(18 231 255 / .4); }
.art { position: relative; width: 4.75rem; height: 4.75rem; border-radius: .85rem; overflow: hidden; flex: none; box-shadow: 0 0 0 1px rgb(160 140 255 / .35); transition: box-shadow .25s, transform .25s; }
button.art:hover, .song.current .art { box-shadow: 0 0 0 1px #12e7ff, 0 0 1.5rem rgb(18 231 255 / .55); }
button.art:hover { transform: scale(1.05); }
.art span { position: absolute; inset: 0; display: grid; place-items: center; background: rgb(5 3 15 / .5); color: #fff; opacity: 0; transition: opacity .2s; }
.art:hover span, .art:focus-visible span, .song.current .art span { opacity: 1; }
.pulse { background: linear-gradient(110deg, #150a33 30%, #ff2fc4 48%, #12e7ff 54%, #150a33 72%) 0 0 / 260% 100%; animation: sweep 1.7s linear infinite; }
@keyframes sweep { to { background-position: -260% 0; } }
.info { min-width: 0; }
.head { display: flex; align-items: center; gap: .6rem; }
.name { flex: 0 1 auto; field-sizing: content; min-width: 4rem; max-width: 100%; background: none; color: inherit; font-size: 1rem; font-weight: 700; line-height: 1.4; text-overflow: ellipsis; border-radius: .35rem; }
.name:hover { background: rgb(122 100 255 / .25); }
.best { flex: none; padding: .1rem .55rem; border-radius: 1rem; box-shadow: inset 0 0 0 1px #fff04a, 0 0 .9rem rgb(255 240 74 / .35); color: #fff04a; font-size: .73rem; font-weight: 600; }
.tags { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; color: var(--color-text-dim); font-size: .84rem; }
.meta { display: flex; flex-wrap: wrap; gap: .2rem 1rem; color: var(--color-text-dim); font-size: .79rem; font-variant-numeric: tabular-nums; }
.acts { display: flex; flex-wrap: wrap; white-space: nowrap; gap: .05rem; margin: .25rem 0 0 -.42rem; }
.acts button { padding: .22rem .42rem; border-radius: .5rem; font-size: .78rem; font-weight: 600; color: #b9b1e6; }
.acts button:hover, .acts button[aria-expanded='true'] { color: #fff; background: rgb(122 100 255 / .35); }
.acts .del:hover { background: rgb(255 60 90 / .3); }
.song pre { margin-top: .6rem; padding: .9rem; border-radius: .8rem; background: rgb(3 2 14 / .7); white-space: pre-wrap; font-family: inherit; font-size: .9rem; line-height: 1.6; }
.bar { height: .3rem; margin-top: .5rem; border-radius: 1rem; background: rgb(122 100 255 / .25); }
.bar i { display: block; height: 100%; border-radius: inherit; background: #fff04a; box-shadow: 0 0 .8rem #fff04a; transition: width .5s; }

.player { grid-area: player; display: flex; align-items: center; gap: 1.1rem; height: 4.9rem; margin-left: 1rem; padding: 0 1.3rem 0 .7rem; border-radius: 1.4rem; background: rgb(8 5 26 / .93); border: 1px solid rgb(18 231 255 / .35); box-shadow: 0 0 2.5rem rgb(18 231 255 / .14); }
.player strong { width: 12rem; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.art.mini { width: 3.5rem; height: 3.5rem; }
.ctl { display: flex; align-items: center; gap: .4rem; }
.ctl button { width: 2.3rem; height: 2.3rem; display: grid; place-items: center; border-radius: 50%; color: #d6d0f5; }
.ctl button:hover { color: #fff; background: rgb(122 100 255 / .3); }
.ctl button > svg[viewBox='0 0 24 24'] { width: 1.15rem; }
.ctl button path { fill: currentColor; stroke: currentColor; stroke-width: 2; stroke-linejoin: round; stroke-linecap: round; }
.ctl .pp { width: 3rem; height: 3rem; background: linear-gradient(135deg, #12b9e0, #7b4dff 55%, #e0219f); color: #fff; box-shadow: 0 0 1.6rem rgb(122 77 255 / .75); }
.ctl .pp:hover { background: linear-gradient(135deg, #3cd6f5, #9a74ff 55%, #ff4fc0); }
.clock { font-size: .84rem; color: #d6d0f5; font-variant-numeric: tabular-nums; }
.wave-box { flex: 1; min-width: 0; height: 2.9rem; }
:is(a, button, summary):focus-visible, .name:focus-visible { outline: 2px solid #fff; outline-offset: 2px; }

/* Full screen: only the light, the song and its words. */
.studio.cinema { grid-template-columns: minmax(0, 1fr); grid-template-rows: minmax(0, 1fr) auto; grid-template-areas: "stage" "player"; padding-left: 1rem; }
.cinema :is(.rail, .create, .songs) { display: none; }
.cinema .player { margin-left: 0; }
.cinema .stage { grid-template-columns: minmax(0, 1fr) minmax(0, auto); grid-template-rows: minmax(0, 1fr) auto; justify-items: center; }
.cinema .core-box { height: min(74cqh, 60cqw); align-self: end; }
.cinema .now { grid-row: 2; text-align: center; padding: 0 0 1.5rem; }
.cinema .now p { margin-inline: auto; -webkit-line-clamp: 2; }
.cinema .now-acts { justify-content: center; }
.cinema-lyrics { grid-column: 2; grid-row: 1 / 3; align-self: stretch; width: min(30rem, 34cqw); padding: 3rem 2.5rem 3rem 3rem; overflow-y: auto; background: linear-gradient(90deg, transparent, rgb(5 3 15 / .72) 30%); border-radius: 1.4rem; white-space: pre-wrap; font-family: inherit; font-size: 1.15rem; line-height: 1.75; color: #ece8ff; text-shadow: 0 0 .8rem #05030f, 0 0 .3rem #05030f; }

/* Room to spare: the core takes the centre at full height, the songs their own column. */
@media (min-width: 100rem) {
  .studio:not(.cinema) { grid-template-columns: 5.75rem 25rem minmax(0, 1fr) 32.5rem; grid-template-rows: minmax(0, 1fr) auto; grid-template-areas: "rail create stage songs" "player player player player"; }
  .studio:not(.cinema) .stage { grid-template-columns: minmax(0, 1fr); grid-template-rows: minmax(0, 1fr) auto; justify-items: center; }
  .studio:not(.cinema) .core-box { height: min(68cqh, 94cqw); align-self: end; }
  .studio:not(.cinema) .now { text-align: center; padding: 0 1rem 2.5rem; min-height: 13rem; }
  .studio:not(.cinema) .now p { margin-inline: auto; }
  .studio:not(.cinema) .now-acts { justify-content: center; }
}
@media (max-width: 66rem) {
  .studio:not(.cinema) { grid-template-columns: 5rem 20.5rem minmax(0, 1fr); gap: .75rem; }
  .player strong { width: 8rem; }
  .now p { -webkit-line-clamp: 2; }
}
@media (max-width: 48rem) {
  .studio:not(.cinema) { display: flex; flex-direction: column; height: auto; min-height: 100svh; padding: .75rem .75rem 6.5rem; overflow: visible; }
  .rail { flex-direction: row; gap: .5rem; }
  .rail nav { display: flex; overflow-x: auto; }
  .effects { margin: 0; }
  .stage { order: -1; height: 14rem; width: 100%; }
  .rail { order: -2; }
  .player { position: fixed; inset: auto .75rem .75rem; margin: 0; z-index: 5; }
  .player strong, .player .clock, .player .art { display: none; }
}
:global([data-fx='off'] .studio *) { animation: none !important; transition: none !important; }
</style>
