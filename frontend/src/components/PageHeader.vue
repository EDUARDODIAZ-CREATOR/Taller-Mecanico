<script setup lang="ts">
defineProps<{
  eyebrow?: string
  title: string
  subtitle?: string
}>()
</script>

<template>
  <div class="page-header d-flex flex-wrap align-center ga-4">
    <div class="flex-grow-1">
      <div v-if="eyebrow" class="text-overline text-primary font-weight-bold mb-1">{{ eyebrow }}</div>
      <h1 class="page-title">{{ title }}</h1>
      <p v-if="subtitle" class="page-subtitle mb-0">{{ subtitle }}</p>
    </div>
    <div class="d-flex align-center flex-wrap ga-2">
      <slot name="actions" />
    </div>
  </div>
</template>

<style scoped>
.page-header {
  margin-bottom: 24px;
}
.page-title {
  font-size: 1.75rem;
  font-weight: 700;
  letter-spacing: -0.02em;
  line-height: 1.2;
}
.page-subtitle {
  font-size: 0.875rem;
  color: rgba(var(--v-theme-on-surface-variant), 1);
  max-width: 60ch;
}
</style>