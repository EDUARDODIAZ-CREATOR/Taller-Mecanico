<script setup lang="ts">
import { ref, watch } from 'vue'

const props = defineProps<{ active: string; isStaff: boolean; branch: string }>()
const emit = defineEmits<{ (e: 'go', tab: string): void }>()
const abierto = defineModel<boolean>('open', { required: true })

const ANCHO = 264
const ANCHO_CERRADO = 76
const CLAVE = 'taller_menu_compacto'
const compacto = ref(localStorage.getItem(CLAVE) === '1')

watch(compacto, (v) => localStorage.setItem(CLAVE, v ? '1' : '0'))

const operacion = [
  { tab: 'panel', title: 'Panel de clientes', icon: 'mdi-account-search-outline', staff: true },
  { tab: 'clientes', title: 'Alta de cliente', icon: 'mdi-account-plus-outline', staff: true },
  { tab: 'vehiculo', title: 'Alta de vehículo', icon: 'mdi-car-cog', staff: true },
  { tab: 'taller', title: 'Alta de taller', icon: 'mdi-store-plus-outline', staff: true },
]
const configuracion = [
  { tab: 'cuentas', title: 'Cuentas y roles', icon: 'mdi-shield-account-outline', staff: false },
]

function visible(item: { staff: boolean }) {
  return item.staff ? props.isStaff : true
}
</script>

<template>
  <v-navigation-drawer
    v-model="abierto"
    :width="compacto ? ANCHO_CERRADO : ANCHO"
    class="app-drawer"
    theme="dark"
  >
    <div class="brand pa-4 d-flex align-center ga-3">
      <div class="brand-mark">
        <v-icon size="22" color="white">mdi-wrench</v-icon>
      </div>
      <div v-if="!compacto" class="brand-text">
        <div class="brand-title">Taller Mecánico</div>
        <div class="brand-sub">Sistema de gestión</div>
      </div>
      <v-spacer />
      <v-btn
        v-if="!compacto"
        icon="mdi-chevron-left"
        size="small"
        variant="text"
        color="white"
        density="comfortable"
        aria-label="Contraer el menú"
        @click="compacto = true"
      />
    </div>

    <div class="px-3" :class="{ 'px-0': compacto }">
      <div v-if="!compacto" class="nav-section">Operación</div>
      <v-list nav density="comfortable" class="nav-list">
        <v-list-item
          v-for="item in operacion.filter(visible)"
          :key="item.tab"
          :prepend-icon="item.icon"
          :title="compacto ? '' : item.title"
          :active="props.active === item.tab"
          color="white"
          rounded="lg"
          class="nav-item"
          @click="emit('go', item.tab)"
        />
      </v-list>

      <div v-if="!compacto" class="nav-section mt-4">Configuración</div>
      <v-list nav density="comfortable" class="nav-list">
        <v-list-item
          v-for="item in configuracion.filter(visible)"
          :key="item.tab"
          :prepend-icon="item.icon"
          :title="compacto ? '' : item.title"
          :active="props.active === item.tab"
          color="white"
          rounded="lg"
          class="nav-item"
          @click="emit('go', item.tab)"
        />
      </v-list>
    </div>

    <template #append>
      <div class="pa-4 d-flex flex-column align-center">
        <v-btn
          v-if="compacto"
          icon="mdi-chevron-right"
          size="small"
          variant="text"
          color="white"
          density="comfortable"
          class="mb-3"
          aria-label="Expandir el menú"
          @click="compacto = false"
        />
        <div v-if="!compacto" class="branch-card w-100">
          <div class="d-flex align-center ga-2 mb-1">
            <v-icon size="17" color="accent">mdi-store-outline</v-icon>
            <span class="text-caption font-weight-bold">Sucursal activa</span>
          </div>
          <div class="text-body-2 font-weight-medium">{{ branch }}</div>
        </div>
        <v-tooltip v-else text="Sucursal activa" location="end">
          <template #activator="{ props: p }">
            <v-icon v-bind="p" size="20" color="accent">mdi-store-outline</v-icon>
          </template>
        </v-tooltip>
      </div>
    </template>
  </v-navigation-drawer>
</template>

<style scoped>
.brand-mark {
  width: 42px;
  height: 42px;
  border-radius: 12px;
  display: grid;
  place-items: center;
  background: linear-gradient(135deg, #d96a0b, #b45309);
  box-shadow: 0 4px 12px rgba(217, 106, 11, 0.35);
}
.brand-title {
  font-weight: 700;
  font-size: 0.98rem;
  line-height: 1.2;
}
.brand-sub {
  font-size: 0.7rem;
  opacity: 0.6;
}
.nav-section {
  font-size: 0.66rem;
  font-weight: 700;
  letter-spacing: 0.09em;
  text-transform: uppercase;
  opacity: 0.45;
  padding: 8px 12px 6px;
}
.nav-list {
  padding: 0;
}
.nav-item {
  margin-bottom: 2px;
  font-size: 0.875rem;
}
.branch-card {
  background: rgba(255, 255, 255, 0.08);
  border: 1px solid rgba(255, 255, 255, 0.12);
  border-radius: 12px;
  padding: 12px 14px;
}
.px-0 :deep(.v-list-item) {
  padding-left: 8px;
  padding-right: 8px;
}
.px-0 :deep(.v-list-item__prepend > .v-icon) {
  margin-inline-start: 10px;
  margin-inline-end: 10px;
}
.brand :deep(.v-btn) {
  margin-right: -4px;
}
</style>