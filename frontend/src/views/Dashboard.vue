<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { useDashboard } from '../stores/dashboard'
import { useAgent } from '../stores/agent'
import { useNotifications } from '../stores/notifications'
import KpiCard from '../components/KpiCard.vue'
import { CHAT_UNAVAILABLE_TEXT, DEMO_BADGE_TEXT, isDemoChatEnabled } from '../utils/demo'

const router = useRouter()
const dashboard = useDashboard()
const agent = useAgent()
const notifications = useNotifications()
const question = ref('')
const exporting = ref(false)

onMounted(() => {
  if (!dashboard.loaded) dashboard.fetchDiagnosis()
})

const summary = computed(() => dashboard.summary)

// D4: only the demo dataset has the assistant wired; private tenants keep the
// question box hidden until the implementation phase.
const chatEnabled = computed(() => isDemoChatEnabled(summary.value, dashboard.businessId))

const criticalSkus = computed(() => summary.value?.stockout_risk?.critical_sku_count ?? 0)
const criticalLabel = computed(
  () =>
    `${criticalSkus.value} ${criticalSkus.value === 1 ? 'SKU crítico' : 'SKUs críticos'} con quiebre inminente`,
)

const kpis = computed(() => {
  if (!summary.value) return []
  return [
    {
      title: 'Capital liberable',
      value: summary.value.dormant_capital?.money?.formatted || '$0.00 MXN',
      subtitle: `${summary.value.dormant_capital?.sku_count || 0} SKUs de baja rotación`,
      icon: 'mdi-currency-usd',
      color: 'secondary',
    },
    {
      title: 'Ventas recuperables / mes',
      value: summary.value.recoverable_sales?.money?.formatted || '$0.00 MXN',
      subtitle: 'por quiebres de los últimos 30 días',
      icon: 'mdi-trending-up',
      color: 'success',
    },
    {
      title: 'Quiebres evitados / mes',
      value: summary.value.stockout_risk?.lost_sales_money?.formatted || '$0.00 MXN',
      subtitle: criticalLabel.value,
      icon: 'mdi-alert',
      color: 'error',
    },
  ]
})

const alertIcons = {
  critical: { icon: 'mdi-alert-circle', color: 'error' },
  warning: { icon: 'mdi-alert', color: 'warning' },
  info: { icon: 'mdi-information-outline', color: 'info' },
}

function askAgent() {
  if (!chatEnabled.value) return
  const text = question.value.trim()
  if (!text) return
  agent.reset()
  router.push({ name: 'agente', query: { q: text } })
}

function order(row) {
  notifications.push({
    text: `Sugerencia registrada: pedir ${Math.ceil(row.suggested_units)} pzas de ${row.product_name} para ${row.branch_id}.`,
    color: 'success',
  })
}

async function exportPdf() {
  exporting.value = true
  try {
    await dashboard.downloadPdf()
    notifications.push({ text: 'Diagnóstico exportado como PDF.', color: 'success' })
  } catch {
    // El interceptor ya mostró el error.
  } finally {
    exporting.value = false
  }
}
</script>

<template>
  <!-- Estados: cargando / error / vacío / contenido -->
  <v-row v-if="dashboard.loading" justify="center" class="pa-10">
    <v-progress-circular indeterminate color="primary" size="48" />
    <p class="mt-4 text-body-2">Analizando tu inventario…</p>
  </v-row>

  <v-alert v-else-if="dashboard.error" type="error" variant="tonal" class="mb-4">
    {{ dashboard.error }}
    <template #append>
      <v-btn variant="text" @click="dashboard.fetchDiagnosis()"> Reintentar </v-btn>
    </template>
  </v-alert>

  <v-card v-else-if="!summary" class="empty-state pa-6 pa-sm-8 text-center mb-4">
    <v-icon icon="mdi-chart-box-outline" size="48" color="primary" />
    <p class="text-overline text-secondary mt-3 mb-1">Reabasto inteligente</p>
    <p class="empty-tagline text-h6 font-weight-bold text-primary mb-2">
      El inventario exacto. Tu dinero en su lugar.
    </p>
    <p class="text-body-2 text-medium-emphasis mb-0">
      Sube tu CSV o Excel de ventas para generar el diagnóstico de tu inventario.
    </p>
    <v-btn color="primary" class="mt-4" to="/onboarding">Subir CSV o Excel</v-btn>
  </v-card>

  <div v-else class="dashboard">
    <div class="dashboard-header mb-3">
      <div class="dashboard-heading">
        <h1 class="text-h6 font-weight-bold text-primary mb-1">
          {{ summary.business_name }}
        </h1>
        <p class="text-caption text-medium-emphasis mb-0">
          {{ summary.headline }}
        </p>
      </div>
      <v-btn
        class="export-btn"
        color="primary"
        prepend-icon="mdi-file-pdf-box"
        :loading="exporting"
        @click="exportPdf"
      >
        Exportar
      </v-btn>
    </div>

    <!-- Bloque 1: alertas de hoy -->
    <v-card class="mb-4">
      <v-card-title class="text-body-1">
        <v-icon icon="mdi-bell-ring-outline" class="mr-2" color="error" />
        Alertas de hoy
      </v-card-title>
      <v-card-text>
        <v-list v-if="summary.alerts.length" density="compact">
          <v-list-item v-for="(alert, index) in summary.alerts" :key="index">
            <template #prepend>
              <v-icon
                :icon="alertIcons[alert.severity]?.icon || 'mdi-information-outline'"
                :color="alertIcons[alert.severity]?.color || 'info'"
              />
            </template>
            <v-list-item-title class="text-body-2">
              {{ alert.message }}
            </v-list-item-title>
          </v-list-item>
        </v-list>
        <p v-else class="text-body-2 text-medium-emphasis mb-0">
          Sin alertas: ningún SKU en riesgo inmediato. 🎉
        </p>
      </v-card-text>
    </v-card>

    <!-- Bloque 2: KPIs en MXN -->
    <v-row class="mb-4">
      <v-col v-for="kpi in kpis" :key="kpi.title" cols="12" sm="4">
        <KpiCard v-bind="kpi" />
      </v-col>
    </v-row>

    <!-- Bloque 3: top productos a reabastecer -->
    <v-card class="mb-4">
      <v-card-title class="text-body-1">
        <v-icon icon="mdi-truck-delivery-outline" class="mr-2" color="primary" />
        Top 5 productos a reabastecer esta semana
      </v-card-title>
      <v-card-text>
        <v-table v-if="dashboard.recommendations.length" density="comfortable" class="reco-table">
          <thead>
            <tr>
              <th>SKU</th>
              <th>Producto</th>
              <th>Sucursal</th>
              <th class="text-right">Sugerido (pzas)</th>
              <th class="text-right">Cobertura (días)</th>
              <th class="text-right">Acción</th>
            </tr>
          </thead>
          <tbody>
            <tr
              v-for="row in dashboard.recommendations"
              :key="`${row.product_id}-${row.branch_id}`"
            >
              <td class="font-weight-medium">
                {{ row.product_id }}
              </td>
              <td>{{ row.product_name }}</td>
              <td>{{ row.branch_id }}</td>
              <td class="text-right font-weight-bold text-primary">
                {{ Math.ceil(row.suggested_units) }}
              </td>
              <td class="text-right">
                {{ row.days_of_cover == null ? '—' : Math.round(row.days_of_cover) }}
              </td>
              <td class="text-right">
                <v-btn size="small" color="primary" variant="tonal" @click="order(row)">
                  Pedir
                </v-btn>
              </td>
            </tr>
          </tbody>
        </v-table>
        <p v-else class="text-body-2 text-medium-emphasis mb-0">
          Ningún producto requiere reabasto esta semana.
        </p>
        <p class="text-caption text-medium-emphasis mt-3 mb-0">
          Cálculo con reglas de cobertura y rotación (medias móviles de 7, 30 y 90 días). El
          pronóstico con modelos se activa en la implementación con tu histórico completo.
        </p>
      </v-card-text>
    </v-card>

    <!-- Bloque 4: pregunta a Cabal -->
    <v-card>
      <v-card-title class="text-body-1">
        <v-icon icon="mdi-chat-question-outline" class="mr-2" color="primary" />
        Pregunta a Cabal
      </v-card-title>
      <v-card-text>
        <template v-if="chatEnabled">
          <div class="mb-3">
            <v-chip color="info" variant="tonal" size="small" prepend-icon="mdi-flask-outline">
              {{ DEMO_BADGE_TEXT }}
            </v-chip>
          </div>
          <v-text-field
            v-model="question"
            label="Ej. ¿cuánto debo pedir del SKU P-001 en B-01?"
            variant="outlined"
            density="comfortable"
            append-inner-icon="mdi-send"
            :loading="agent.sending"
            @keyup.enter="askAgent"
            @click:append-inner="askAgent"
          />
        </template>
        <v-alert
          v-else
          type="info"
          variant="tonal"
          density="compact"
          icon="mdi-clock-outline"
          class="mb-0"
        >
          {{ CHAT_UNAVAILABLE_TEXT }}.
        </v-alert>
      </v-card-text>
    </v-card>
  </div>
</template>

<style scoped>
.dashboard {
  max-width: 1000px;
  margin: 0 auto;
}
.dashboard-header {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}
.dashboard-heading {
  min-width: 0;
}
.empty-state {
  max-width: 640px;
  margin-inline: auto;
}
.empty-tagline {
  text-wrap: balance;
}
.reco-table :deep(.v-table__wrapper) {
  overflow-x: auto;
}
.reco-table :deep(table) {
  min-width: 720px;
}

@media (max-width: 600px) {
  .export-btn {
    width: 100%;
  }
}
</style>
