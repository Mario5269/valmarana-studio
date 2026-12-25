import type { GenerateMusicRequest } from '../api/aceStep'

export type QualityId = 'fast' | 'high' | 'max'

export interface QualityPreset {
  id: QualityId
  label: string
  hint: string
  model: string
  steps: number
  bytes: number
}

export const QUALITY_PRESETS: QualityPreset[] = [
  { id: 'fast', label: 'Rapida', hint: 'Per provare un’idea', model: 'acestep-v15-turbo', steps: 8, bytes: 0 },
  { id: 'high', label: 'Alta', hint: 'Voce e strumenti più curati', model: 'acestep-v15-sft', steps: 50, bytes: 4_790_000_000 },
  { id: 'max', label: 'XL', hint: 'Il modello audio più grande', model: 'acestep-v15-xl-turbo', steps: 8, bytes: 19_950_000_000 },
]

/** Diffusion steps a model needs. The API's own default is 8 for every model, which only suits the turbo ones. */
export function stepsFor(model: string | undefined): number {
  return !model || /turbo/i.test(model) ? 8 : 50
}

/**
 * What every song request needs and the API leaves off: the composer (`thinking`), the steps of the model that runs,
 * and a lossless file (the API's MP3 is 128 kbps). A value the caller set is kept.
 */
export function withSongDefaults(req: GenerateMusicRequest, defaultModel: string | undefined, composerAvailable: boolean): GenerateMusicRequest {
  const out = { ...req }
  if (out.inference_steps == null) out.inference_steps = stepsFor(out.model || defaultModel)
  if (out.thinking == null && composerAvailable && (!out.task_type || out.task_type === 'text2music')) out.thinking = true
  if (!out.audio_format) out.audio_format = 'flac'
  return out
}

/** A song's title: the first line of the chorus (that is where the hook is), else the first sung line. */
export function titleFromLyrics(lyrics: string): string {
  const lines = lyrics.split(/\r?\n/).map((l) => l.trim())
  const chorus = lines.findIndex((l) => /^\[(chorus|ritornello|hook|refrain)/i.test(l))
  const sung = (from: number) => lines.slice(from).find((l) => l && !l.startsWith('[') && !/^\(.*\)$/.test(l))
  const line = (chorus >= 0 && sung(chorus + 1)) || sung(0) || ''
  const clean = line.replace(/\([^)]*\)/g, '').replace(/[,.;:!?…\s]+$/, '').trim()
  if (clean.length <= 42) return clean
  const cut = clean.slice(0, 42)
  return cut.slice(0, cut.lastIndexOf(' ') > 15 ? cut.lastIndexOf(' ') : 42).replace(/[,;:\s]+$/, '')
}
