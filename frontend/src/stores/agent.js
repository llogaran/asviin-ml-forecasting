import { defineStore } from 'pinia'
import client from '../api/client'

// Chat history lives in Pinia so the manager can leave the view and come back
// without losing the conversation.
export const useAgent = defineStore('agent', {
  state: () => ({
    messages: [],
    sending: false,
  }),
  getters: {
    lastAssistantMessage: (state) =>
      [...state.messages].reverse().find((m) => m.role === 'assistant'),
  },
  actions: {
    async ask(question) {
      const text = (question || '').trim()
      if (!text || this.sending) return
      this.messages.push({ role: 'user', text })
      this.sending = true
      try {
        const response = await client.post('/agent/chat', { question: text })
        this.messages.push({
          role: 'assistant',
          text: response.data.answer,
          mode: response.data.mode,
        })
      } catch {
        this.messages.push({
          role: 'assistant',
          text: 'Lo siento, no pude consultar el inventario en este momento. Intenta de nuevo.',
          mode: 'error',
        })
      } finally {
        this.sending = false
      }
    },
    reset() {
      this.messages = []
    },
  },
})
