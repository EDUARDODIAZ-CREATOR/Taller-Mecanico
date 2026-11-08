<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { api, apiBaseUrl } from '../api'

type Client = { id: number; full_name: string; primary_email: string | null; primary_phone: string | null }
type Vehicle = {
  id: number
  client_id: number | null
  vin: string
  plate: string
  brand: string
  model: string
  year: number
  version: string
  color: string
  mileage: number | null
  photo_path: string | null
  photos?: string[]
  created_at: string
  client_name?: string | null
  serial_number?: string
  state?: string
}

const MAX_MB = 15
const form = ref({
  vin: '', plate: '', serial_number: '',
  brand: '', model: '', year: new Date().getFullYear() as number | null,
  version: '', color: '', mileage: null as number | null,
})
const photos = ref<File[]>([])
const previews = ref<string[]>([])
const existingPhotos = ref<string[]>([]) // fotos ya guardadas en el servidor
const viewerDialog = ref(false)
const viewerIndex = ref(0)
const error = ref('')
const notice = ref('')
const snackbar = ref(false)
const saving = ref(false)
const loading = ref(false)

const vehicles = ref<Vehicle[]>([])
const branchName = ref('')

const search = ref('')
const detailDialog = ref(false)
const selected = ref<Vehicle | null>(null)
const registerDialog = ref(false)
const editing = ref<Vehicle | null>(null)
const editingScreen = ref(false)
const statusDialog = ref(false)
const statusTarget = ref<Vehicle | null>(null)
const statusNext = ref<'ACTIVO' | 'SUSPENDIDO'>('SUSPENDIDO')
const statusBusy = ref(false)

const vinOk = computed(() => /^[A-HJ-NPR-Z0-9]{17}$/.test(form.value.vin.trim().toUpperCase()))
const plateOk = computed(() => /^[A-Z0-9][A-Z0-9-]{3,11}$/.test(form.value.plate.trim().toUpperCase()))
const yearOk = computed(() => !!form.value.year && form.value.year >= 1900 && form.value.year <= new Date().getFullYear() + 1)
const mileageOk = computed(() => form.value.mileage !== null && form.value.mileage >= 0 && form.value.mileage <= 2000000)

const complete = computed(
  () => vinOk.value && plateOk.value && form.value.serial_number.trim().length >= 4
    && form.value.brand.trim().length >= 2 && !!form.value.model.trim() && yearOk.value
    && !!form.value.version.trim() && form.value.color.trim().length >= 3 && mileageOk.value,
)

const filtered = computed(() => {
  const term = search.value.trim().toLowerCase()
  if (!term) return vehicles.value
  return vehicles.value.filter((v) => {
    return (
      v.plate.toLowerCase().includes(term) ||
      v.vin.toLowerCase().includes(term) ||
      v.brand.toLowerCase().includes(term) ||
      v.model.toLowerCase().includes(term) ||
      (v.client_name || '').toLowerCase().includes(term)
    )
  })
})

function reset() {
  form.value = { vin: '', plate: '', serial_number: '', brand: '', model: '', year: new Date().getFullYear(), version: '', color: '', mileage: null }
  photos.value = []
  previews.value = []
  existingPhotos.value = []
  error.value = ''
}

async function load() {
  loading.value = true
  try {
    const [{ data: vehicleList }, { data: me }] = await Promise.all([api.get('/vehicles'), api.get('/auth/me')])
    vehicles.value = vehicleList
    branchName.value = me.active_branch?.name || ''
  } catch {
    vehicles.value = []
  } finally {
    loading.value = false
  }
}

function pickPhotos(value: File | File[] | null) {
  error.value = ''
  // Vuetify pasa File[] en modo multiple; evitamos duplicados por si se dispara dos veces
  const files = Array.isArray(value) ? value : (value ? [value] : [])
  const total = existingPhotos.value.length + photos.value.length
  if (total >= 5) {
    error.value = 'Solo se permiten hasta 5 fotos.'
    return
  }
  for (const file of files) {
    if (existingPhotos.value.length + photos.value.length >= 5) break
    if (!['image/jpeg', 'image/png', 'image/webp'].includes(file.type)) {
      error.value = 'Solo se permiten imágenes JPG, PNG o WebP.'
      continue
    }
    if (file.size > MAX_MB * 1024 * 1024) {
      error.value = `La imagen supera el límite de ${MAX_MB} MB.`
      continue
    }
    // evitar duplicados por nombre+tamaño
    if (photos.value.some((f) => f.name === file.name && f.size === file.size)) continue
    // evitar duplicados contra previews existentes (puede volver a aparecer por reactividad)
    const nextUrl = URL.createObjectURL(file)
    if (previews.value.includes(nextUrl)) continue
    photos.value = [...photos.value, file]
    previews.value = [...previews.value, nextUrl]
  }
  // limpiar el input para poder volver a seleccionar el mismo archivo si se quiere
}

function removePhoto(idx: number) {
  // quitar foto nueva
  photos.value = photos.value.filter((_, i) => i !== idx)
  // remover preview correspondiente a nuevas (las nuevas van después de las existentes)
  const newStart = existingPhotos.value.length
  if (idx >= newStart) {
    previews.value = previews.value.filter((_, i) => i !== idx)
  }
}

function removeExistingPhoto(idx: number) {
  existingPhotos.value = existingPhotos.value.filter((_, i) => i !== idx)
  previews.value = previews.value.filter((_, i) => i !== idx)
}

function openDetail(v: Vehicle) {
  selected.value = v
  detailDialog.value = true
}

function openRegister() {
  editing.value = null
  editingScreen.value = false
  reset()
  registerDialog.value = true
}

function openEdit(v: Vehicle) {
  editing.value = v
  editingScreen.value = true
  reset()
  form.value = {
    vin: v.vin || '',
    plate: v.plate || '',
    serial_number: v.serial_number || '',
    brand: v.brand || '',
    model: v.model || '',
    year: v.year || new Date().getFullYear(),
    version: v.version || '',
    color: v.color || '',
    mileage: v.mileage ?? null,
  }
  photos.value = []
  const imgs = (v.photos && v.photos.length) ? v.photos : (v.photo_path ? [v.photo_path] : [])
  existingPhotos.value = imgs.slice()
  previews.value = imgs.map((p: string) => imgUrl(p))
  photos.value = []
  viewerIndex.value = 0
  error.value = ''
  registerDialog.value = true
}

function openPhotoViewer(idx: number) {
  if (!previews.value.length) return
  viewerIndex.value = idx
  viewerDialog.value = true
}

function openPhotoViewerFromList(list: string[], idx: number) {
  if (!list || !list.length) return
  existingPhotos.value = []
  previews.value = list.map((p: string) => imgUrl(p))
  viewerIndex.value = idx
  viewerDialog.value = true
}

function openStatusDialog(v: Vehicle) {
  const current = (v.state || 'ACTIVO').toUpperCase()
  if (current === 'ACTIVO' && v.client_id) {
    error.value = 'No se puede suspender un vehículo afiliado. Quite primero la afiliación con el cliente.'
    return
  }
  statusTarget.value = v
  statusNext.value = current === 'ACTIVO' ? 'SUSPENDIDO' : 'ACTIVO'
  statusDialog.value = true
}

async function confirmStatusChange() {
  if (!statusTarget.value) return
  statusBusy.value = true
  error.value = ''
  try {
    await api.put(`/vehicles/${statusTarget.value.id}/estado`, { status: statusNext.value })
    notice.value = `Vehículo ${statusTarget.value.plate} ${statusNext.value === 'ACTIVO' ? 'activado' : 'suspendido'} correctamente.`
    snackbar.value = true
    statusDialog.value = false
    statusTarget.value = null
    await load()
  } catch (e: any) {
    const detail = e.response?.data?.detail
    error.value = typeof detail === 'object' && detail?.message ? detail.message : detail || 'No se pudo cambiar el estado del vehículo.'
  } finally {
    statusBusy.value = false
  }
}

function editFromDetail() {
  if (!selected.value) return
  const v = selected.value
  editing.value = v
  editingScreen.value = true
  reset()
  form.value = {
    vin: v.vin || '',
    plate: v.plate || '',
    serial_number: v.serial_number || '',
    brand: v.brand || '',
    model: v.model || '',
    year: v.year || new Date().getFullYear(),
    version: v.version || '',
    color: v.color || '',
    mileage: v.mileage ?? null,
  }
  photos.value = []
  const imgs = (v.photos && v.photos.length) ? v.photos : (v.photo_path ? [v.photo_path] : [])
  existingPhotos.value = imgs.slice()
  previews.value = imgs.map((p: string) => imgUrl(p))
  viewerIndex.value = 0
  error.value = ''
  detailDialog.value = false
  registerDialog.value = true
}
function nextPhoto() {
  if (previews.value.length <= 1) return
  viewerIndex.value = (viewerIndex.value + 1) % previews.value.length
}
function prevPhoto() {
  if (previews.value.length <= 1) return
  viewerIndex.value = (viewerIndex.value - 1 + previews.value.length) % previews.value.length
}

async function submit() {
  error.value = ''
  notice.value = ''
  if (!complete.value) {
    error.value = 'Revise los campos marcados antes de confirmar.'
    return
  }
  saving.value = true
  try {
    const body = new FormData()
    body.append('data', JSON.stringify({
      vin: form.value.vin.trim().toUpperCase(),
      plate: form.value.plate.trim().toUpperCase(),
      serial_number: form.value.serial_number.trim().toUpperCase(),
      brand: form.value.brand.trim(),
      model: form.value.model.trim(),
      year: form.value.year,
      version: form.value.version.trim(),
      color: form.value.color.trim(),
      mileage: form.value.mileage,
    }))
    for (const p of photos.value) {
      body.append('photos', p)
    }
    if (editing.value) {
      body.append('keep_photos', JSON.stringify(existingPhotos.value))
    }
    let data: any
    if (editing.value) {
      const res = await api.put(`/vehicles/${editing.value.id}`, body)
      data = res.data
      notice.value = `Vehículo ${data.plate} (${data.brand} ${data.model}) actualizado correctamente.`
    } else {
      const res = await api.post('/vehicles', body)
      data = res.data
      notice.value = `Vehículo ${data.plate} (${data.brand} ${data.model}) registrado sin afiliación. Afrílelo desde Panel de clientes.`
    }
    snackbar.value = true
    registerDialog.value = false
    editing.value = null
    editingScreen.value = false
    reset()
    await load()
  } catch (e: any) {
    const detail = e.response?.data?.detail
    if (detail?.errores) error.value = detail.errores.map((d: { mensaje: string }) => d.mensaje).join(' · ')
    else if (Array.isArray(detail)) error.value = detail.map((d: any) => d.msg ?? d.message).join(' · ')
    else if (typeof detail === 'object' && detail?.message) error.value = detail.message
    else error.value = detail?.msg || detail || 'No se pudo registrar el vehículo.'
  } finally {
    saving.value = false
  }
}

function formatDate(value: string) {
  return new Date(value).toLocaleDateString('es-MX', { day: '2-digit', month: 'short', year: 'numeric' })
}

function imgUrl(p: string) {
  if (!p) return ''
  return p.startsWith('http') ? p : apiBaseUrl + p
}

onMounted(load)
</script>

<template>
  <div>
    <div class="d-flex flex-wrap align-center mb-6 panel-head">
      <div>
        <div class="text-overline text-primary font-weight-bold">Módulo de vehículos</div>
        <h2 class="text-h4 font-weight-bold">Vehículos</h2>
        <p class="text-body-2 text-medium-emphasis mb-0">
          Listado de vehículos en {{ branchName || 'la sucursal activa' }}. Seleccione un registro para ver el detalle completo.
        </p>
      </div>
      <v-spacer />
      <v-chip v-if="vehicles.length" variant="tonal" color="primary" prepend-icon="mdi-car-cog" class="mr-2">
        {{ vehicles.length }} registrado{{ vehicles.length === 1 ? '' : 's' }}
      </v-chip>
      <v-btn color="accent" prepend-icon="mdi-plus" @click="openRegister">Alta de vehículo</v-btn>
    </div>

    <v-alert v-if="error && !registerDialog" type="error" variant="tonal" closable class="mb-4" @click:close="error = ''">{{ error }}</v-alert>

    <v-card class="panel-card" flat>
      <v-card-item>
        <v-card-title class="text-subtitle-1 font-weight-bold">Catálogo de vehículos</v-card-title>
        <v-card-subtitle>Seleccione un registro para abrir el panel con todos sus datos.</v-card-subtitle>
        <template #append>
          <v-text-field v-model="search" density="compact" variant="solo" flat hide-details prepend-inner-icon="mdi-magnify" placeholder="Buscar por placa, VIN, marca, modelo o cliente" style="max-width: 320px" />
        </template>
      </v-card-item>
      <v-divider />
      <v-progress-linear v-if="loading" indeterminate color="primary" />
      <v-table density="comfortable" hover>
        <thead>
          <tr>
            <th>Vehículo</th>
            <th>Placa / VIN</th>
            <th>Cliente</th>
            <th>Año / Color</th>
            <th>Estado</th>
            <th>Alta</th>
            <th class="text-right">Acciones</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="v in filtered" :key="v.id" style="cursor: pointer" :class="{ 'bg-surface-variant': (v.state || 'ACTIVO') !== 'ACTIVO' }" @click="openDetail(v)">
            <td>
              <div class="d-flex align-center">
                <v-avatar size="38" rounded="lg" color="surface-variant" class="mr-3">
                  <img v-if="(v.photos && v.photos.length) ? imgUrl(v.photos[0]) : (v.photo_path ? imgUrl(v.photo_path) : '')" :src="(v.photos && v.photos.length) ? imgUrl(v.photos[0]) : (v.photo_path ? imgUrl(v.photo_path) : '')" :alt="v.plate" style="width: 100%; height: 100%; object-fit: cover;" />
                  <v-icon v-else size="20">mdi-car</v-icon>
                </v-avatar>
                <div>
                  <div class="font-weight-medium">{{ v.brand }} {{ v.model }}</div>
                  <div class="text-caption text-medium-emphasis">{{ v.version }}</div>
                </div>
              </div>
            </td>
            <td>
              <div class="font-weight-medium">{{ v.plate }}</div>
              <div class="text-caption text-medium-emphasis">VIN {{ v.vin }}</div>
            </td>
            <td>
              <div v-if="v.client_name">{{ v.client_name }}</div>
              <v-chip v-else size="x-small" variant="tonal" color="warning">Sin afiliar</v-chip>
            </td>
            <td>
              <div>{{ v.year }}</div>
              <div class="text-caption text-medium-emphasis">{{ v.color }}<span v-if="v.mileage !== null"> · {{ v.mileage.toLocaleString('es-MX') }} km</span></div>
            </td>
            <td>
              <v-chip size="small" variant="tonal" :color="(v.state || 'ACTIVO') === 'ACTIVO' ? 'success' : 'warning'" :prepend-icon="(v.state || 'ACTIVO') === 'ACTIVO' ? 'mdi-check-circle' : 'mdi-pause-circle'">
                {{ v.state || 'ACTIVO' }}
              </v-chip>
            </td>
            <td class="text-caption">{{ formatDate(v.created_at) }}</td>
            <td class="text-right" @click.stop>
              <div class="d-flex justify-end ga-1">
                <v-tooltip text="Ver detalle">
                  <template #activator="{ props }">
                    <v-btn v-bind="props" size="small" variant="text" color="info" icon="mdi-eye-outline" @click="openDetail(v)" />
                  </template>
                </v-tooltip>
                <v-tooltip text="Editar">
                  <template #activator="{ props }">
                    <v-btn v-bind="props" size="small" variant="text" color="primary" icon="mdi-pencil-outline" @click="openEdit(v)" />
                  </template>
                </v-tooltip>
                <v-tooltip :text="(v.state || 'ACTIVO') === 'ACTIVO' ? 'Suspender vehículo' : 'Activar vehículo'">
                  <template #activator="{ props }">
                    <v-btn v-bind="props" size="small" variant="text" :color="(v.state || 'ACTIVO') === 'ACTIVO' ? 'warning' : 'success'" :icon="(v.state || 'ACTIVO') === 'ACTIVO' ? 'mdi-pause-circle-outline' : 'mdi-play-circle-outline'" @click="openStatusDialog(v)" />
                  </template>
                </v-tooltip>
              </div>
            </td>
          </tr>
          <tr v-if="!filtered.length && !loading">
            <td colspan="7" class="text-center text-medium-emphasis py-8">
              <v-icon size="40" class="mb-2">mdi-car-search-outline</v-icon>
              <div>{{ vehicles.length ? 'Ningún vehículo coincide con el filtro.' : 'Aún no hay vehículos registrados.' }}</div>
            </td>
          </tr>
        </tbody>
      </v-table>
    </v-card>

    <v-dialog v-model="detailDialog" max-width="900">
      <v-card>
        <v-card-title class="text-h6 font-weight-bold">Detalle del vehículo</v-card-title>
        <v-card-subtitle v-if="selected">{{ selected.plate }} · {{ selected.brand }} {{ selected.model }} {{ selected.year }}</v-card-subtitle>
        <v-card-text v-if="selected" class="pt-4">
          <v-row>
            <v-col cols="12" md="6">
              <div class="text-overline text-primary font-weight-bold mb-2">Datos generales</div>
              <v-list density="compact" class="bg-surface-variant rounded-lg">
                <v-list-item title="VIN" :subtitle="selected.vin" />
                <v-list-item title="Placa" :subtitle="selected.plate" />
                <v-list-item title="Número de serie" :subtitle="selected.serial_number || '-'" />
                <v-list-item title="Marca / Modelo / Versión" :subtitle="`${selected.brand} ${selected.model} · ${selected.version}`" />
                <v-list-item title="Año / Color" :subtitle="`${selected.year} · ${selected.color}`" />
                <v-list-item title="Kilometraje" :subtitle="selected.mileage !== null ? `${selected.mileage.toLocaleString('es-MX')} km` : 'No registrado'" />
                <v-list-item title="Cliente" :subtitle="selected.client_name || 'Sin afiliar'" />
                <v-list-item title="Alta" :subtitle="formatDate(selected.created_at)" />
              </v-list>
            </v-col>
            <v-col cols="12" md="6">
              <div class="text-overline text-primary font-weight-bold mb-2">Imágenes</div>
              <v-row dense>
                <v-col v-for="(p, idx) in (selected.photos && selected.photos.length ? selected.photos : (selected.photo_path ? [selected.photo_path] : []))" :key="idx" cols="6">
                  <v-sheet rounded="lg" class="overflow-hidden position-relative" style="height: 150px; cursor: zoom-in" @click="openPhotoViewerFromList((selected.photos && selected.photos.length ? selected.photos : (selected.photo_path ? [selected.photo_path] : [])), idx)">
                    <img :src="imgUrl(p)" style="width: 100%; height: 100%; object-fit: cover" />
                  </v-sheet>
                </v-col>
                <v-col v-if="!(selected.photos && selected.photos.length) && !selected.photo_path" cols="12">
                  <v-alert type="info" variant="tonal" density="compact">Sin fotografías registradas.</v-alert>
                </v-col>
              </v-row>
            </v-col>
          </v-row>
        </v-card-text>
        <v-divider />
        <v-card-actions class="pa-4">
          <v-spacer />
          <v-btn variant="text" @click="detailDialog = false">Cerrar</v-btn>
          <v-btn color="primary" prepend-icon="mdi-pencil-outline" @click="editFromDetail">Editar vehículo</v-btn>
        </v-card-actions>
      </v-card>
    </v-dialog>

    <v-dialog v-model="registerDialog" :fullscreen="editingScreen" :max-width="editingScreen ? undefined : 1100" persistent>
      <v-card :rounded="editingScreen ? '0' : undefined" :min-height="editingScreen ? '100vh' : undefined">
        <v-toolbar v-if="editingScreen" color="primary" density="comfortable">
          <v-btn icon="mdi-arrow-left" variant="text" @click="registerDialog = false; reset(); editing = null; editingScreen = false" />
          <v-toolbar-title>Editar vehículo</v-toolbar-title>
          <v-chip color="white" variant="outlined" size="small">Todos los datos principales son obligatorios</v-chip>
        </v-toolbar>
        <v-card-title v-else class="text-h6 font-weight-bold">Alta de vehículo</v-card-title>
        <v-card-subtitle class="pt-2">{{ editing ? 'Pantalla de edición: complete todos los datos principales y guarde los cambios.' : `Registre el vehículo en ${branchName || 'la sucursal activa'}. Quedará sin afiliación hasta que lo asocie desde el panel de clientes.` }}</v-card-subtitle>
        <v-card-text class="pt-4">
          <v-alert v-if="error" type="error" variant="tonal" closable class="mb-4" @click:close="error = ''">{{ error }}</v-alert>
          <v-row>
            <v-col cols="12" lg="8">
              <v-card flat variant="outlined">
                <v-card-item>
                  <v-card-title class="text-subtitle-1 font-weight-bold">Datos del vehículo</v-card-title>
                  <v-card-subtitle>Los campos marcados con * son obligatorios.</v-card-subtitle>
                </v-card-item>
                <v-divider />
                <v-card-text class="pa-6">
                  <v-row dense>
                    <v-col cols="12" md="6">
                      <v-text-field v-model="form.vin" label="VIN *" placeholder="3HGB4C5A1NT123456" prepend-inner-icon="mdi-barcode" :append-inner-icon="editing ? 'mdi-lock-outline' : undefined" maxlength="17" :readonly="!!editing" :error="!!form.vin && !vinOk" :hint="editing ? 'El VIN se asigna al registrar el vehículo y no puede modificarse.' : '17 caracteres. Sin I, O ni Q.'" persistent-hint class="mb-4" @input="form.vin = form.vin.toUpperCase()" />
                    </v-col>
                    <v-col cols="12" md="6">
                      <v-text-field v-model="form.plate" label="Placa *" placeholder="ABC-123-D" prepend-inner-icon="mdi-card-text-outline" maxlength="12" :error="!!form.plate && !plateOk" hint="Letras y números." persistent-hint class="mb-4" @input="form.plate = form.plate.toUpperCase()" />
                    </v-col>
                    <v-col cols="12" md="6">
                      <v-text-field v-model="form.serial_number" label="Número de serie *" prepend-inner-icon="mdi-hash" :error="!!form.serial_number && form.serial_number.trim().length < 4" hint="Identificador del fabricante." persistent-hint class="mb-4" @input="form.serial_number = form.serial_number.toUpperCase()" />
                    </v-col>
                    <v-col cols="12" md="6">
                      <v-text-field v-model="form.brand" label="Marca *" placeholder="Nissan" prepend-inner-icon="mdi-factory" :error="!!form.brand && form.brand.trim().length < 2" hide-details="auto" class="mb-4" />
                    </v-col>
                    <v-col cols="12" md="6">
                      <v-text-field v-model="form.model" label="Modelo *" placeholder="Versa" prepend-inner-icon="mdi-car-estate" :error="!!form.model && !form.model.trim()" hide-details="auto" class="mb-4" />
                    </v-col>
                    <v-col cols="12" md="3">
                      <v-text-field v-model.number="form.year" label="Año *" type="number" prepend-inner-icon="mdi-calendar" :error="!!form.year && !yearOk" hide-details="auto" class="mb-4" />
                    </v-col>
                    <v-col cols="12" md="3">
                      <v-text-field v-model="form.version" label="Versión *" placeholder="SR" prepend-inner-icon="mdi-tune" :error="!!form.version && !form.version.trim()" hide-details="auto" class="mb-4" />
                    </v-col>
                    <v-col cols="12" md="4">
                      <v-text-field v-model="form.color" label="Color *" placeholder="Blanco perla" prepend-inner-icon="mdi-palette" :error="!!form.color && form.color.trim().length < 3" hide-details="auto" class="mb-4" />
                    </v-col>
                    <v-col cols="12" md="4">
                      <v-text-field v-model.number="form.mileage" label="Kilometraje *" type="number" prepend-inner-icon="mdi-gauge" :error="form.mileage !== null && !mileageOk" hint="Dato obligatorio, de 0 a 2,000,000 km." persistent-hint />
                    </v-col>
                  </v-row>
                </v-card-text>
              </v-card>
            </v-col>
            <v-col cols="12" lg="4">
              <v-card flat variant="outlined">
                <v-card-item>
                  <v-card-title class="text-subtitle-1 font-weight-bold">Imágenes del vehículo</v-card-title>
                  <v-card-subtitle>{{ editing ? 'Puede agregar fotos nuevas. Se conservan las existentes.' : 'Puede subir entre 3 y 5 fotos (opcional).' }}</v-card-subtitle>
                </v-card-item>
                <v-divider />
                <v-card-text class="pa-6">
                  <v-row dense>
                    <v-col v-for="(p, idx) in previews" :key="idx" cols="6">
                      <v-sheet rounded="lg" class="overflow-hidden position-relative" style="height: 110px; cursor: zoom-in">
                        <img :src="p" style="width: 100%; height: 100%; object-fit: cover" @click="openPhotoViewer(idx)" />
                        <v-btn icon size="x-small" color="error" style="position: absolute; top: 4px; right: 4px" @click="idx < existingPhotos.length ? removeExistingPhoto(idx) : removePhoto(idx)"><v-icon size="14">mdi-close</v-icon></v-btn>
                      </v-sheet>
                    </v-col>
                  </v-row>
                  <v-file-input
                    :model-value="[]"
                    multiple
                    label="Seleccionar fotos"
                    accept="image/jpeg,image/png,image/webp"
                    prepend-icon=""
                    prepend-inner-icon="mdi-camera"
                    show-size
                    persistent-hint
                    :hint="`JPG, PNG o WebP. Máximo 15 MB. ${existingPhotos.length + photos.length}/5 fotos.`"
                    @update:model-value="pickPhotos"
                  />
                  <div v-if="previews.length > 1" class="d-flex align-center justify-center ga-2 mt-3">
                    <v-btn size="small" variant="tonal" icon="mdi-chevron-left" @click="prevPhoto" />
                    <div class="text-caption text-medium-emphasis">{{ viewerIndex + 1 }} / {{ previews.length }}</div>
                    <v-btn size="small" variant="tonal" icon="mdi-chevron-right" @click="nextPhoto" />
                    <v-btn size="small" variant="text" prepend-icon="mdi-magnify-plus" @click="openPhotoViewer(viewerIndex)">Ampliar</v-btn>
                  </div>
                  <div v-else-if="previews.length === 1" class="text-center mt-3">
                    <v-btn size="small" variant="text" prepend-icon="mdi-magnify-plus" @click="openPhotoViewer(0)">Ampliar</v-btn>
                  </div>
                </v-card-text>
              </v-card>
            </v-col>
          </v-row>
        </v-card-text>
        <v-divider />
        <v-card-actions class="pa-4">
          <v-btn variant="text" @click="registerDialog = false; reset(); editing = null; editingScreen = false">Cancelar</v-btn>
          <v-spacer />
          <v-btn variant="text" @click="reset()" v-if="!editing">Limpiar</v-btn>
          <v-btn color="accent" :prepend-icon="editing ? 'mdi-content-save' : 'mdi-plus'" :loading="saving" :disabled="saving || !complete" @click="submit">{{ editing ? 'Guardar cambios' : 'Registrar vehículo' }}</v-btn>
        </v-card-actions>
      </v-card>
    </v-dialog>

    <v-dialog v-model="statusDialog" max-width="520">
      <v-card>
        <v-card-title class="text-h6 font-weight-bold">
          {{ statusNext === 'SUSPENDIDO' ? 'Suspender vehículo' : 'Activar vehículo' }}
        </v-card-title>
        <v-card-subtitle v-if="statusTarget">{{ statusTarget.plate }} · {{ statusTarget.brand }} {{ statusTarget.model }}</v-card-subtitle>
        <v-card-text class="pt-4">
          <v-alert :type="statusNext === 'SUSPENDIDO' ? 'warning' : 'success'" variant="tonal" density="comfortable">
            <template v-if="statusNext === 'SUSPENDIDO'">
              Va a suspender este vehículo. Confirme la acción para continuar.
              <div class="mt-2 text-caption">Un vehículo afiliado no puede suspenderse hasta quitar su afiliación con el cliente.</div>
            </template>
            <template v-else>
              Va a activar este vehículo nuevamente. Confirme la acción para continuar.
            </template>
          </v-alert>
        </v-card-text>
        <v-divider />
        <v-card-actions class="pa-4">
          <v-spacer />
          <v-btn variant="text" @click="statusDialog = false">Cancelar</v-btn>
          <v-btn :color="statusNext === 'SUSPENDIDO' ? 'warning' : 'success'" :loading="statusBusy" @click="confirmStatusChange">Confirmar</v-btn>
        </v-card-actions>
      </v-card>
    </v-dialog>

    <v-dialog v-model="viewerDialog" max-width="900">
      <v-card>
        <v-card-title class="d-flex align-center">
          <span>Vista previa de imágenes</span>
          <v-spacer />
          <v-btn icon="mdi-close" variant="text" @click="viewerDialog = false" />
        </v-card-title>
        <v-divider />
        <v-card-text class="pa-0" style="background: #000">
          <div class="d-flex align-center justify-center" style="position: relative; min-height: 60vh">
            <v-btn icon="mdi-chevron-left" variant="tonal" color="white" style="position: absolute; left: 12px; z-index: 1" @click="prevPhoto" />
            <img :src="previews[viewerIndex]" style="max-width: 100%; max-height: 80vh; object-fit: contain" />
            <v-btn icon="mdi-chevron-right" variant="tonal" color="white" style="position: absolute; right: 12px; z-index: 1" @click="nextPhoto" />
          </div>
        </v-card-text>
        <v-card-actions class="justify-center">
          <div class="text-caption">{{ viewerIndex + 1 }} / {{ previews.length }}</div>
        </v-card-actions>
      </v-card>
    </v-dialog>

    <v-snackbar v-model="snackbar" color="success" timeout="5000" location="bottom right">
      <div class="d-flex align-center">
        <v-icon class="mr-2">mdi-check-circle</v-icon>{{ notice }}
      </div>
    </v-snackbar>
  </div>
</template>
