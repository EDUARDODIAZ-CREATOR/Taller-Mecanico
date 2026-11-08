<script setup lang="ts">
withDefaults(
  defineProps<{
    label: string
    value: string | number
    icon: string
    color?: string
    hint?: string
  }>(),
  { color: 'primary', hint: '' },
)
</script>

<template>
  <v-card class="stat-card" :style="{ '--stat-color': `var(--v-theme-${color})` }">
    <div class="stat-body">
      <v-avatar class="stat-icon" size="44" variant="tonal">
        <v-icon size="22">{{ icon }}</v-icon>
      </v-avatar>
      <div class="stat-text">
        <div class="stat-value">{{ value }}</div>
        <div class="stat-label">{{ label }}</div>
        <div v-if="hint" class="stat-hint">{{ hint }}</div>
      </div>
    </div>
  </v-card>
</template>

<style scoped>
.stat-card {
  background: rgb(var(--v-theme-surface-container));
  border: 1px solid rgba(var(--v-border-color), var(--v-border-opacity));
  border-radius: 16px;
  transition: transform 0.18s cubic-bezier(0.2, 0, 0, 1), box-shadow 0.18s ease;
  overflow: hidden;
  position: relative;
}
.stat-card::before {
  content: '';
  position: absolute;
  inset: 0 auto 0 0;
  width: 4px;
  background: var(--stat-color);
}
.stat-icon {
  color: var(--stat-color);
}
.stat-card:hover {
  transform: translateY(-2px);
  box-shadow: 0 6px 18px rgba(15, 23, 42, 0.12) !important;
}
.stat-body {
  display: flex;
  align-items: center;
  gap: 14px;
  padding: 16px 18px;
}
.stat-value {
  font-size: 1.6rem;
  font-weight: 700;
  line-height: 1.1;
  letter-spacing: -0.02em;
}
.stat-label {
  font-size: 0.78rem;
  font-weight: 500;
  color: rgba(var(--v-theme-on-surface-variant), 1);
  margin-top: 2px;
}
.stat-hint {
  font-size: 0.7rem;
  opacity: 0.7;
}
</style>