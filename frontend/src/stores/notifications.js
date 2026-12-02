import { defineStore } from 'pinia'

// Global snackbar queue: the API interceptor and the views push toasts here.
export const useNotifications = defineStore('notifications', {
  state: () => ({
    queue: [],
    current: null,
    visible: false,
  }),
  actions: {
    push({ text, color = 'info' }) {
      this.queue.push({ text, color, id: Date.now() + Math.random() })
      if (!this.visible) this.next()
    },
    next() {
      this.current = this.queue.shift() || null
      this.visible = Boolean(this.current)
    },
    dismiss() {
      this.visible = false
      this.current = null
      if (this.queue.length) {
        setTimeout(() => this.next(), 150)
      }
    },
  },
})
