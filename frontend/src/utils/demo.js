// The demo dataset is the only tenant wired to the chat agent (D4). Private
// tenants get the assistant during the implementation phase, so these helpers
// gate the UI without ever making the chat tenant-aware.
export const DEMO_BUSINESS_IDS = ['demo', 'BIZ-001']
export const DEMO_BADGE_TEXT = 'Demostración con datos de ejemplo'
export const CHAT_UNAVAILABLE_TEXT = 'Asistente disponible en fase de implementación'

export function isDemoBusiness(businessId) {
  return DEMO_BUSINESS_IDS.includes(String(businessId ?? '').trim())
}

// Chat is enabled only when the loaded panel is the demo dataset. Without a
// loaded diagnosis there is no dataset to answer questions about.
export function isDemoChatEnabled(summary, businessId) {
  if (!summary) return false
  return isDemoBusiness(summary.business_id || businessId)
}
