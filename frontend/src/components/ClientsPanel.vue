<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { api, apiBaseUrl } from '../api'
import { ClientRegistrationFactory, type ClientDraft } from '../factories/clientFactory'
import PageHeader from './PageHeader.vue'
import StatCard from './StatCard.vue'

type Client = {
  id: number
  given_names: string
  paternal_surname: string
  maternal_surname: string
  full_name: string
  primary_email: string | null
  alternative_email: string | null
  primary_phone: string | null
  alternative_phone: string | null
  state: string | null
  municipality: string | null
  city: string | null
  neighborhood: string | null
  street: string | null
  exterior_number: string | null
  created_at: string
  actualizado_at: string | null
  status: string
  created_by_name: string | null
}

type Vehicle = {
  id: number
  client_id?: number | null
  vin: string
  plate: string
  serial_number?: string
  brand: string
  model: string
  year: number
  version: string
  color: string
  mileage: number | null
  photo_path: string | null
  photos?: string[]
  state: string
  created_at?: string
  actualizado_at?: string | null
}

const clients = ref<Client[]>([])
const search = ref('')
const statusFilter = ref('TODOS')
const loading = ref(false)
const error = ref('')
const notice = ref('')
const snackbar = ref(false)
const busy = ref(0)
const branchName = ref('')

const editDialog = ref(false)
const detailViewDialog = ref(false)
const detailClient = ref<Client | null>(null)
const editId = ref(0)
const editDraft = ref<ClientDraft>(ClientRegistrationFactory.empty())
const editError = ref('')
const editSaving = ref(false)
const originalName = ref('')

const carsDialog = ref(false)
const carsClientId = ref(0)
const carsClientName = ref('')
const carsList = ref<Vehicle[]>([])
const freeList = ref<Vehicle[]>([])
const freeSearch = ref('')
const carsLoading = ref(false)
const carsError = ref('')
const carsBusy = ref(0)
const carsNotice = ref('')
const vehicleDetailDialog = ref(false)
const vehicleDetail = ref<Vehicle | null>(null)

const editPayload = computed(() => ClientRegistrationFactory.create(editDraft.value))

function imgUrl(p: string | null | undefined) {
  if (!p) return ''
  return p.startsWith('http') ? p : apiBaseUrl + p
}

function vehiclePhoto(v: Vehicle | null | undefined) {
  if (!v) return ''
  const p = (v.photos && v.photos.length ? v.photos[0] : v.photo_path) || ''
  return imgUrl(p)
}

function openVehicleDetail(v: Vehicle) {
  vehicleDetail.value = v
  vehicleDetailDialog.value = true
}
const activeCount = computed(() => clients.value.filter((c) => c.status === 'ACTIVO').length)
const suspendedCount = computed(() => clients.value.filter((c) => c.status !== 'ACTIVO').length)

const vehicleCount = ref<Record<number, number>>({})
const vehicleTotal = computed(() => Object.values(vehicleCount.value).reduce((a, b) => a + b, 0))

const filtered = computed(() => {
  const term = search.value.trim().toLowerCase()
  return clients.value.filter((client) => {
    const matchesText =
      !term ||
      client.full_name.toLowerCase().includes(term) ||
      (client.primary_email || '').toLowerCase().includes(term) ||
      (client.primary_phone || '').includes(term)
    const matchesStatus =
      statusFilter.value === 'TODOS' ||
      (statusFilter.value === 'ACTIVOS' && client.status === 'ACTIVO') ||
      (statusFilter.value === 'SUSPENDIDOS' && client.status !== 'ACTIVO')
    return matchesText && matchesStatus
  })
})

function formatDate(value: string | null) {
  if (!value) return '—'
  return new Date(value).toLocaleDateString('es-MX', { day: '2-digit', month: 'short', year: 'numeric' })
}

async function load() {
  loading.value = true
  error.value = ''
  try {
    const [{ data: list }, { data: branch }, { data: vehicleList }] = await Promise.all([
      api.get('/clients'),
      api.get('/auth/me'),
      api.get('/vehicles'),
    ])
    clients.value = list
    branchName.value = branch.active_branch?.name || ''
    const counts: Record<number, number> = {}
    for (const v of vehicleList as Vehicle[]) {
      if (v.client_id) counts[v.client_id] = (counts[v.client_id] || 0) + 1
    }
    vehicleCount.value = counts
  } catch (e: any) {
    error.value = e.response?.data?.detail?.message || e.response?.data?.detail || 'No se pudo cargar el panel de clientes'
  } finally {
    loading.value = false
  }
}

function openDetailView(client: Client) {
  detailClient.value = client
  detailViewDialog.value = true
}

function openEdit(client: Client) {
  editId.value = client.id
  originalName.value = client.full_name
  editDraft.value = {
    given_names: client.given_names,
    paternal_surname: client.paternal_surname,
    maternal_surname: client.maternal_surname,
    primary_email: client.primary_email || '',
    alternative_email: client.alternative_email || '',
    primary_phone: client.primary_phone || '',
    alternative_phone: client.alternative_phone || '',
    state: client.state || '',
    municipality: client.municipality || '',
    city: client.city || '',
    neighborhood: client.neighborhood || '',
    street: client.street || '',
    exterior_number: client.exterior_number || '',
  }
  editError.value = ''
  editDialog.value = true
}

async function saveEdit() {
  editError.value = ''
  editSaving.value = true
  try {
    await api.put(`/clients/${editId.value}`, editPayload.value)
    const nombre = `${editDraft.value.given_names} ${editDraft.value.paternal_surname} ${editDraft.value.maternal_surname}`
    notice.value = nombre === originalName.value ? `Datos de ${nombre} actualizados.` : `${originalName.value} ahora es ${nombre}.`
    snackbar.value = true
    editDialog.value = false
    await load()
  } catch (e: any) {
    const detail = e.response?.data?.detail
    if (detail?.errores) editError.value = detail.errores.map((d: { mensaje: string }) => d.mensaje).join(' · ')
    else if (Array.isArray(detail)) editError.value = detail.map((d: any) => d.msg ?? d.message).join(' · ')
    else if (typeof detail === 'object' && detail?.message) editError.value = detail.message
    else editError.value = detail?.msg || detail || 'No se pudo actualizar el cliente.'
  } finally {
    editSaving.value = false
  }
}

async function toggleStatus(client: Client) {
  error.value = ''
  const target = client.status === 'ACTIVO' ? 'SUSPENDIDO' : 'ACTIVO'
  busy.value = client.id
  try {
    await api.put(`/clients/${client.id}/estado`, { status: target })
    notice.value = `${client.full_name} quedó ${target === 'ACTIVO' ? 'activo' : 'suspendido'}.`
    snackbar.value = true
    await load()
  } catch (e: any) {
    const detail = e.response?.data?.detail
    error.value = typeof detail === 'object' && detail?.message ? detail.message : detail || 'No se pudo cambiar el estado.'
  } finally {
    busy.value = 0
  }
}

async function openCars(client: Client) {
  carsClientId.value = client.id
  carsClientName.value = client.full_name
  carsError.value = ''
  carsNotice.value = ''
  freeSearch.value = ''
  carsDialog.value = true
  await loadCars()
}

async function loadCars() {
  carsLoading.value = true
  carsError.value = ''
  try {
    const [{ data: mine }, { data: free }] = await Promise.all([
      api.get(`/clients/${carsClientId.value}/vehicles`),
      api.get('/vehicles/disponibles', { params: { search: freeSearch.value.trim() || undefined } }),
    ])
    carsList.value = mine
    freeList.value = free
  } catch (e: any) {
    carsError.value = e.response?.data?.detail?.message || e.response?.data?.detail || 'No se pudieron cargar los vehículos'
  } finally {
    carsLoading.value = false
  }
}

async function affiliate(vehicle: Vehicle) {
  carsError.value = ''
  carsBusy.value = vehicle.id
  try {
    const { data } = await api.post(`/clients/${carsClientId.value}/vehicles/${vehicle.id}`)
    carsNotice.value = `${vehicle.plate} afiliado. Ahora tiene ${data.vehicles_count} vehículo(s).`
    snackbar.value = true
    await loadCars()
  } catch (e: any) {
    const detail = e.response?.data?.detail
    carsError.value = typeof detail === 'object' && detail?.message ? detail.message : detail || 'No se pudo afiliar el vehículo'
  } finally {
    carsBusy.value = 0
  }
}

async function detach(vehicle: Vehicle) {
  if (!confirm(`¿Quitar ${vehicle.plate} de ${carsClientName.value}? El vehículo seguirá registrado en el taller.`)) return
  carsError.value = ''
  carsBusy.value = vehicle.id
  try {
    const { data } = await api.delete(`/clients/${carsClientId.value}/vehicles/${vehicle.id}`)
    carsNotice.value = `${vehicle.plate} ya no está afiliado. Quedan ${data.vehicles_count} vehículo(s).`
    snackbar.value = true
    await loadCars()
  } catch (e: any) {
    const detail = e.response?.data?.detail
    carsError.value = typeof detail === 'object' && detail?.message ? detail.message : detail || 'No se pudo quitar el vehículo'
  } finally {
    carsBusy.value = 0
  }
}


onMounted(load)
defineExpose({ reload: load })
</script>

<template>
  <div>
    <PageHeader
      eyebrow="Control de clientes"
      title="Panel de clientes"
      :subtitle="`Consulte, edite y suspenda los clientes de ${branchName || 'la sucursal activa'} y afilie sus vehículos.`"
    >
      <template #actions>
        <v-btn color="primary" prepend-icon="mdi-refresh" variant="tonal" class="text-none" :loading="loading" @click="load">
          Actualizar
        </v-btn>
      </template>
    </PageHeader>

    <v-alert v-if="error" type="error" variant="tonal" closable class="mb-5" @click:close="error = ''">{{ error }}</v-alert>

    <v-row class="mt-0">
      <v-col cols="12" sm="4">
        <StatCard label="Clientes registrados" :value="clients.length" icon="mdi-account-group" color="primary" :hint="`${vehicleTotal} vehículos en total`" />
      </v-col>
      <v-col cols="12" sm="4">
        <StatCard label="Clientes activos" :value="activeCount" icon="mdi-check-circle" color="success" hint="Operan con normalidad" />
      </v-col>
      <v-col cols="12" sm="4">
        <StatCard label="Clientes suspendidos" :value="suspendedCount" icon="mdi-pause-circle" color="warning" hint="Sin operación" />
      </v-col>
    </v-row>

    <v-card class="panel-card mt-5" flat>
      <v-card-item>
        <v-card-title class="text-subtitle-1 font-weight-bold">Catálogo de clientes</v-card-title>
        <v-card-subtitle>Seleccione un cliente para ver el detalle completo.</v-card-subtitle>
        <template #append>
          <v-text-field v-model="search" density="compact" variant="solo" flat hide-details prepend-inner-icon="mdi-magnify" placeholder="Buscar cliente" style="max-width: 230px" />
          <v-select v-model="statusFilter" density="compact" variant="outlined" hide-details :items="['TODOS', 'ACTIVOS', 'SUSPENDIDOS']" style="max-width: 165px" class="ml-2" />
        </template>
      </v-card-item>
      <v-divider />

      <v-progress-linear v-if="loading" indeterminate color="primary" />

      <v-table density="comfortable" hover>
        <thead>
          <tr>
            <th>Cliente</th>
            <th>Vehículos</th>
            <th>Contacto</th>
            <th>Domicilio</th>
            <th>Estado</th>
            <th>Actualización</th>
            <th class="text-right">Acciones</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="client in filtered" :key="client.id" :class="{ 'bg-surface-variant': client.status !== 'ACTIVO' }">
            <td>
              <div class="font-weight-medium">{{ client.full_name }}</div>
              <div class="text-caption text-medium-emphasis">Alta por {{ client.created_by_name || 'sistema' }}</div>
            </td>
            <td>
              <v-chip size="small" variant="tonal" color="primary" prepend-icon="mdi-car-multi">
                {{ vehicleCount[client.id] || 0 }}
              </v-chip>
            </td>
            <td>
              <div class="text-body-2">{{ client.primary_email || '—' }}</div>
              <div class="text-caption text-medium-emphasis">{{ client.primary_phone || '—' }}</div>
              <div v-if="client.alternative_email || client.alternative_phone" class="text-caption text-medium-emphasis">
                Alt: {{ client.alternative_email || client.alternative_phone }}
              </div>
            </td>
            <td class="text-caption">
              {{ client.street }} {{ client.exterior_number }}<br />
              <span class="text-medium-emphasis">{{ client.neighborhood }}, {{ client.municipality }}, {{ client.state }}</span>
            </td>
            <td>
              <v-chip size="small" variant="tonal" :color="client.status === 'ACTIVO' ? 'success' : 'warning'" :prepend-icon="client.status === 'ACTIVO' ? 'mdi-check-circle' : 'mdi-pause-circle'">
                {{ client.status }}
              </v-chip>
            </td>
            <td class="text-caption">{{ formatDate(client.actualizado_at || client.created_at) }}</td>
            <td class="text-right">
              <div class="d-flex justify-end ga-1">
                <v-tooltip text="Ver detalle">
                  <template #activator="{ props }">
                    <v-btn v-bind="props" size="small" variant="text" color="info" icon="mdi-eye-outline" @click="openDetailView(client)" />
                  </template>
                </v-tooltip>
                <v-tooltip text="Afiliar vehículos">
                  <template #activator="{ props }">
                    <v-btn v-bind="props" size="small" variant="text" color="secondary" icon="mdi-car-multi" @click="openCars(client)" />
                  </template>
                </v-tooltip>
                <v-tooltip text="Editar datos">
                  <template #activator="{ props }">
                    <v-btn v-bind="props" size="small" variant="text" color="primary" icon="mdi-pencil-outline" @click="openEdit(client)" />
                  </template>
                </v-tooltip>
                <v-tooltip :text="client.status === 'ACTIVO' ? 'Suspender' : 'Reactivar'">
                  <template #activator="{ props }">
                    <v-btn
                      v-bind="props"
                      size="small"
                      variant="text"
                      :color="client.status === 'ACTIVO' ? 'warning' : 'success'"
                      :icon="client.status === 'ACTIVO' ? 'mdi-pause-circle-outline' : 'mdi-play-circle-outline'"
                      :loading="busy === client.id"
                      @click="toggleStatus(client)"
                    />
                  </template>
                </v-tooltip>
              </div>
            </td>
          </tr>
          <tr v-if="!filtered.length && !loading">
            <td colspan="7" class="text-center text-medium-emphasis py-8">
              <v-icon size="40" class="mb-2">mdi-account-search-outline</v-icon>
              <div>{{ clients.length ? 'Ningún cliente coincide con el filtro.' : 'Todavía no hay clientes registrados.' }}</div>
            </td>
          </tr>
        </tbody>
      </v-table>
    </v-card>

    <v-dialog v-model="detailViewDialog" max-width="720">
      <v-card>
        <v-card-title class="text-h6 font-weight-bold">Detalle del cliente</v-card-title>
        <v-card-subtitle v-if="detailClient">{{ detailClient.full_name }} · {{ detailClient.status }}</v-card-subtitle>
        <v-card-text v-if="detailClient" class="pt-4">
          <div class="text-overline text-primary font-weight-bold mb-2">Datos personales</div>
          <v-list density="compact" class="bg-surface-variant rounded-lg mb-4">
            <v-list-item title="Nombres" :subtitle="detailClient.given_names" />
            <v-list-item title="Apellido paterno" :subtitle="detailClient.paternal_surname" />
            <v-list-item title="Apellido materno" :subtitle="detailClient.maternal_surname" />
            <v-list-item title="Alta por" :subtitle="detailClient.created_by_name || 'Sistema'" />
            <v-list-item title="Fecha de alta" :subtitle="formatDate(detailClient.created_at)" />
            <v-list-item title="Última actualización" :subtitle="formatDate(detailClient.actualizado_at)" />
          </v-list>

          <div class="text-overline text-primary font-weight-bold mb-2">Contacto</div>
          <v-list density="compact" class="bg-surface-variant rounded-lg mb-4">
            <v-list-item title="Correo principal" :subtitle="detailClient.primary_email || '—'" />
            <v-list-item title="Correo alternativo" :subtitle="detailClient.alternative_email || '—'" />
            <v-list-item title="Teléfono principal" :subtitle="detailClient.primary_phone || '—'" />
            <v-list-item title="Teléfono alternativo" :subtitle="detailClient.alternative_phone || '—'" />
          </v-list>

          <div class="text-overline text-primary font-weight-bold mb-2">Domicilio</div>
          <v-list density="compact" class="bg-surface-variant rounded-lg">
            <v-list-item title="Calle y número" :subtitle="`${detailClient.street || '—'} ${detailClient.exterior_number || ''}`.trim() || '—'" />
            <v-list-item title="Colonia" :subtitle="detailClient.neighborhood || '—'" />
            <v-list-item title="Ciudad" :subtitle="detailClient.city || '—'" />
            <v-list-item title="Municipio" :subtitle="detailClient.municipality || '—'" />
            <v-list-item title="Estado" :subtitle="detailClient.state || '—'" />
          </v-list>
        </v-card-text>
        <v-divider />
        <v-card-actions class="pa-4">
          <v-spacer />
          <v-btn variant="text" @click="detailViewDialog = false">Cerrar</v-btn>
          <v-btn color="primary" prepend-icon="mdi-pencil-outline" @click="detailViewDialog = false; if (detailClient) openEdit(detailClient)">Editar cliente</v-btn>
          <v-btn color="secondary" prepend-icon="mdi-car-multi" @click="detailViewDialog = false; if (detailClient) openCars(detailClient)">Afiliar vehículos</v-btn>
        </v-card-actions>
      </v-card>
    </v-dialog>

    <v-dialog v-model="editDialog" max-width="820">
      <v-card>
        <v-card-title class="text-h6 font-weight-bold">Editar cliente</v-card-title>
        <v-card-subtitle>{{ originalName }} · registrado el {{ formatDate(clients.find((c) => c.id === editId)?.created_at || null) }}</v-card-subtitle>
        <v-card-text class="pt-4">
          <v-alert v-if="editError" type="error" variant="tonal" density="compact" class="mb-4" closable @click:close="editError = ''">
            {{ editError }}
          </v-alert>

          <div class="text-overline text-primary font-weight-bold mb-2">Nombre</div>
          <v-row dense class="mb-2">
            <v-col cols="12" md="4">
              <v-text-field v-model="editDraft.given_names" label="Nombres *" hide-details="auto" />
            </v-col>
            <v-col cols="12" md="4">
              <v-text-field v-model="editDraft.paternal_surname" label="Apellido paterno *" hide-details="auto" />
            </v-col>
            <v-col cols="12" md="4">
              <v-text-field v-model="editDraft.maternal_surname" label="Apellido materno *" hide-details="auto" />
            </v-col>
          </v-row>

          <div class="text-overline text-primary font-weight-bold mb-2 mt-4">Contacto</div>
          <v-row dense class="mb-2">
            <v-col cols="12" md="6">
              <v-text-field v-model="editDraft.primary_email" label="Correo principal *" type="email" hide-details="auto" />
            </v-col>
            <v-col cols="12" md="6">
              <v-text-field v-model="editDraft.alternative_email" label="Correo alternativo" type="email" hide-details="auto" />
            </v-col>
            <v-col cols="12" md="6">
              <v-text-field v-model="editDraft.primary_phone" label="Teléfono principal *" hint="Entre 10 y 15 dígitos." persistent-hint />
            </v-col>
            <v-col cols="12" md="6">
              <v-text-field v-model="editDraft.alternative_phone" label="Teléfono alternativo" hint="Entre 10 y 15 dígitos." persistent-hint />
            </v-col>
          </v-row>

          <div class="text-overline text-primary font-weight-bold mb-2 mt-4">Domicilio</div>
          <v-row dense>
            <v-col cols="12" md="8">
              <v-text-field v-model="editDraft.street" label="Calle y número *" hide-details="auto" />
            </v-col>
            <v-col cols="12" md="4">
              <v-text-field v-model="editDraft.exterior_number" label="Número exterior *" hide-details="auto" />
            </v-col>
            <v-col cols="12" md="6">
              <v-text-field v-model="editDraft.neighborhood" label="Colonia *" hide-details="auto" />
            </v-col>
            <v-col cols="12" md="6">
              <v-text-field v-model="editDraft.city" label="Ciudad *" hide-details="auto" />
            </v-col>
            <v-col cols="12" md="6">
              <v-text-field v-model="editDraft.municipality" label="Municipio *" hide-details="auto" />
            </v-col>
            <v-col cols="12" md="6">
              <v-text-field v-model="editDraft.state" label="Estado *" hide-details="auto" />
            </v-col>
          </v-row>
        </v-card-text>
        <v-divider />
        <v-card-actions class="pa-4">
          <v-spacer />
          <v-btn variant="text" @click="editDialog = false">Cancelar</v-btn>
          <v-btn color="primary" prepend-icon="mdi-content-save-outline" :loading="editSaving" @click="saveEdit">Guardar cambios</v-btn>
        </v-card-actions>
      </v-card>
    </v-dialog>

    <v-dialog v-model="carsDialog" max-width="960">
      <v-card>
        <v-card-title class="text-h6 font-weight-bold">Vehículos de {{ carsClientName }}</v-card-title>
        <v-card-subtitle>Afilie tantos vehículos como necesite. Cada uno pertenece a un solo cliente.</v-card-subtitle>
        <v-card-text class="pt-4">
          <v-alert v-if="carsError" type="error" variant="tonal" density="compact" class="mb-4" closable @click:close="carsError = ''">{{ carsError }}</v-alert>
          <v-alert v-if="carsNotice" type="success" variant="tonal" density="compact" class="mb-4" closable @click:close="carsNotice = ''">{{ carsNotice }}</v-alert>
          <v-progress-linear v-if="carsLoading" indeterminate color="primary" class="mb-4" />

          <div class="text-overline text-primary font-weight-bold mb-2">Afiliados ({{ carsList.length }})</div>
          <v-list v-if="carsList.length" density="comfortable" class="bg-surface-variant rounded-lg mb-5">
            <v-list-item v-for="v in carsList" :key="v.id" style="cursor:pointer" @click="openVehicleDetail(v)">
              <template #prepend>
                <v-avatar size="46" rounded="lg" color="surface">
                  <img v-if="vehiclePhoto(v)" :src="vehiclePhoto(v)" :alt="v.plate" style="width: 100%; height: 100%; object-fit: cover;" />
                  <v-icon v-else size="22">mdi-car</v-icon>
                </v-avatar>
              </template>
              <v-list-item-title>{{ v.plate }} · {{ v.brand }} {{ v.model }} {{ v.year }}</v-list-item-title>
              <v-list-item-subtitle>VIN {{ v.vin }} · {{ v.color }}<span v-if="v.mileage !== null"> · {{ v.mileage.toLocaleString('es-MX') }} km</span> · <span class="text-primary">Ver información completa</span></v-list-item-subtitle>
              <template #append>
                <div class="d-flex ga-1" @click.stop>
                  <v-tooltip text="Quitar del cliente">
                    <template #activator="{ props }">
                      <v-btn v-bind="props" size="small" variant="text" color="warning" icon="mdi-link-off" :loading="carsBusy === v.id" @click="detach(v)" />
                    </template>
                  </v-tooltip>
                </div>
              </template>
            </v-list-item>
          </v-list>
          <v-alert v-else type="info" variant="tonal" density="compact" class="mb-5" icon="mdi-car-outline">
            Este cliente todavía no tiene vehículos afiliados.
          </v-alert>

          <div class="text-overline text-primary font-weight-bold mb-2">Afiliar un vehículo existente</div>
          <v-row dense class="align-center">
            <v-col cols="12" md="8">
              <v-text-field
                v-model="freeSearch"
                label="Buscar por placa, VIN, marca o modelo"
                prepend-inner-icon="mdi-magnify"
                hide-details="auto"
                @keyup.enter="loadCars"
              />
            </v-col>
            <v-col cols="12" md="4">
              <v-btn block variant="tonal" color="primary" prepend-icon="mdi-refresh" :loading="carsLoading" @click="loadCars">Buscar</v-btn>
            </v-col>
          </v-row>
          <v-list v-if="freeList.length" density="compact" class="bg-surface-variant rounded-lg" lines="two">
            <v-list-item v-for="v in freeList" :key="v.id" :title="`${v.plate} · ${v.brand} ${v.model} ${v.year}`" :subtitle="`VIN ${v.vin} · ${v.color}`">
              <template #append>
                <v-btn size="small" color="primary" variant="tonal" prepend-icon="mdi-link-plus" :loading="carsBusy === v.id" @click="affiliate(v)">Afiliar</v-btn>
              </template>
            </v-list-item>
          </v-list>
          <div v-else-if="!carsLoading" class="text-caption text-medium-emphasis text-center py-4">
            No hay vehículos sin afiliar. Regístrelos primero en «Alta de vehículo».
          </div>
        </v-card-text>
        <v-divider />
        <v-card-actions class="pa-4">
          <v-spacer />
          <v-btn color="primary" variant="tonal" prepend-icon="mdi-close" @click="carsDialog = false">Cerrar</v-btn>
        </v-card-actions>
      </v-card>
    </v-dialog>

    <v-dialog v-model="vehicleDetailDialog" max-width="900">
      <v-card>
        <v-card-title class="text-h6 font-weight-bold">Información del vehículo</v-card-title>
        <v-card-subtitle v-if="vehicleDetail">{{ vehicleDetail.plate }} · {{ vehicleDetail.brand }} {{ vehicleDetail.model }} {{ vehicleDetail.year }}</v-card-subtitle>
        <v-card-text v-if="vehicleDetail" class="pt-4">
          <v-row>
            <v-col cols="12" md="6">
              <div class="text-overline text-primary font-weight-bold mb-2">Datos generales</div>
              <v-list density="compact" class="bg-surface-variant rounded-lg">
                <v-list-item title="VIN" :subtitle="vehicleDetail.vin" />
                <v-list-item title="Placa" :subtitle="vehicleDetail.plate" />
                <v-list-item title="Número de serie" :subtitle="vehicleDetail.serial_number || '-'" />
                <v-list-item title="Marca / Modelo / Versión" :subtitle="`${vehicleDetail.brand} ${vehicleDetail.model} · ${vehicleDetail.version}`" />
                <v-list-item title="Año / Color" :subtitle="`${vehicleDetail.year} · ${vehicleDetail.color}`" />
                <v-list-item title="Kilometraje" :subtitle="vehicleDetail.mileage !== null && vehicleDetail.mileage !== undefined ? `${Number(vehicleDetail.mileage).toLocaleString('es-MX')} km` : 'No registrado'" />
                <v-list-item title="Estado" :subtitle="vehicleDetail.state || 'ACTIVO'" />
                <v-list-item title="Alta" :subtitle="formatDate(vehicleDetail.created_at || null)" />
                <v-list-item title="Actualización" :subtitle="formatDate(vehicleDetail.actualizado_at || null)" />
              </v-list>
            </v-col>
            <v-col cols="12" md="6">
              <div class="text-overline text-primary font-weight-bold mb-2">Imágenes</div>
              <v-row dense>
                <v-col v-for="(p, idx) in (vehicleDetail.photos && vehicleDetail.photos.length ? vehicleDetail.photos : (vehicleDetail.photo_path ? [vehicleDetail.photo_path] : []))" :key="idx" cols="6">
                  <v-sheet rounded="lg" class="overflow-hidden" style="height: 150px">
                    <img :src="imgUrl(p)" style="width: 100%; height: 100%; object-fit: cover" />
                  </v-sheet>
                </v-col>
                <v-col v-if="!(vehicleDetail.photos && vehicleDetail.photos.length) && !vehicleDetail.photo_path" cols="12">
                  <v-alert type="info" variant="tonal" density="compact">Sin fotografías registradas.</v-alert>
                </v-col>
              </v-row>
            </v-col>
          </v-row>
        </v-card-text>
        <v-divider />
        <v-card-actions class="pa-4">
          <v-spacer />
          <v-btn variant="text" @click="vehicleDetailDialog = false">Cerrar</v-btn>
        </v-card-actions>
      </v-card>
    </v-dialog>

    <v-snackbar v-model="snackbar" color="success" timeout="4000" location="bottom right">
      <v-icon class="mr-2">mdi-check-circle</v-icon>{{ notice }}
    </v-snackbar>
  </div>
</template>