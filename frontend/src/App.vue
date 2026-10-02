<script setup lang="ts">
import { computed, ref } from 'vue'
import { api } from './api'

type Session = {
  access_token: string
  user: { id: number; full_name: string; email: string; role: string }
  branch: { id: number; name: string }
}
type BranchOption = { title: string; value: number }

const roleLabels: Record<string, string> = {
  ADMINISTRADOR: 'Administrador',
  RECEPCIONISTA: 'Recepción',
  TECNICO_CONSULTOR: 'Técnico consultor',
  CLIENTE: 'Cliente',
  SISTEMA: 'Sistema',
}
const roleIcons: Record<string, string> = {
  ADMINISTRADOR: 'mdi-shield-crown',
  RECEPCIONISTA: 'mdi-account-badge',
  TECNICO_CONSULTOR: 'mdi-account-wrench',
  CLIENTE: 'mdi-account',
  SISTEMA: 'mdi-cog',
}
const roleColors: Record<string, string> = {
  ADMINISTRADOR: 'accent',
  RECEPCIONISTA: 'primary',
  TECNICO_CONSULTOR: 'info',
  CLIENTE: 'success',
  SISTEMA: 'secondary',
}
const branches: BranchOption[] = [
  { title: 'Matriz Centro', value: 1 },
  { title: 'Sucursal Norte', value: 2 },
]

const session = ref<Session | null>(JSON.parse(localStorage.getItem('taller_session') || 'null'))
const login = ref({ email: 'admin@taller.com', password: 'Admin123!', branch_id: 1 })
const client = ref({ full_name: '', email: '', phone: '', notes: '' })
const loginError = ref('')
const formError = ref('')
const notice = ref('')
const duplicate = ref<any>(null)
const loading = ref(false)
const checking = ref(false)
const snackbar = ref(false)

const isStaff = computed(() => ['ADMINISTRADOR', 'RECEPCIONISTA'].includes(session.value?.user.role || ''))
const nameOk = computed(() => /^[A-Za-zÁÉÍÓÚÜÑáéíóúüñ' .-]{3,}$/.test(client.value.full_name.trim()))
const phoneOk = computed(() => !client.value.phone || /^\D*(\d\D*){10,15}$/.test(client.value.phone))
const roleLabel = computed(() => roleLabels[session.value?.user.role || ''] || session.value?.user.role)
const roleIcon = computed(() => roleIcons[session.value?.user.role || ''] || 'mdi-account')
const roleColor = computed(() => roleColors[session.value?.user.role || ''] || 'primary')
const initials = computed(() =>
  (session.value?.user.full_name || '?')
    .split(' ')
    .filter(Boolean)
    .slice(0, 2)
    .map((w) => w[0]!.toUpperCase())
    .join(''),
)

function payload() {
  return {
    full_name: client.value.full_name.trim(),
    email: client.value.email.trim() || null,
    phone: client.value.phone.trim() || null,
    notes: client.value.notes.trim() || null,
  }
}

function resetForm() {
  client.value = { full_name: '', email: '', phone: '', notes: '' }
  duplicate.value = null
  formError.value = ''
}

async function signIn() {
  loginError.value = ''
  try {
    const { data } = await api.post('/auth/login', login.value)
    session.value = data
    localStorage.setItem('taller_token', data.access_token)
    localStorage.setItem('taller_session', JSON.stringify(data))
  } catch (e: any) {
    loginError.value = e.response?.data?.detail || 'No fue posible iniciar sesión'
  }
}

function logout() {
  localStorage.removeItem('taller_token')
  localStorage.removeItem('taller_session')
  session.value = null
  client.value = { full_name: '', email: '', phone: '', notes: '' }
  duplicate.value = null
  formError.value = ''
  notice.value = ''
}

async function checkDuplicate() {
  formError.value = ''
  notice.value = ''
  duplicate.value = null
  if (!nameOk.value) return (formError.value = 'Capture un nombre completo válido.')
  checking.value = true
  try {
    const { data } = await api.post('/clients/duplicate-check', payload())
    if (data.duplicate) duplicate.value = data.client
    else {
      notice.value = 'Sin duplicados por nombre en la sucursal activa. Confirme para guardar.'
      snackbar.value = true
    }
  } catch (e: any) {
    formError.value = e.response?.data?.detail?.msg || e.response?.data?.detail || 'No se pudo validar el registro'
  } finally {
    checking.value = false
  }
}

async function saveClient() {
  formError.value = ''
  notice.value = ''
  if (!nameOk.value || !phoneOk.value) return (formError.value = 'Corrija los campos marcados antes de confirmar.')
  loading.value = true
  try {
    const { data } = await api.post('/clients', payload())
    notice.value = `Cliente ${data.full_name} registrado y auditado correctamente.`
    snackbar.value = true
    resetForm()
  } catch (e: any) {
    const detail = e.response?.data?.detail
    if (typeof detail === 'object' && detail?.message) {
      formError.value = detail.message
      duplicate.value = detail.client
    } else {
      formError.value = detail?.msg || detail || 'No se pudo guardar'
    }
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <v-app>
    <!-- ================= LOGIN ================= -->
    <v-main v-if="!session" class="login-shell">
      <v-container class="fill-height" fluid>
        <v-row justify="center" align="center">
          <v-col cols="12" sm="9" md="6" lg="5" xl="4">
            <v-card elevation="12" class="pa-2">
              <v-card-text class="text-center pt-8">
                <v-avatar size="76" color="primary" class="mb-4 elevation-6">
                  <v-icon size="42" color="white">mdi-wrench</v-icon>
                </v-avatar>
                <h1 class="text-h5 font-weight-bold mb-1">Taller Mecánico</h1>
                <p class="text-body-2 text-medium-emphasis mb-6">Acceso seguro al módulo administrativo</p>
              </v-card-text>

              <v-divider class="mx-8" />

              <v-card-text class="pa-8 pt-6">
                <v-alert v-if="loginError" type="error" variant="tonal" density="compact" class="mb-5" closable @click:close="loginError = ''">
                  {{ loginError }}
                </v-alert>

                <v-text-field
                  v-model="login.email"
                  label="Correo"
                  type="email"
                  prepend-inner-icon="mdi-email-outline"
                  autocomplete="username"
                  hide-details="auto"
                  class="mb-3"
                />
                <v-text-field
                  v-model="login.password"
                  label="Contraseña"
                  type="password"
                  prepend-inner-icon="mdi-lock-outline"
                  autocomplete="current-password"
                  hide-details="auto"
                  class="mb-3"
                  @keyup.enter="signIn"
                />
                <v-select
                  v-model="login.branch_id"
                  label="Sucursal activa"
                  :items="branches"
                  prepend-inner-icon="mdi-store-outline"
                  hide-details="auto"
                  class="mb-6"
                />

                <v-btn block size="large" color="primary" prepend-icon="mdi-login-variant" class="text-uppercase font-weight-bold" @click="signIn">
                  Iniciar sesión
                </v-btn>
              </v-card-text>

              <v-divider class="mx-8" />
              <v-card-text class="text-center text-caption text-medium-emphasis py-4">
                Credenciales de demostración: <strong>admin@taller.com</strong> / <strong>Admin123!</strong>
              </v-card-text>
            </v-card>
          </v-col>
        </v-row>
      </v-container>
    </v-main>

    <!-- ================= APLICACIÓN ================= -->
    <template v-else>
      <v-app-bar color="primary" elevation="4" height="68">
        <template #prepend>
          <v-avatar color="accent" size="38" class="ml-2 mr-3 elevation-3">
            <v-icon size="22" color="white">mdi-wrench</v-icon>
          </v-avatar>
        </template>
        <v-app-bar-title class="font-weight-bold">Taller Mecánico</v-app-bar-title>
        <template #append>
          <v-chip color="white" variant="outlined" prepend-icon="mdi-store-outline" class="mr-2 d-none d-sm-flex">
            {{ session.branch.name }}
          </v-chip>
          <v-menu location="bottom end">
            <template #activator="{ props }">
              <v-btn v-bind="props" variant="text" class="text-white px-2">
                <v-avatar size="34" color="accent" class="mr-2">
                  <span class="text-subtitle-2 font-weight-bold">{{ initials }}</span>
                </v-avatar>
                <span class="d-none d-md-inline">{{ session.user.full_name }}</span>
                <v-icon icon="mdi-chevron-down" size="20" class="ml-1" />
              </v-btn>
            </template>
            <v-card min-width="260" class="mt-2">
              <v-list density="compact" nav>
                <v-list-item :prepend-icon="roleIcon" :title="session.user.full_name" :subtitle="session.user.email" />
                <v-divider class="my-1" />
                <v-list-item>
                  <v-list-item-title class="text-caption text-medium-emphasis mb-1">Rol</v-list-item-title>
                  <v-chip :color="roleColor" size="small" :prepend-icon="roleIcon" variant="tonal">{{ roleLabel }}</v-chip>
                </v-list-item>
                <v-list-item prepend-icon="mdi-store-outline" title="Sucursal" :subtitle="session.branch.name" />
                <v-divider class="my-1" />
                <v-list-item prepend-icon="mdi-logout" title="Cerrar sesión" base-color="error" @click="logout" />
              </v-list>
            </v-card>
          </v-menu>
        </template>
      </v-app-bar>

      <v-main class="bg-background">
        <v-container fluid class="pa-6" style="max-width: 1240px">
          <!-- Encabezado -->
          <div class="d-flex flex-wrap align-center mb-6 ga-3">
            <div>
              <h2 class="text-h5 font-weight-bold mb-1">Alta de clientes</h2>
              <p class="text-body-2 text-medium-emphasis mb-0">
                Normalización, control de duplicados y registro auditado por sucursal.
              </p>
            </div>
            <v-spacer />
            <v-chip :color="roleColor" variant="tonal" :prepend-icon="roleIcon" size="large">{{ roleLabel }}</v-chip>
          </div>

          <v-row>
            <!-- Formulario -->
            <v-col cols="12" lg="8">
              <v-card elevation="3">
                <v-card-item class="pb-0">
                  <template #prepend>
                    <v-avatar color="primary" variant="tonal" size="44" class="mr-4">
                      <v-icon>mdi-account-plus-outline</v-icon>
                    </v-avatar>
                  </template>
                  <v-card-title class="text-h6 font-weight-bold">Registrar nuevo cliente</v-card-title>
                  <v-card-subtitle>Los campos marcados con * son obligatorios</v-card-subtitle>
                </v-card-item>

                <v-divider class="mt-4" />

                <v-card-text class="pa-6">
                  <v-alert v-if="formError" type="error" variant="tonal" density="compact" class="mb-5" closable @click:close="formError = ''">
                    {{ formError }}
                  </v-alert>

                  <v-alert v-if="duplicate" type="warning" variant="tonal" class="mb-5" icon="mdi-account-alert">
                    <div class="font-weight-bold mb-1">Posible duplicado en {{ session.branch.name }}</div>
                    Ya existe el cliente <strong>{{ duplicate.full_name }}</strong> (ID {{ duplicate.id }}). No se creará un segundo registro.
                    <template #append>
                      <v-btn size="small" variant="text" @click="duplicate = null">Revisar</v-btn>
                    </template>
                  </v-alert>

                  <v-row dense>
                    <v-col cols="12">
                      <v-text-field
                        v-model="client.full_name"
                        label="Nombre completo *"
                        prepend-inner-icon="mdi-account-outline"
                        :error="client.full_name.length > 0 && !nameOk"
                        hint="Se normalizan espacios, mayúsculas y acentos."
                        persistent-hint
                      />
                    </v-col>
                    <v-col cols="12" md="6">
                      <v-text-field
                        v-model="client.email"
                        label="Correo"
                        type="email"
                        prepend-inner-icon="mdi-email-outline"
                        hide-details="auto"
                      />
                    </v-col>
                    <v-col cols="12" md="6">
                      <v-text-field
                        v-model="client.phone"
                        label="Teléfono"
                        prepend-inner-icon="mdi-phone-outline"
                        :error="!phoneOk"
                        hint="Entre 10 y 15 dígitos."
                        persistent-hint
                      />
                    </v-col>
                    <v-col cols="12">
                      <v-textarea
                        v-model="client.notes"
                        label="Notas de contacto"
                        prepend-inner-icon="mdi-note-text-outline"
                        rows="3"
                        maxlength="500"
                        counter
                        hide-details="auto"
                      />
                    </v-col>
                  </v-row>
                </v-card-text>

                <v-divider />

                <v-card-actions class="pa-5 flex-wrap ga-3">
                  <v-btn
                    variant="tonal"
                    color="primary"
                    prepend-icon="mdi-magnify"
                    :loading="checking"
                    :disabled="loading"
                    @click="checkDuplicate"
                  >
                    Validar duplicado
                  </v-btn>
                  <v-spacer />
                  <v-btn
                    color="accent"
                    prepend-icon="mdi-content-save-check-outline"
                    :loading="loading"
                    :disabled="checking || !!duplicate"
                    @click="saveClient"
                  >
                    Confirmar y guardar
                  </v-btn>
                </v-card-actions>
              </v-card>
            </v-col>

            <!-- Panel lateral -->
            <v-col cols="12" lg="4">
              <v-card elevation="3" class="mb-4">
                <v-card-item>
                  <template #prepend>
                    <v-avatar color="accent" variant="tonal" size="44" class="mr-4">
                      <v-icon>mdi-shield-account</v-icon>
                    </v-avatar>
                  </template>
                  <v-card-title class="text-subtitle-1 font-weight-bold">Sesión actual</v-card-title>
                </v-card-item>
                <v-divider />
                <v-list density="comfortable">
                  <v-list-item prepend-icon="mdi-account" :title="session.user.full_name" :subtitle="session.user.email" />
                  <v-list-item prepend-icon="mdi-store-outline" title="Sucursal" :subtitle="session.branch.name" />
                  <v-list-item :prepend-icon="roleIcon" title="Rol" :subtitle="roleLabel" />
                </v-list>
              </v-card>

              <v-card v-if="isStaff" elevation="3">
                <v-card-item>
                  <template #prepend>
                    <v-avatar color="info" variant="tonal" size="44" class="mr-4">
                      <v-icon>mdi-lightbulb-outline</v-icon>
                    </v-avatar>
                  </template>
                  <v-card-title class="text-subtitle-1 font-weight-bold">Cómo funciona</v-card-title>
                </v-card-item>
                <v-divider />
                <v-list density="comfortable" nav>
                  <v-list-item prepend-icon="mdi-text-box-search-outline" title="Normaliza el nombre" subtitle="Colapsa espacios y unifica mayúsculas" />
                  <v-list-item prepend-icon="mdi-content-duplicate" title="Detecta duplicados" subtitle="Solo dentro de la sucursal activa" />
                  <v-list-item prepend-icon="mdi-clipboard-check-outline" title="Audita el alta" subtitle="Cada registro queda en la bitácora" />
                </v-list>
              </v-card>

              <v-card v-else elevation="3">
                <v-card-text class="pa-6">
                  <v-alert type="info" variant="tonal" icon="mdi-lock-outline" class="mb-0">
                    Su rol no tiene permiso para dar de alta clientes.
                  </v-alert>
                </v-card-text>
              </v-card>
            </v-col>
          </v-row>
        </v-container>
      </v-main>
    </template>

    <v-snackbar v-model="snackbar" color="success" timeout="4000" location="bottom right">
      <div class="d-flex align-center">
        <v-icon class="mr-2">mdi-check-circle</v-icon>
        {{ notice }}
      </div>
      <template #actions>
        <v-btn variant="text" @click="snackbar = false">Cerrar</v-btn>
      </template>
    </v-snackbar>
  </v-app>
</template>

<style scoped>
.login-shell {
  background: linear-gradient(135deg, #12557f 0%, #0d3e5e 55%, #1a2f45 100%);
}
</style>
