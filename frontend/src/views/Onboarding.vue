<script setup>
import { computed, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import Papa from 'papaparse'
import * as XLSX from 'xlsx'
import client from '../api/client'
import { useDashboard } from '../stores/dashboard'
import { useNotifications } from '../stores/notifications'

const router = useRouter()
const dashboard = useDashboard()
const notifications = useNotifications()

const step = ref(1)
const fileName = ref('')
const csvText = ref('')
const parsing = ref(false)
const sending = ref(false)
const dragOver = ref(false)

const columns = ref([])
const rawRows = ref([])

// Canonical fields the wizard can map, with Spanish labels and auto-guess hints.
const FIELDS = [
  { key: 'date', label: 'Fecha de venta', required: true, hints: ['fecha', 'date', 'dia'] },
  {
    key: 'product_id',
    label: 'SKU / Producto',
    required: true,
    hints: ['sku', 'producto', 'codigo', 'product', 'clave', 'articulo'],
  },
  {
    key: 'branch_id',
    label: 'Sucursal',
    required: true,
    hints: ['sucursal', 'branch', 'tienda', 'sede'],
  },
  {
    key: 'units_sold',
    label: 'Unidades vendidas',
    required: true,
    hints: ['unidad', 'cantidad', 'qty', 'cantidad', 'piezas', 'pzas'],
  },
  {
    key: 'stock_on_hand',
    label: 'Existencia / stock',
    required: false,
    hints: ['existencia', 'stock', 'inventario'],
  },
  {
    key: 'unit_price_mxn',
    label: 'Precio unitario (MXN)',
    required: false,
    hints: ['precio', 'price', 'venta', 'monto'],
  },
  {
    key: 'unit_cost_mxn',
    label: 'Costo unitario (MXN)',
    required: false,
    hints: ['costo', 'cost'],
  },
  {
    key: 'category',
    label: 'Categoría',
    required: false,
    hints: ['categoria', 'category', 'linea'],
  },
  {
    key: 'lead_time_days',
    label: 'Días de entrega (proveedor)',
    required: false,
    hints: ['entrega', 'lead', 'plazo', 'dias'],
  },
  {
    key: 'product_name',
    label: 'Nombre del producto',
    required: false,
    hints: ['nombre', 'name', 'descripcion'],
  },
]

const mapping = reactive(Object.fromEntries(FIELDS.map((f) => [f.key, null])))
const tenant = reactive({ businessId: 'mi-negocio', businessName: '' })

const CSV_PATTERN = /\.csv$/i
const EXCEL_PATTERN = /\.(xlsx|xls)$/i
const EXCEL_MIME_TYPES = [
  'application/vnd.ms-excel',
  'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
]

function isCsvFile(file) {
  return CSV_PATTERN.test(file.name) || file.type === 'text/csv'
}

function isExcelFile(file) {
  return EXCEL_PATTERN.test(file.name) || EXCEL_MIME_TYPES.includes(file.type)
}

// Excel is read from the first sheet only and converted to CSV, so the rest of
// the wizard keeps using the same PapaParse pipeline as a native CSV upload.
async function fileToCsv(file) {
  if (isCsvFile(file)) {
    return (await file.text()).replace(/^\uFEFF/, '')
  }
  const buffer = await file.arrayBuffer()
  const workbook = XLSX.read(buffer, { type: 'array' })
  const sheetName = workbook.SheetNames?.[0]
  if (!sheetName) return ''
  return XLSX.utils
    .sheet_to_csv(workbook.Sheets[sheetName], { blankrows: false })
    .replace(/^\uFEFF/, '')
}

const requiredComplete = computed(() =>
  FIELDS.filter((f) => f.required).every((f) => mapping[f.key]),
)

const previewRows = computed(() => {
  if (!columns.value.length || !requiredComplete.value) return []
  return rawRows.value.slice(0, 5).map((row) => {
    const mapped = {}
    for (const field of FIELDS) {
      const column = mapping[field.key]
      mapped[field.label] = column ? row[column] : '—'
    }
    return mapped
  })
})

const previewLabels = computed(() => FIELDS.map((f) => f.label))

function guessMapping() {
  for (const field of FIELDS) {
    mapping[field.key] =
      columns.value.find((column) =>
        field.hints.some((hint) => column.toLowerCase().includes(hint)),
      ) || null
  }
}

async function handleFile(file) {
  if (!file) return
  if (!isCsvFile(file) && !isExcelFile(file)) {
    notifications.push({
      text: 'Formato no compatible. Sube un archivo CSV o Excel (.csv, .xlsx, .xls).',
      color: 'warning',
    })
    return
  }
  parsing.value = true
  fileName.value = ''
  csvText.value = ''
  columns.value = []
  rawRows.value = []
  try {
    const text = (await fileToCsv(file)).trim()
    if (!text) {
      notifications.push({
        text: isCsvFile(file)
          ? 'El archivo CSV está vacío. Revisa que tenga encabezados y datos.'
          : 'La primera hoja del archivo de Excel está vacía. Revisa que tenga encabezados y datos.',
        color: 'warning',
      })
      return
    }
    fileName.value = file.name
    csvText.value = text
    const result = Papa.parse(text, {
      header: true,
      skipEmptyLines: true,
      transformHeader: (h) => h.trim(),
    })
    columns.value = (result.meta?.fields || []).filter((field) => String(field).trim() !== '')
    rawRows.value = result.data || []
    if (!columns.value.length) {
      notifications.push({
        text: 'No encontramos encabezados en la primera fila del archivo.',
        color: 'warning',
      })
      return
    }
    if (!rawRows.value.length) {
      notifications.push({
        text: 'El archivo solo tiene encabezados: agrega al menos una fila de ventas.',
        color: 'warning',
      })
      return
    }
    guessMapping()
    step.value = 2
  } catch {
    notifications.push({
      text: 'No se pudo leer el archivo. Verifica que sea un CSV o Excel válido y no esté dañado.',
      color: 'error',
    })
  } finally {
    parsing.value = false
  }
}

function onDrop(event) {
  dragOver.value = false
  const file = event.dataTransfer?.files?.[0]
  if (file) handleFile(file)
}

function onFileInput(files) {
  const file = files && files.length ? files[0] : files
  if (file) handleFile(file)
}

async function submit() {
  if (!requiredComplete.value || !tenant.businessName.trim()) {
    notifications.push({ text: 'Completa el mapeo y el nombre del negocio.', color: 'warning' })
    return
  }
  sending.value = true
  try {
    const payload = {
      business_id: tenant.businessId.trim(),
      business_name: tenant.businessName.trim(),
      csv: csvText.value,
      mapping: Object.fromEntries(
        FIELDS.filter((f) => mapping[f.key]).map((f) => [f.key, mapping[f.key]]),
      ),
    }
    const response = await client.post('/ingest', payload)
    const result = response.data
    dashboard.setBusiness(result.business_id)
    notifications.push({
      text: `Listo: ${result.rows_ingested} filas de ${result.date_start} a ${result.date_end}${
        result.rows_skipped ? ` (${result.rows_skipped} con errores, omitidas)` : ''
      }.`,
      color: 'success',
    })
    router.push('/')
  } catch {
    // The interceptor already toasted the Spanish error message.
  } finally {
    sending.value = false
  }
}

function restart() {
  step.value = 1
  fileName.value = ''
  csvText.value = ''
  columns.value = []
  rawRows.value = []
  for (const field of FIELDS) mapping[field.key] = null
}
</script>

<template>
  <v-stepper v-model="step" alt-labels class="onboarding-stepper">
    <v-stepper-header>
      <v-stepper-item :complete="step > 1" :value="1" title="Sube tu CSV o Excel" editable />
      <v-divider />
      <v-stepper-item :complete="step > 2" :value="2" title="Detectamos columnas" editable />
      <v-divider />
      <v-stepper-item :complete="step > 3" :value="3" title="Mapea los campos" editable />
      <v-divider />
      <v-stepper-item :value="4" title="Valida y envía" editable />
    </v-stepper-header>

    <v-stepper-window>
      <!-- Paso 1: carga -->
      <v-stepper-window-item :value="1">
        <v-card
          class="dropzone pa-6 pa-sm-10 text-center"
          :color="dragOver ? 'primary' : 'surface'"
          variant="outlined"
          @dragover.prevent="dragOver = true"
          @dragleave.prevent="dragOver = false"
          @drop.prevent="onDrop"
          @click="$refs.file.click()"
        >
          <v-icon icon="mdi-file-upload-outline" size="48" color="primary" />
          <div class="text-h6 mt-2 text-high-emphasis">
            Arrastra tu archivo CSV o Excel de ventas
          </div>
          <div class="text-body-2 text-medium-emphasis">o haz clic para seleccionarlo</div>
          <div class="text-caption text-medium-emphasis mt-2">
            Excel: usamos la primera hoja y los encabezados de la fila 1.
          </div>
          <input
            ref="file"
            type="file"
            accept=".csv,.xlsx,.xls"
            hidden
            @change="onFileInput($event.target.files)"
          />
        </v-card>
        <v-progress-linear v-if="parsing" indeterminate color="primary" class="mt-4" />
        <v-alert v-if="fileName" type="info" variant="tonal" class="mt-4" density="compact">
          Archivo cargado: <strong>{{ fileName }}</strong>
        </v-alert>
      </v-stepper-window-item>

      <!-- Paso 2: columnas detectadas -->
      <v-stepper-window-item :value="2">
        <p class="text-body-2 mb-4">
          Detectamos <strong>{{ columns.length }}</strong> columnas y
          <strong>{{ rawRows.length }}</strong> filas. Si subiste un Excel, leímos la primera hoja.
          Confirma que la vista previa se ve bien.
        </p>
        <div class="mb-4">
          <v-chip
            v-for="column in columns"
            :key="column"
            class="column-chip ma-1"
            size="small"
            label
          >
            {{ column }}
          </v-chip>
        </div>
        <v-table density="compact" class="preview-table">
          <thead>
            <tr>
              <th v-for="column in columns.slice(0, 8)" :key="column">
                {{ column }}
              </th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="(row, index) in rawRows.slice(0, 5)" :key="index">
              <td v-for="column in columns.slice(0, 8)" :key="column">
                {{ row[column] }}
              </td>
            </tr>
          </tbody>
        </v-table>
        <div class="action-row">
          <v-btn color="primary" class="mt-4" @click="step = 3"> Continuar al mapeo </v-btn>
        </div>
      </v-stepper-window-item>

      <!-- Paso 3: mapeo -->
      <v-stepper-window-item :value="3">
        <p class="text-body-2 mb-4">
          Relaciona cada campo del sistema con la columna de tu CSV. Los campos con
          <v-chip size="x-small" color="error" label> obligatorio </v-chip> son necesarios; los
          demás mejoran el diagnóstico.
        </p>
        <v-row>
          <v-col v-for="field in FIELDS" :key="field.key" cols="12" sm="6" md="4">
            <v-select
              v-model="mapping[field.key]"
              :items="columns"
              :label="field.label"
              :hint="field.required ? 'Obligatorio' : 'Opcional'"
              persistent-hint
              clearable
              density="comfortable"
              variant="outlined"
            />
          </v-col>
        </v-row>
        <div class="action-row">
          <v-btn color="primary" :disabled="!requiredComplete" class="mt-2" @click="step = 4">
            Ver vista previa
          </v-btn>
          <v-btn variant="text" class="mt-2" @click="restart"> Empezar de nuevo </v-btn>
        </div>
      </v-stepper-window-item>

      <!-- Paso 4: vista previa y envío -->
      <v-stepper-window-item :value="4">
        <p class="text-body-2 mb-4">Así se leerán tus primeras 5 filas:</p>
        <v-table density="compact" class="preview-table mb-6">
          <thead>
            <tr>
              <th v-for="label in previewLabels" :key="label">
                {{ label }}
              </th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="(row, index) in previewRows" :key="index">
              <td v-for="label in previewLabels" :key="label">
                {{ row[label] }}
              </td>
            </tr>
          </tbody>
        </v-table>

        <v-row>
          <v-col cols="12" sm="6">
            <v-text-field
              v-model="tenant.businessId"
              label="Identificador del negocio"
              hint="Letras, números y guiones. Ej. ferreteria-centro"
              persistent-hint
              variant="outlined"
              density="comfortable"
            />
          </v-col>
          <v-col cols="12" sm="6">
            <v-text-field
              v-model="tenant.businessName"
              label="Nombre comercial"
              hint="Aparecerá en tu panel y en el PDF"
              persistent-hint
              variant="outlined"
              density="comfortable"
            />
          </v-col>
        </v-row>

        <v-alert
          v-if="!requiredComplete"
          type="warning"
          variant="tonal"
          density="compact"
          class="mb-4"
        >
          Faltan campos obligatorios por mapear.
        </v-alert>

        <div class="action-row">
          <v-btn
            color="primary"
            size="large"
            :loading="sending"
            :disabled="!requiredComplete || !tenant.businessName.trim()"
            @click="submit"
          >
            Validar y enviar
          </v-btn>
          <v-btn variant="text" @click="step = 3"> Regresar </v-btn>
        </div>
        <v-progress-linear v-if="sending" indeterminate color="primary" class="mt-4" />
      </v-stepper-window-item>
    </v-stepper-window>
  </v-stepper>
</template>

<style scoped>
.onboarding-stepper {
  width: 100%;
  max-width: 1000px;
  margin: 0 auto;
}
.dropzone {
  border-style: dashed;
  border-width: 2px;
  cursor: pointer;
  transition: background-color 0.2s ease;
}
.action-row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
}
.preview-table {
  max-height: 300px;
  overflow: auto;
}
.preview-table :deep(.v-table__wrapper) {
  overflow-x: auto;
}
.preview-table :deep(table) {
  min-width: 620px;
}
.preview-table :deep(th),
.preview-table :deep(td) {
  white-space: nowrap;
}
.column-chip {
  max-width: 100%;
  height: auto !important;
  white-space: normal;
}
.column-chip :deep(.v-chip__content) {
  white-space: normal;
  overflow-wrap: anywhere;
  padding-block: 4px;
}

@media (max-width: 600px) {
  .onboarding-stepper :deep(.v-stepper-header) {
    flex-wrap: nowrap;
    justify-content: flex-start;
    overflow-x: auto;
    scrollbar-width: thin;
    scroll-snap-type: x proximity;
  }
  .onboarding-stepper :deep(.v-stepper-header)::-webkit-scrollbar {
    height: 4px;
  }
  .onboarding-stepper :deep(.v-stepper-header)::-webkit-scrollbar-thumb {
    background: rgba(var(--v-theme-on-surface), 0.35);
    border-radius: 2px;
  }
  .onboarding-stepper :deep(.v-stepper-item) {
    flex: 1 1 0;
    min-width: 0;
    padding: 12px 4px;
    scroll-snap-align: start;
  }
  .onboarding-stepper :deep(.v-stepper-item__content) {
    min-width: 0;
  }
  .onboarding-stepper :deep(.v-stepper-item__title) {
    font-size: 0.7rem;
    line-height: 1.2;
    white-space: normal;
    overflow-wrap: anywhere;
  }
  .onboarding-stepper :deep(.v-stepper-header .v-divider) {
    display: none;
  }
  .onboarding-stepper :deep(.v-stepper-window) {
    margin: 12px 8px;
  }
  .onboarding-stepper :deep(.v-stepper-window-item) {
    min-width: 0;
  }
  .preview-table :deep(.v-table__wrapper) {
    overflow-x: auto;
    -webkit-overflow-scrolling: touch;
  }
  .action-row :deep(.v-btn) {
    width: 100%;
    margin-inline-start: 0;
  }
}
</style>
