<script setup lang="ts">
// The footer: who made it, the app's promise (generation runs on this computer) and the licenses,
// which the user otherwise never sees - the YuE2-3B weights are non-commercial, and the license of a
// generated track is the model's, not Remiqora's.
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { useSettingsStore } from '../../stores/settings'
import { useSystemStore } from '../../stores/system'
import HelpModal from './HelpModal.vue'

const { t } = useI18n()
const settings = useSettingsStore()
const system = useSystemStore()
const open = ref(false)
const resources = computed(() => system.resourcesCurrent ? system.resources : null)
const packages = computed(() => resources.value?.package_sensors)
const componentWatts = computed(() => {
  const sample = packages.value
  return sample?.cpu_watts != null && sample.gpu_watts != null
    ? sample.cpu_watts + sample.gpu_watts
    : null
})
const sensorFormat = new Intl.NumberFormat('it-IT', { maximumFractionDigits: 1 })

function sensorLabel(value: number | null | undefined, unit: string): string {
  return value == null ? 'n.d.' : `${sensorFormat.format(value)} ${unit}`
}

interface LicenseRow {
  name: string
  license: string
  url: string
  note: string
}

const rows: LicenseRow[] = [
  { name: 'Remiqora', license: 'MIT', url: 'https://github.com/inikolax/remiqora/blob/master/LICENSE', note: 'footer.remiqoraNote' },
  { name: 'ACE-Step 1.5', license: 'MIT', url: 'https://github.com/ace-step/ACE-Step-1.5', note: 'footer.aceNote' },
  { name: 'YuE2-3B', license: 'CC BY-NC 4.0', url: 'https://creativecommons.org/licenses/by-nc/4.0/', note: 'footer.yueNote' },
  { name: 'audio.cpp', license: 'Apache-2.0', url: 'https://github.com/0xShug0/audio.cpp', note: 'footer.audiocppNote' },
  { name: 'Demucs', license: 'MIT', url: 'https://github.com/adefossez/demucs', note: 'footer.demucsNote' },
  { name: 'FFmpeg', license: 'GPL', url: 'https://ffmpeg.org/legal.html', note: 'footer.ffmpegNote' },
]
</script>

<template>
  <footer class="border-t-2 border-accent2 bg-bg">
    <div class="mx-auto flex w-full max-w-7xl flex-wrap items-center justify-center gap-3 px-4 py-4 text-xs text-text-dim sm:justify-start sm:gap-x-6 sm:px-6">
      <div class="flex items-center gap-2">
        <span aria-hidden="true" class="valmarana-mark flex h-5 w-5 shrink-0 items-center justify-center rounded-sm font-extrabold">V</span>
        <span class="font-medium text-text [overflow-wrap:anywhere]">Valmarana Studio AI Music Generator progetto di Luise Mario mario.luise@aol.com</span>
      </div>

      <div class="flex flex-wrap items-center justify-center gap-x-4 gap-y-1 sm:me-auto">
        <span class="flex items-center gap-1.5" :title="t('footer.localHint')">
          <svg viewBox="0 0 24 24" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
            <path d="M12 3l7 3v5c0 4.5-3 8.5-7 10-4-1.5-7-5.5-7-10V6l7-3ZM9 12l2 2 4-4" />
          </svg>
          {{ t('footer.local') }}
        </span>
      </div>

      <button type="button" class="py-1.5 hover:text-text" :title="t('footer.artistEdit')" @click="settings.openDialog()">
        {{ t('footer.artist') }}: <span :class="settings.artist ? 'text-text' : 'text-text-dim'">{{ settings.artist || t('footer.artistUnset') }}</span> ✎
      </button>
      <a href="#" class="py-1.5 text-accent1 hover:underline" @click.prevent="open = true">{{ t('footer.licenses') }}</a>
    </div>

    <dl lang="it" aria-label="Sensori hardware" class="mx-auto flex w-full max-w-7xl flex-wrap items-center justify-center gap-x-5 gap-y-2 border-t border-border/60 px-4 py-2.5 text-xs text-text-dim sm:justify-start sm:px-6">
      <div class="flex items-baseline gap-2" title="Temperatura CPU Package da LibreHardwareMonitor">
        <dt>Temperatura CPU</dt>
        <dd class="font-semibold tabular-nums text-accent2">{{ sensorLabel(packages?.cpu_temp, '°C') }}</dd>
      </div>
      <div class="flex items-baseline gap-2" title="Temperatura della scheda NVIDIA">
        <dt>Temperatura GPU</dt>
        <dd class="font-semibold tabular-nums text-accent2">{{ sensorLabel(resources?.vram?.temp, '°C') }}</dd>
      </div>
      <div class="flex items-baseline gap-2" title="Somma dei sensori CPU Package e GPU Package">
        <dt>Potenza CPU + GPU</dt>
        <dd class="font-semibold tabular-nums text-accent2">{{ sensorLabel(componentWatts, 'W') }}</dd>
      </div>
    </dl>

    <HelpModal :open="open" :title="t('footer.licenses')" @close="open = false">
      <p>{{ t('footer.licensesIntro') }}</p>
      <table class="w-full border-collapse text-xs">
        <tbody class="align-top">
          <tr v-for="r in rows" :key="r.name" class="border-b border-border/60">
            <td class="w-1/3 py-2 pe-3 font-medium text-text">{{ r.name }}</td>
            <td class="py-2">
              <a :href="r.url" target="_blank" rel="noopener" class="text-accent1 hover:underline">{{ r.license }}</a>
              <span class="mt-1 block">{{ t(r.note) }}</span>
            </td>
          </tr>
        </tbody>
      </table>
      <p>{{ t('footer.responsibility') }}</p>
    </HelpModal>
  </footer>
</template>
