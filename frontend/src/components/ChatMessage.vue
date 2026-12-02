<script setup>
import { computed } from 'vue'
import DOMPurify from 'dompurify'
import { marked } from 'marked'

const props = defineProps({
  message: { type: Object, required: true },
})

// `marked` passes raw inline HTML through untouched and, in LLM mode, the answer
// is influenced by user input. Sanitize the rendered HTML with DOMPurify before
// it reaches `v-html` (HTML profile only: no SVG/MathML, no event handlers and
// no `javascript:` URLs). Markdown rendering is preserved, only pruned.
const SANITIZE_OPTIONS = {
  USE_PROFILES: { html: true },
  FORBID_TAGS: ['style', 'form', 'input', 'button', 'iframe'],
  FORBID_ATTR: ['style'],
}

const html = computed(() =>
  DOMPurify.sanitize(marked.parse(props.message.text || '', { breaks: true }), SANITIZE_OPTIONS),
)
</script>

<template>
  <div class="d-flex mb-3" :class="message.role === 'user' ? 'justify-end' : 'justify-start'">
    <v-sheet
      :color="message.role === 'user' ? 'primary' : 'surface'"
      :class="message.role === 'user' ? 'text-white' : 'text-dark'"
      class="pa-3 message-bubble"
      elevation="1"
      rounded="lg"
      max-width="85%"
    >
      <div v-if="message.role === 'user'" class="text-body-2">
        {{ message.text }}
      </div>
      <!-- Sanitized above with DOMPurify, never raw API/LLM output. -->
      <!-- eslint-disable-next-line vue/no-v-html -->
      <div v-else class="markdown text-body-2" v-html="html" />
      <div v-if="message.mode && message.mode !== 'error'" class="text-caption opacity-70 mt-1">
        {{ message.mode === 'llm' ? 'Asistente LLM' : 'Asistente (modo sin conexión)' }}
      </div>
    </v-sheet>
  </div>
</template>

<style scoped>
.message-bubble {
  white-space: normal;
}
.markdown :deep(p) {
  margin-bottom: 0.5em;
}
.markdown :deep(p:last-child) {
  margin-bottom: 0;
}
.markdown :deep(strong) {
  font-weight: 600;
}
</style>
