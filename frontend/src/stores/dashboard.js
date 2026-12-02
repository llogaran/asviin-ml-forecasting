import { defineStore } from 'pinia'
import client from '../api/client'

const STORAGE_KEY = 'soberana.businessId'

// Executive dashboard state: which tenant we are looking at plus its
// diagnosis summary and weekly replenishment table.
export const useDashboard = defineStore('dashboard', {
  state: () => ({
    businessId: localStorage.getItem(STORAGE_KEY) || 'demo',
    summary: null,
    recommendations: [],
    loading: false,
    loaded: false,
    error: null,
  }),
  actions: {
    setBusiness(id) {
      this.businessId = id || 'demo'
      localStorage.setItem(STORAGE_KEY, this.businessId)
      this.loaded = false
    },
    async fetchDiagnosis() {
      this.loading = true
      this.error = null
      try {
        const [summary, recommendations] = await Promise.all([
          client.get('/diagnosis/summary', { params: { business_id: this.businessId } }),
          client.get('/diagnosis/recommendations', { params: { business_id: this.businessId } }),
        ])
        this.summary = summary.data
        this.recommendations = recommendations.data.recommendations || []
        this.businessId = summary.data.business_id || this.businessId
        this.loaded = true
      } catch {
        this.error = 'No se pudo cargar el diagnóstico.'
        this.summary = null
        this.recommendations = []
      } finally {
        this.loading = false
      }
    },
    // The "Exportar" button: POST the PDF and hand the blob to the browser.
    async downloadPdf() {
      const response = await client.post(
        '/diagnosis/pdf',
        { businessId: this.businessId },
        { responseType: 'blob' },
      )
      const url = URL.createObjectURL(response.data)
      const link = document.createElement('a')
      link.href = url
      link.download = 'diagnostico-soberana.pdf'
      document.body.appendChild(link)
      link.click()
      link.remove()
      URL.revokeObjectURL(url)
    },
  },
})
