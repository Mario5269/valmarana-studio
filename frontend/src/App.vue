<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watchEffect } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute } from 'vue-router'
import { useOrchestratorStore } from './stores/orchestrator'
import { useSystemStore } from './stores/system'
import { useFeaturesStore } from './stores/features'
import AppFooter from './components/shared/AppFooter.vue'
import AppHeader from './components/shared/AppHeader.vue'
import ArtistDialog from './components/shared/ArtistDialog.vue'
import FiberBackdrop from './components/fx/FiberBackdrop.vue'
import BootIntro from './components/fx/BootIntro.vue'
import { useSettingsStore } from './stores/settings'

const orchestrator = useOrchestratorStore()
const system = useSystemStore()
const features = useFeaturesStore()
const settings = useSettingsStore()
const { t } = useI18n()
const route = useRoute()
// The editor is a workspace (route meta): the full window width and, from lg up, exactly one screen high, so the
// timeline and the AI panel scroll inside it and the mixer stays in view. No footer there.
const workspace = computed(() => route.meta.workspace === true)
const maestro = computed(() => route.name === 'home')
// The opening plays once per launch of the app, not on every reload of the page.
const INTRO = 'valmarana.intro'
const intro = ref(!sessionStorage.getItem(INTRO))
const booting = ref(intro.value)
function introDone() {
  sessionStorage.setItem(INTRO, 'seen')
  booting.value = false
  setTimeout(() => { intro.value = false }, 1000)
}

watchEffect(() => {
  document.title = maestro.value ? 'Valmarana Studio — AI Music Generator' : `Valmarana Studio — ${t('header.tagline')}`
})

onMounted(() => {
  orchestrator.startPolling()
  system.startPolling()
  void features.refresh()
  void settings.load()
})
onBeforeUnmount(() => {
  orchestrator.stopPolling()
  system.stopPolling()
})
</script>

<template>
  <FiberBackdrop v-if="!workspace" :quiet="!maestro" />
  <BootIntro v-if="intro" @done="introDone" />
  <div class="flex min-h-[100svh] flex-1 flex-col" :class="[workspace && 'lg:h-[100svh] lg:min-h-0 lg:flex-none', intro && 'app-enter', booting && 'app-wait']" :inert="booting">
    <AppHeader v-if="!maestro" />
    <main :class="workspace ? 'flex min-h-0 w-full flex-1 flex-col' : maestro ? 'w-full flex-1' : 'mx-auto w-full max-w-7xl flex-1 px-4 py-6 sm:px-6'">
      <router-view v-slot="{ Component }">
        <Transition name="fade" mode="out-in">
          <component :is="Component" />
        </Transition>
      </router-view>
    </main>
    <AppFooter v-if="!workspace && !maestro" />
  </div>
  <ArtistDialog />
</template>

<style>
.app-enter { transition: opacity .7s ease, transform 1s cubic-bezier(.16, .9, .25, 1); }
.app-wait { opacity: 0; transform: scale(.94); }
</style>
