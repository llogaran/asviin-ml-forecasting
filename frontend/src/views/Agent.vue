<script setup>
import { computed, nextTick, onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { useAgent } from '../stores/agent'
import { useDashboard } from '../stores/dashboard'
import ChatMessage from '../components/ChatMessage.vue'
import { CHAT_UNAVAILABLE_TEXT, DEMO_BADGE_TEXT, isDemoChatEnabled } from '../utils/demo'

const agent = useAgent()
const dashboard = useDashboard()
const route = useRoute()
const question = ref('')
const list = ref(null)
// Avoid flashing the locked state before the diagnosis arrives on direct nav.
const checking = ref(!dashboard.loaded)

const suggestions = [
  '¿Cuánto debo pedir del SKU P-001 en B-01?',
  'Pronóstico de P-018 (impermeabilizante)',
  '¿Qué productos tienen riesgo de quiebre?',
]

// D4: the demo dataset is the only tenant wired to the assistant. Private
// tenants see the implementation-phase notice instead of a chat input.
const chatEnabled = computed(() => isDemoChatEnabled(dashboard.summary, dashboard.businessId))

function scrollToBottom() {
  nextTick(() => {
    const element = list.value?.$el || list.value
    if (element) element.scrollTop = element.scrollHeight
  })
}

async function send() {
  if (!chatEnabled.value) return
  const text = question.value.trim()
  if (!text) return
  question.value = ''
  await agent.ask(text)
  scrollToBottom()
}

async function askSuggestion(suggestion) {
  if (!chatEnabled.value || agent.sending) return
  await agent.ask(suggestion)
  scrollToBottom()
}

// The dashboard's "Pregunta a Cabal" box lands here with ?q=…
onMounted(async () => {
  if (!dashboard.loaded && !dashboard.loading) {
    await dashboard.fetchDiagnosis()
  }
  checking.value = false
  scrollToBottom()
  const preset = route.query.q
  if (preset && chatEnabled.value && !agent.sending) {
    await agent.ask(String(preset))
    scrollToBottom()
  }
})

watch(
  () => agent.messages.length,
  () => scrollToBottom(),
)
</script>

<template>
  <div
    v-if="dashboard.loading || checking"
    class="d-flex flex-column align-center justify-center fill-height"
  >
    <v-progress-circular indeterminate color="primary" size="40" />
    <p class="text-body-2 mt-4">Verificando el conjunto de datos…</p>
  </div>

  <div v-else-if="chatEnabled" class="chat d-flex flex-column fill-height">
    <div class="demo-banner px-4 pt-3">
      <v-chip color="info" variant="tonal" size="small" prepend-icon="mdi-flask-outline">
        {{ DEMO_BADGE_TEXT }}
      </v-chip>
    </div>
    <div ref="list" class="chat-log flex-grow-1 pa-4">
      <div v-if="!agent.messages.length" class="text-center pa-8">
        <v-icon icon="mdi-robot-outline" size="56" color="primary" />
        <p class="text-h6 mt-2">Hola, soy Cabal</p>
        <p class="text-body-2 text-medium-emphasis">
          Pregúntame sobre tu inventario: cuánto pedir, qué se agota, cómo va la demanda.
        </p>
        <p class="text-caption text-primary mt-1">El inventario exacto. Tu dinero en su lugar.</p>
        <div class="d-flex flex-wrap justify-center ga-2 mt-4">
          <v-chip
            v-for="suggestion in suggestions"
            :key="suggestion"
            class="suggestion-chip"
            link
            color="primary"
            variant="tonal"
            @click="askSuggestion(suggestion)"
          >
            {{ suggestion }}
          </v-chip>
        </div>
      </div>
      <ChatMessage v-for="(message, index) in agent.messages" :key="index" :message="message" />
      <div v-if="agent.sending" class="d-flex mb-3">
        <v-sheet class="pa-3" elevation="1" rounded="lg">
          <v-progress-circular indeterminate size="20" width="2" color="primary" class="mr-2" />
          <span class="text-body-2 text-medium-emphasis">Consultando el inventario…</span>
        </v-sheet>
      </div>
    </div>

    <v-divider />
    <div class="pa-4 chat-input">
      <v-text-field
        v-model="question"
        label="Escribe tu pregunta…"
        variant="outlined"
        density="comfortable"
        hide-details
        append-inner-icon="mdi-send"
        :disabled="agent.sending"
        @keyup.enter="send"
        @click:append-inner="send"
      />
    </div>
  </div>

  <v-card v-else class="assistant-locked pa-6 text-center">
    <v-icon icon="mdi-robot-off-outline" size="52" color="secondary" />
    <h1 class="text-h6 mt-3">Asistente Cabal</h1>
    <p class="text-body-2 text-medium-emphasis mt-2 mb-0">
      {{ CHAT_UNAVAILABLE_TEXT }}. Mientras tanto, consulta tu panel de reabasto.
    </p>
    <v-btn v-if="!dashboard.summary" color="primary" class="mt-4" to="/onboarding">
      Subir mis datos
    </v-btn>
    <v-btn v-else color="primary" class="mt-4" to="/">Ir al panel</v-btn>
  </v-card>
</template>

<style scoped>
.chat {
  max-width: 900px;
  margin: 0 auto;
  width: 100%;
}
.chat-log {
  overflow-y: auto;
}
.chat-input :deep(.v-field) {
  border-radius: 9999px;
}
.assistant-locked {
  max-width: 560px;
  margin: 0 auto;
}
.demo-banner {
  flex: 0 0 auto;
}
.suggestion-chip {
  max-width: 100%;
  height: auto !important;
  white-space: normal;
}
.suggestion-chip :deep(.v-chip__content) {
  white-space: normal;
  overflow-wrap: anywhere;
  padding-block: 4px;
  text-align: left;
}

@media (max-width: 600px) {
  .demo-banner {
    padding-inline: 8px !important;
    padding-top: 8px !important;
  }
  .chat-log {
    padding: 8px !important;
  }
  .chat-input {
    padding: 8px !important;
  }
}
</style>
