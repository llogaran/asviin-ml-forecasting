<script setup>
defineProps({
  title: { type: String, required: true },
  value: { type: String, required: true },
  subtitle: { type: String, default: '' },
  icon: { type: String, default: 'mdi-chart-line' },
  color: { type: String, default: 'primary' },
})
</script>

<template>
  <v-card class="kpi-card fill-height" :loading="false">
    <v-card-item>
      <template #prepend>
        <v-icon :icon="icon" :color="color" size="32" />
      </template>
      <v-card-title class="text-body-2 text-secondary font-weight-bold">
        {{ title }}
      </v-card-title>
    </v-card-item>
    <v-card-text>
      <div class="text-h5 font-weight-bold text-primary">
        {{ value }}
      </div>
      <div v-if="subtitle" class="text-caption text-medium-emphasis mt-1">
        {{ subtitle }}
      </div>
    </v-card-text>
  </v-card>
</template>

<style scoped>
.kpi-card {
  min-width: 150px;
}
</style>
