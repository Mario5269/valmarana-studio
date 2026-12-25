import { apiFetch, apiJson } from './http'

export interface LyricistState {
  available: boolean
  models: { name: string; bytes: number }[]
  /** The model that writes. */
  model: string | null
}

export interface WrittenSong {
  title: string
  style: string
  bpm: number | null
  key: string
  lyrics: string
  model: string
}

export const getLyricist = () => apiFetch<LyricistState>('/api/lyricist')
export const chooseLyricist = (model: string) => apiJson<LyricistState>('/api/lyricist', { model }, 'PUT')
export const writeSong = (idea: { idea: string; language: string; style: string; voice: string }) => apiJson<WrittenSong>('/api/lyricist/write', idea)
