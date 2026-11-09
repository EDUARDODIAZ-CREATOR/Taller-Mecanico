<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { api, apiBaseUrl } from '../api'

type PostalMatch = { cp: string; colonia: string; tipo_asentamiento: string | null; municipio: string; estado: string; ciudad: string | null }
type Workshop = {
  id: number
  name: string
  rfc: string | null
  email: string | null
  photo_path: string | null
  postal_code: string | null
  state?: string | null
  street?: string | null
  exterior_number?: string | null
  localidad?: string | null
  entidad?: string | null
  entidad_code?: string | null
  municipio?: string | null
  active?: number | boolean
  created_at?: string | null
}

const MAX_MB = 15
const form = ref({
  name: '', rfc: '', email: '',
  street: '', exterior_number: '', postal_code: '',
  localidad: '', entidad: '', entidad_code: '', municipio: '',
})
const entidades = ref<{ name: string; code: string | null }[]>([])
const municipios = ref<{ name: string }[]>([])
const localidades = ref<{ name: string }[]>([])
const geoLoading = ref('')

const photo = ref<File | null>(null)
const preview = ref('')
const existingPhotoPath = ref('')
const error = ref('')
const notice = ref('')
const snackbar = ref(false)
const saving = ref(false)
const looking = ref(false)
const postalInfo = ref('')
const reverseResults = ref<PostalMatch[]>([])
const searchingReverse = ref(false)

const workshops = ref<Workshop[]>([])
const search = ref('')
const detailDialog = ref(false)
const selected = ref<Workshop | null>(null)
const registerDialog = ref(false)
const editing = ref<Workshop | null>(null)
const editingScreen = ref(false)

const filtered = computed(() => {
  const term = search.value.trim().toLowerCase()
  if (!term) return workshops.value
  return workshops.value.filter((w) =>
    w.name.toLowerCase().includes(term) ||
    (w.rfc || '').toLowerCase().includes(term) ||
    (w.email || '').toLowerCase().includes(term)
  )
})

function imgUrl(p: string | null | undefined) {
  if (!p) return ''
  return p.startsWith('http') ? p : apiBaseUrl + p
}

function formatDate(value: string | null | undefined) {
  if (!value) return '—'
  return new Date(value).toLocaleDateString('es-MX', { day: '2-digit', month: 'short', year: 'numeric' })
}

const rfcOk = computed(() => /^[A-ZÑ&]{3,4}\d{6}[A-Z0-9]{3}$/.test(form.value.rfc.trim().toUpperCase().replace(/[\s-]/g, '')))
const cpOk = computed(() => /^\d{5}$/.test(form.value.postal_code.trim()))
const baseComplete = computed(() =>
  form.value.name.trim().length >= 3 && rfcOk.value && !!form.value.email.trim()
  && form.value.street.trim().length >= 3 && form.value.exterior_number.trim().length >= 1
  && cpOk.value && !!form.value.localidad.trim() && !!form.value.entidad.trim()
  && !!form.value.entidad_code.trim() && !!form.value.municipio.trim()
)
const canSubmit = computed(() => {
  if (saving.value) return false
  if (!baseComplete.value) return false
  if (editing.value) return !!(photo.value || existingPhotoPath.value || preview.value)
  return !!photo.value
})

async function loadEntidades() {
  try { entidades.value = (await api.get('/geo/entidades')).data } catch { entidades.value = [] }
}

function pickName(value: any): string {
  if (typeof value === 'string') return value
  return value?.name ?? ''
}

async function onEntidadChange(value: any) {
  const name = pickName(value)
  form.value.municipio = ''
  form.value.localidad = ''
  municipios.value = []
  localidades.value = []
  const ent = entidades.value.find((e) => e.name === name)
  form.value.entidad_code = ent?.code || ''
  if (!name) return
  geoLoading.value = 'municipio'
  try { municipios.value = (await api.get('/geo/municipios', { params: { entidad: name } })).data } catch { municipios.value = [] }
  finally { geoLoading.value = '' }
}

async function onMunicipioChange(value: any) {
  const name = pickName(value)
  form.value.localidad = ''
  localidades.value = []
  if (!name) return
  geoLoading.value = 'localidad'
  try { localidades.value = (await api.get('/geo/localidades', { params: { entidad: pickName(form.value.entidad), municipio: name } })).data } catch { localidades.value = [] }
  finally { geoLoading.value = '' }
}

function reset() {
  form.value = { name: '', rfc: '', email: '', street: '', exterior_number: '', postal_code: '', localidad: '', entidad: '', entidad_code: '', municipio: '' }
  photo.value = null
  preview.value = ''
  existingPhotoPath.value = ''
  error.value = ''
  postalInfo.value = ''
  reverseResults.value = []
}

function pickPhoto(value: File | File[] | null) {
  const file = Array.isArray(value) ? value[0] || null : value
  error.value = ''
  if (!file) {
    photo.value = null
    preview.value = existingPhotoPath.value ? imgUrl(existingPhotoPath.value) : ''
    return
  }
  if (!['image/jpeg', 'image/png', 'image/webp'].includes(file.type)) {
    photo.value = null; preview.value = existingPhotoPath.value ? imgUrl(existingPhotoPath.value) : ''
    error.value = 'La imagen debe estar en formato JPG, PNG o WebP.'; return
  }
  if (file.size > MAX_MB * 1024 * 1024) {
    photo.value = null; preview.value = existingPhotoPath.value ? imgUrl(existingPhotoPath.value) : ''
    error.value = `La imagen supera el límite de ${MAX_MB} MB (pesa ${(file.size / 1024 / 1024).toFixed(1)} MB).`; return
  }
  photo.value = file
  preview.value = URL.createObjectURL(file)
}

async function lookupPostalCode() {
  postalInfo.value = ''
  reverseResults.value = []
  if (!cpOk.value) return
  looking.value = true
  try {
    const { data } = await api.get(`/postal-codes/${form.value.postal_code.trim()}`)
    const match = data.matches[0]
    form.value.entidad = match.estado
    const entidad = entidades.value.find((e) => e.name === match.estado)
    form.value.entidad_code = entidad?.code || ''
    form.value.municipio = match.municipio || ''
    await Promise.all([
      (async () => { try { municipios.value = (await api.get('/geo/municipios', { params: { entidad: match.estado } })).data } catch { municipios.value = [] } })(),
      (async () => { try { localidades.value = (await api.get('/geo/localidades', { params: { entidad: match.estado, municipio: match.municipio || match.estado } })).data } catch { localidades.value = [] } })(),
    ])
    form.value.localidad = match.colonia || ''
    // Si hay catálogo (listas con datos) y múltiples coincidencias, permitir elegir; si no hay catálogo, conservar valores autocompletados/manuales.
    if (localidades.value.length > 0 && data.count > 1 && !localidades.value.some((l) => l.name === match.colonia)) {
      form.value.localidad = ''
    }
    if (municipios.value.length > 0 && form.value.municipio && !municipios.value.some((m) => m.name === match.municipio)) {
      // conservar valor autocompletado aunque no esté en lista
    }
    const origen = data.source === 'external' ? 'una fuente externa' : 'el catálogo de Correos de México'
    postalInfo.value = data.count > 1
      ? `El código postal ${data.postal_code} cubre ${data.count} localidades (datos desde ${origen}). Verifique/seleccione la localidad y municipio correctos.`
      : `Datos del código postal ${data.postal_code} aplicados desde ${origen}. Verifique municipio/localidad si es necesario.`
  } catch (e: any) {
    const digitado = form.value.postal_code.trim()
    const detalle = e.response?.data?.detail?.message
    postalInfo.value = (detalle ? `${detalle}. ` : 'No se encontró el código postal. ') + `Verifique los ${digitado.length} dígitos o capture la dirección manualmente.`
  } finally { looking.value = false }
}

async function searchReverse() {
  reverseResults.value = []
  if (!form.value.localidad.trim() && !form.value.municipio.trim() && !form.value.entidad.trim()) return
  searchingReverse.value = true
  try {
    const { data } = await api.get('/postal-codes', { params: { neighborhood: form.value.localidad.trim() || undefined, municipality: form.value.municipio.trim() || undefined, state: form.value.entidad.trim() || undefined } })
    reverseResults.value = data.matches
    if (!data.count) postalInfo.value = 'No encontramos esa combinación. Pruebe con menos datos o revise la escritura.'
  } catch (e: any) {
    postalInfo.value = e.response?.data?.detail?.message || 'No se pudo consultar el catálogo.'
  } finally { searchingReverse.value = false }
}

function usePostalCode(match: PostalMatch) {
  form.value.postal_code = match.cp
  form.value.localidad = match.colonia
  form.value.municipio = match.municipio
  form.value.entidad = match.estado
  const entidad = entidades.value.find((e) => e.name === match.estado)
  form.value.entidad_code = entidad?.code || ''
  reverseResults.value = []
  postalInfo.value = `Código postal ${match.cp} aplicado.`
}

async function load() {
  try { workshops.value = (await api.get('/workshops')).data } catch { workshops.value = [] }
}

function openDetail(w: Workshop) { selected.value = w; detailDialog.value = true }

async function loadGeoForEdit(w: Workshop) {
  if (w.entidad) {
    try { municipios.value = (await api.get('/geo/municipios', { params: { entidad: w.entidad } })).data } catch { municipios.value = [] }
  }
  if (w.entidad && w.municipio) {
    try { localidades.value = (await api.get('/geo/localidades', { params: { entidad: w.entidad, municipio: w.municipio } })).data } catch { localidades.value = [] }
  }
}

function openEdit(w: Workshop) {
  editing.value = w
  editingScreen.value = true
  reset()
  form.value = {
    name: w.name || '', rfc: (w.rfc || '').toUpperCase(), email: w.email || '',
    street: w.street || '', exterior_number: w.exterior_number || '', postal_code: w.postal_code || '',
    localidad: w.localidad || '', entidad: w.entidad || w.state || '', entidad_code: w.entidad_code || '', municipio: w.municipio || '',
  }
  existingPhotoPath.value = w.photo_path || ''
  preview.value = w.photo_path ? imgUrl(w.photo_path) : ''
  registerDialog.value = true
  loadGeoForEdit(w)
}

function editFromDetail() {
  if (!selected.value) return
  const w = selected.value
  detailDialog.value = false
  openEdit(w)
}

function openCreate() {
  editing.value = null
  editingScreen.value = false
  reset()
  registerDialog.value = true
}

function closeForm() {
  registerDialog.value = false
  editing.value = null
  editingScreen.value = false
  reset()
}

async function submit() {
  error.value = ''
  if (!canSubmit.value) {
    error.value = editing.value ? 'Revise los campos obligatorios. Se conservará la foto actual si no selecciona una nueva.' : 'Revise los campos marcados. La foto y el RFC son obligatorios.'
    return
  }
  saving.value = true
  try {
    const body = new FormData()
    body.append('data', JSON.stringify({
      name: form.value.name.trim(), rfc: form.value.rfc.trim().toUpperCase(), email: form.value.email.trim(),
      street: form.value.street.trim(), exterior_number: form.value.exterior_number.trim(), postal_code: form.value.postal_code.trim(),
      localidad: form.value.localidad.trim(), entidad: form.value.entidad.trim(), entidad_code: form.value.entidad_code.trim(), municipio: form.value.municipio.trim(),
    }))
    if (photo.value) body.append('photo', photo.value as File)
    let data: any
    if (editing.value) {
      const res = await api.put(`/workshops/${editing.value.id}`, body)
      data = res.data
      notice.value = `Taller ${data.name} actualizado correctamente.`
    } else {
      const res = await api.post('/workshops', body)
      data = res.data
      notice.value = `Taller ${data.name} registrado correctamente. Ya aparece en la lista de sucursales del inicio de sesión.`
    }
    snackbar.value = true
    closeForm()
    await load()
  } catch (e: any) {
    const detail = e.response?.data?.detail
    if (detail?.errores) error.value = detail.errores.map((d: { mensaje: string }) => d.mensaje).join(' · ')
    else if (Array.isArray(detail)) error.value = detail.map((d: any) => d.msg ?? d.message).join(' · ')
    else if (typeof detail === 'object' && detail?.message) error.value = detail.message
    else error.value = detail?.msg || detail || (editing.value ? 'No se pudo actualizar el taller.' : 'No se pudo registrar el taller.')
  } finally { saving.value = false }
}

onMounted(async () => { await Promise.all([load(), loadEntidades()]) })

watch(() => form.value.postal_code, async (value, previous) => {
  const digits = value.trim()
  if (digits.length === 5 && cpOk.value && digits !== (previous || '').trim()) await lookupPostalCode()
})
</script>

<template>
  <div>
    <div class="d-flex flex-wrap align-center mb-6 panel-head">
      <div>
        <div class="text-overline text-primary font-weight-bold">Configuración del negocio</div>
        <h2 class="text-h4 font-weight-bold">Talleres</h2>
        <p class="text-body-2 text-medium-emphasis mb-0">Listado de talleres/sucursales. Revise el detalle completo, edite información o registre un nuevo taller.</p>
      </div>
      <v-spacer />
      <v-chip v-if="workshops.length" variant="tonal" color="primary" prepend-icon="mdi-store-check-outline" class="mr-2">{{ workshops.length }} en el sistema</v-chip>
      <v-btn color="accent" prepend-icon="mdi-plus" @click="openCreate">Alta de taller</v-btn>
    </div>

    <v-alert v-if="error && !registerDialog" type="error" variant="tonal" closable class="mb-4" @click:close="error = ''">{{ error }}</v-alert>

    <v-card class="panel-card" flat>
      <v-card-item>
        <v-card-title class="text-subtitle-1 font-weight-bold">Catálogo de talleres</v-card-title>
        <v-card-subtitle>Seleccione un registro para ver el detalle completo.</v-card-subtitle>
        <template #append>
          <v-text-field v-model="search" density="compact" variant="solo" flat hide-details prepend-inner-icon="mdi-magnify" placeholder="Buscar por nombre, RFC o correo" style="max-width: 280px" />
        </template>
      </v-card-item>
      <v-divider />
      <v-table density="comfortable" hover>
        <thead>
          <tr><th>Taller</th><th>RFC</th><th>Contacto</th><th>Ubicación</th><th class="text-right">Acciones</th></tr>
        </thead>
        <tbody>
          <tr v-for="w in filtered" :key="w.id" style="cursor: pointer" @click="openDetail(w)">
            <td>
              <div class="d-flex align-center">
                <v-avatar size="38" rounded="lg" color="surface-variant" class="mr-3">
                  <img v-if="w.photo_path" :src="imgUrl(w.photo_path)" :alt="w.name" style="width: 100%; height: 100%; object-fit: cover;" />
                  <v-icon v-else size="20">mdi-store</v-icon>
                </v-avatar>
                <div class="font-weight-medium">{{ w.name }}</div>
              </div>
            </td>
            <td>{{ w.rfc || '-' }}</td>
            <td><div class="text-body-2">{{ w.email || '-' }}</div></td>
            <td class="text-caption">{{ w.postal_code ? `CP ${w.postal_code}` : '-' }}</td>
            <td class="text-right" @click.stop>
              <div class="d-flex justify-end ga-1">
                <v-tooltip text="Ver detalle"><template #activator="{ props }"><v-btn v-bind="props" size="small" variant="text" color="info" icon="mdi-eye-outline" @click="openDetail(w)" /></template></v-tooltip>
                <v-tooltip text="Editar"><template #activator="{ props }"><v-btn v-bind="props" size="small" variant="text" color="primary" icon="mdi-pencil-outline" @click="openEdit(w)" /></template></v-tooltip>
              </div>
            </td>
          </tr>
          <tr v-if="!filtered.length">
            <td colspan="5" class="text-center text-medium-emphasis py-8">
              <v-icon size="40" class="mb-2">mdi-store-search-outline</v-icon>
              <div>{{ workshops.length ? 'Ningún taller coincide con el filtro.' : 'Aún no hay talleres registrados.' }}</div>
            </td>
          </tr>
        </tbody>
      </v-table>
    </v-card>

    <!-- Detalle completo -->
    <v-dialog v-model="detailDialog" max-width="980">
      <v-card>
        <v-card-title class="text-h6 font-weight-bold">Detalle del taller</v-card-title>
        <v-card-subtitle v-if="selected">{{ selected.name }}</v-card-subtitle>
        <v-card-text v-if="selected" class="pt-4">
          <v-row>
            <v-col cols="12" md="7">
              <div class="text-overline text-primary font-weight-bold mb-2">Datos generales</div>
              <v-list density="compact" class="bg-surface-variant rounded-lg mb-4">
                <v-list-item title="Nombre del taller" :subtitle="selected.name" />
                <v-list-item title="RFC" :subtitle="selected.rfc || '-'" />
                <v-list-item title="Correo de contacto" :subtitle="selected.email || '-'" />
                <v-list-item title="Fecha de alta" :subtitle="formatDate(selected.created_at)" />
                <v-list-item title="Estado" :subtitle="selected.active === false || selected.active === 0 ? 'INACTIVO' : 'ACTIVO'" />
              </v-list>
              <div class="text-overline text-primary font-weight-bold mb-2">Domicilio</div>
              <v-list density="compact" class="bg-surface-variant rounded-lg">
                <v-list-item title="Calle" :subtitle="selected.street || '-'" />
                <v-list-item title="Número exterior" :subtitle="selected.exterior_number || '-'" />
                <v-list-item title="Código postal" :subtitle="selected.postal_code || '-'" />
                <v-list-item title="Localidad" :subtitle="selected.localidad || '-'" />
                <v-list-item title="Municipio" :subtitle="selected.municipio || '-'" />
                <v-list-item title="Entidad" :subtitle="selected.entidad || selected.state || '-'" />
                <v-list-item title="Clave de entidad (INEGI)" :subtitle="selected.entidad_code || '-'" />
              </v-list>
            </v-col>
            <v-col cols="12" md="5">
              <div class="text-overline text-primary font-weight-bold mb-2">Foto del establecimiento</div>
              <v-sheet rounded="lg" class="overflow-hidden" style="height: 280px">
                <img v-if="selected.photo_path" :src="imgUrl(selected.photo_path)" style="width: 100%; height: 100%; object-fit: cover" />
                <div v-else class="d-flex align-center justify-center h-100 text-medium-emphasis bg-surface-variant">
                  <div class="text-center"><v-icon size="52">mdi-store</v-icon><div class="text-caption mt-1">Sin fotografía</div></div>
                </div>
              </v-sheet>
            </v-col>
          </v-row>
        </v-card-text>
        <v-divider />
        <v-card-actions class="pa-4">
          <v-spacer />
          <v-btn variant="text" @click="detailDialog = false">Cerrar</v-btn>
          <v-btn color="primary" prepend-icon="mdi-pencil-outline" @click="editFromDetail">Editar taller</v-btn>
        </v-card-actions>
      </v-card>
    </v-dialog>

    <!-- Alta (dialog) / Edición (pantalla fullscreen, estilo editar vehículo) -->
    <v-dialog v-model="registerDialog" :fullscreen="editingScreen" :max-width="editingScreen ? undefined : 1100" persistent>
      <v-card :rounded="editingScreen ? '0' : undefined" :min-height="editingScreen ? '100vh' : undefined">
        <v-toolbar v-if="editingScreen" color="primary" density="comfortable">
          <v-btn icon="mdi-arrow-left" variant="text" @click="closeForm" />
          <v-toolbar-title>Editar taller</v-toolbar-title>
          <v-chip color="white" variant="outlined" size="small" class="mr-2">Actualice los datos y guarde los cambios</v-chip>
        </v-toolbar>
        <template v-else>
          <v-card-title class="text-h6 font-weight-bold">Alta de taller mecánico</v-card-title>
          <v-card-subtitle>Registre los datos del taller al que podrán asociarse clientes y operaciones. El alta es similar al registro de vehículos: complete los datos principales y la fotografía.</v-card-subtitle>
        </template>
        <v-card-text class="pt-4">
          <v-alert v-if="error" type="error" variant="tonal" closable class="mb-4" @click:close="error = ''">{{ error }}</v-alert>
          <v-row>
            <v-col cols="12" lg="8">
              <v-card flat :variant="editingScreen ? 'outlined' : 'flat'" class="mb-4">
                <v-card-item>
                  <v-card-title class="text-subtitle-1 font-weight-bold">Datos del taller</v-card-title>
                  <v-card-subtitle>Todos los campos marcados con * son obligatorios.</v-card-subtitle>
                </v-card-item>
                <v-divider />
                <v-card-text class="pa-6">
                  <v-row dense>
                    <v-col cols="12"><v-text-field v-model="form.name" label="Nombre del taller mecánico *" prepend-inner-icon="mdi-store-outline" hide-details="auto" class="mb-4" /></v-col>
                    <v-col cols="12" md="6">
                      <v-text-field v-model="form.rfc" label="RFC *" placeholder="ABC010203AB1" prepend-inner-icon="mdi-identifier" :error="!!form.rfc && !rfcOk" hint="12 o 13 caracteres. Se guarda en mayúsculas." persistent-hint class="mb-4" @input="form.rfc = form.rfc.toUpperCase()" />
                    </v-col>
                    <v-col cols="12" md="6"><v-text-field v-model="form.email" label="Correo de contacto *" type="email" prepend-inner-icon="mdi-email-outline" hide-details="auto" class="mb-4" /></v-col>
                  </v-row>
                </v-card-text>
              </v-card>

              <v-card flat :variant="editingScreen ? 'outlined' : 'flat'">
                <v-card-item>
                  <v-card-title class="text-subtitle-1 font-weight-bold">Domicilio del taller</v-card-title>
                  <v-card-subtitle>Ubicación donde se ofrece el servicio.</v-card-subtitle>
                </v-card-item>
                <v-divider />
                <v-card-text class="pa-6">
                  <v-row dense>
                    <v-col cols="12" md="8"><v-text-field v-model="form.street" label="Calle *" prepend-inner-icon="mdi-road-variant" hide-details="auto" class="mb-4" /></v-col>
                    <v-col cols="12" md="4"><v-text-field v-model="form.exterior_number" label="Número exterior *" prepend-inner-icon="mdi-door" hide-details="auto" class="mb-4" /></v-col>
                    <v-col cols="12" md="6">
                      <v-text-field v-model="form.postal_code" label="Código postal *" placeholder="03100" prepend-inner-icon="mdi-pound" maxlength="5" :error="!!form.postal_code && !cpOk" :append-inner-icon="cpOk ? 'mdi-magnify' : undefined" hint="5 dígitos. Completa la ubicación solo." persistent-hint class="mb-4" @click:append-inner="lookupPostalCode" @blur="lookupPostalCode" @keyup.enter="lookupPostalCode" />
                    </v-col>
                    <v-col cols="12" md="6">
                      <v-text-field v-model="form.entidad_code" label="Clave de entidad *" prepend-inner-icon="mdi-pound-box-outline" readonly hint="INEGI (se completa con la entidad)." persistent-hint class="mb-4" />
                    </v-col>
                    <v-col cols="12"><div class="text-overline text-primary font-weight-bold mb-1">Ubicación INEGI</div></v-col>
                    <v-col cols="12" md="6">
                      <v-select v-model="form.entidad" label="Entidad *" :items="entidades" item-title="name" item-value="name" prepend-inner-icon="mdi-flag-outline" :loading="geoLoading === 'entidad'" hide-details="auto" class="mb-4" @update:model-value="onEntidadChange">
                        <template #item="{ props: p, item }">
                          <v-list-item v-bind="p" :title="item.raw.name">
                            <template #prepend><v-chip v-if="item.raw.code" size="x-small" color="primary" variant="tonal" class="mr-2">{{ item.raw.code }}</v-chip></template>
                          </v-list-item>
                        </template>
                      </v-select>
                    </v-col>
                    <v-col cols="12" md="6">
                      <v-combobox v-model="form.municipio" label="Municipio *" :items="municipios" item-title="name" item-value="name" prepend-inner-icon="mdi-city" :disabled="!form.entidad" :loading="geoLoading === 'municipio'" hide-details="auto" class="mb-4" hint="Seleccione del catálogo o escríbalo manualmente" persistent-hint @update:model-value="onMunicipioChange" />
                    </v-col>
                    <v-col cols="12">
                      <v-combobox v-model="form.localidad" label="Localidad / Colonia *" :items="localidades" item-title="name" item-value="name" prepend-inner-icon="mdi-map-marker-radius-outline" :disabled="!form.municipio" :loading="geoLoading === 'localidad'" hide-details="auto" class="mb-4" hint="Seleccione del catálogo o escríbala manualmente" persistent-hint />
                    </v-col>
                  </v-row>
                  <v-alert v-if="postalInfo" type="info" variant="tonal" density="compact" class="mb-4" :icon="looking || searchingReverse ? 'mdi-loading' : 'mdi-information-outline'">{{ postalInfo }}</v-alert>
                  <v-btn variant="tonal" color="primary" prepend-icon="mdi-magnify" :loading="searchingReverse" class="mb-4" @click="searchReverse">No conozco mi código postal</v-btn>
                  <v-list v-if="reverseResults.length" class="bg-surface-variant rounded-lg" lines="two" density="comfortable">
                    <v-list-item v-for="match in reverseResults" :key="`${match.cp}-${match.colonia}`" :title="`${match.colonia} · ${match.cp}`" :subtitle="`${match.municipio}, ${match.estado}`">
                      <template #append><v-btn size="small" variant="tonal" color="primary" @click="usePostalCode(match)">Usar</v-btn></template>
                    </v-list-item>
                  </v-list>
                </v-card-text>
              </v-card>
            </v-col>
            <v-col cols="12" lg="4">
              <v-card flat :variant="editingScreen ? 'outlined' : 'flat'">
                <v-card-item>
                  <v-card-title class="text-subtitle-1 font-weight-bold">Foto del taller</v-card-title>
                  <v-card-subtitle>{{ editing ? 'Puede conservar la foto actual o seleccionar una nueva.' : 'Imagen para identificar el establecimiento.' }}</v-card-subtitle>
                </v-card-item>
                <v-divider />
                <v-card-text class="pa-6">
                  <v-sheet :color="preview ? 'transparent' : 'surface-variant'" rounded="lg" class="d-flex align-center justify-center mb-4 overflow-hidden" style="height: 220px;">
                    <img v-if="preview" :src="preview" :alt="form.name" style="width: 100%; height: 100%; object-fit: cover;" />
                    <div v-else class="text-center text-medium-emphasis">
                      <v-icon size="46" class="mb-2">mdi-image-plus-outline</v-icon>
                      <div class="text-body-2">Agregue una foto de la fachada</div>
                      <div class="text-caption">o del interior del taller</div>
                    </div>
                  </v-sheet>
                  <v-file-input v-model="photo" :label="editing ? 'Seleccionar nueva foto (opcional)' : 'Seleccionar foto *'" accept="image/jpeg,image/png,image/webp" prepend-icon="" prepend-inner-icon="mdi-camera" show-size persistent-hint :hint="editing ? 'Si no selecciona una nueva, se conservará la foto actual.' : 'JPG, PNG o WebP. Máximo 15 MB.'" @update:model-value="pickPhoto" />
                  <v-alert v-if="editing && existingPhotoPath" type="info" variant="tonal" density="compact" class="mt-3" icon="mdi-image-check">Ya existe una fotografía registrada. Solo cámbiela si es necesario.</v-alert>
                </v-card-text>
              </v-card>
            </v-col>
          </v-row>
        </v-card-text>
        <v-divider />
        <v-card-actions class="pa-4">
          <v-btn variant="text" @click="closeForm">Cancelar</v-btn>
          <v-spacer />
          <v-btn v-if="!editing" variant="text" @click="reset()">Limpiar</v-btn>
          <v-btn color="accent" :prepend-icon="editing ? 'mdi-content-save' : 'mdi-plus'" :loading="saving" :disabled="!canSubmit" @click="submit">{{ editing ? 'Guardar cambios' : 'Registrar taller' }}</v-btn>
        </v-card-actions>
      </v-card>
    </v-dialog>

    <v-snackbar v-model="snackbar" color="success" timeout="5000" location="bottom right">
      <div class="d-flex align-center"><v-icon class="mr-2">mdi-check-circle</v-icon>{{ notice }}</div>
    </v-snackbar>
  </div>
</template>