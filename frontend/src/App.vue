<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useTheme } from 'vuetify'
import { api } from './api'
import { ClientRegistrationFactory } from './factories/clientFactory'
import AccountsPanel from './components/AccountsPanel.vue'
import AppSidebar from './components/AppSidebar.vue'
import ClientsPanel from './components/ClientsPanel.vue'
import PageHeader from './components/PageHeader.vue'
import StatCard from './components/StatCard.vue'
import WorkshopPanel from './components/WorkshopPanel.vue'
import VehiclesPanel from './components/VehiclesPanel.vue'

const TITULOS: Record<string, string> = {
  panel: 'Panel de clientes',
  clientes: 'Alta de cliente',
  vehiculo: 'Alta de vehículo',
  taller: 'Alta de taller',
  cuentas: 'Cuentas y roles',
}
const TITULOS_SUB: Record<string, string> = {
  panel: 'Consulte, edite y suspenda clientes de la sucursal',
  clientes: 'Registre un cliente nuevo con validación y duplicados',
  vehiculo: 'Registre vehículos y afílielos desde el panel de clientes',
  taller: 'Sucursales con RFC, domicilio y ubicación INEGI',
  cuentas: 'Roles, permisos y altas de usuarios del sistema',
}

const theme = useTheme()
// Se lee el nombre del tema, no `current.value.dark`: `current` queda sin resolver
// si el tema no existe y eso rompia el arranque de toda la aplicacion.
const TEMA_OSCURO = 'tallerDark'
const TEMA_CLARO = 'tallerLight'
const oscuro = ref(theme.global.name.value === TEMA_OSCURO)
function alternarTema() {
  oscuro.value = !oscuro.value
  theme.global.name.value = oscuro.value ? TEMA_OSCURO : TEMA_CLARO
  localStorage.setItem('taller_tema', oscuro.value ? 'oscuro' : 'claro')
}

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
const branches = ref<BranchOption[]>([])
const branchLoadError = ref('')

const session = ref<Session | null>(JSON.parse(localStorage.getItem('taller_session') || 'null'))
const login = ref({ email: '', password: '', branch_id: 1 })
const client = ref(ClientRegistrationFactory.empty())
const loginError = ref('')
const formError = ref('')
const notice = ref('')
const duplicate = ref<any>(null)
const loading = ref(false)
const snackbar = ref(false)
const tab = ref('clientes')
const drawer = ref(true)
const registerDialog = ref(false)
const recoveryDialog = ref(false)
const registerForm = ref({ full_name: '', email: '', password: '' })
const registerError = ref('')
const registerSaving = ref(false)
const registerDone = ref(false)
const recoveryForm = ref({ email: '' })
const recoveryError = ref('')
const recoverySaving = ref(false)
const recoveryDone = ref('')

const registerOk = computed(() => registerForm.value.full_name.trim().length >= 3 && /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(registerForm.value.email.trim()) && registerForm.value.password.length >= 8)

const isStaff = computed(() => ['ADMINISTRADOR', 'RECEPCIONISTA'].includes(session.value?.user.role || ''))
const isAdmin = computed(() => session.value?.user.role === 'ADMINISTRADOR')
const textOk = (value: string) => /^[A-Za-zÁÉÍÓÚÜÑáéíóúüñ' .-]{2,}$/.test(value.trim())
const nameOk = computed(() => textOk(client.value.given_names) && textOk(client.value.paternal_surname) && textOk(client.value.maternal_surname))
const phoneOk = computed(() => /^\D*(\d\D*){10,15}$/.test(client.value.primary_phone) && (!client.value.alternative_phone || /^\D*(\d\D*){10,15}$/.test(client.value.alternative_phone)))
const emailOk = computed(() => /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(client.value.primary_email) && (!client.value.alternative_email || /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(client.value.alternative_email)))
const addressOk = computed(() => ['state', 'municipality', 'city', 'neighborhood', 'street', 'exterior_number'].every((key) => client.value[key as keyof typeof client.value].trim().length > 0))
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
  return ClientRegistrationFactory.create(client.value)
}

function resetForm() {
  client.value = ClientRegistrationFactory.empty()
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
  client.value = ClientRegistrationFactory.empty()
  duplicate.value = null
  formError.value = ''
  notice.value = ''
  loginError.value = ''
  tab.value = 'clientes'
}

async function loadBranches() {
  try {
    const { data } = await api.get('/public/workshops')
    const options = data.map((w: { id: number; name: string }) => ({ title: w.name, value: w.id }))
    if (options.length) {
      branches.value = options
      if (!options.some((o: BranchOption) => o.value === login.value.branch_id)) login.value.branch_id = options[0].value
      branchLoadError.value = ''
    }
  } catch (e: any) {
    branchLoadError.value = 'No fue posible cargar la lista de talleres. Reinicie el backend.'
  }
}

onMounted(loadBranches)

function openRegister() {
  registerForm.value = { full_name: '', email: '', password: '' }
  registerError.value = ''
  registerDone.value = false
  registerDialog.value = true
}

async function submitRegister() {
  registerError.value = ''
  if (!registerOk.value) {
    registerError.value = 'Complete nombre, correo válido y una contraseña de al menos 8 caracteres.'
    return
  }
  registerSaving.value = true
  try {
    await api.post('/auth/register', {
      full_name: registerForm.value.full_name.trim(),
      email: registerForm.value.email.trim(),
      password: registerForm.value.password,
    })
    registerDone.value = true
    registerForm.value.password = ''
  } catch (e: any) {
    const detail = e.response?.data?.detail
    registerError.value = typeof detail === 'object' ? detail.message : detail?.msg || detail || 'No se pudo crear la cuenta'
  } finally {
    registerSaving.value = false
  }
}

async function submitRecovery() {
  recoveryError.value = ''
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(recoveryForm.value.email.trim())) {
    recoveryError.value = 'Indique un correo válido.'
    return
  }
  recoverySaving.value = true
  try {
    const { data } = await api.post('/auth/password-recovery', { email: recoveryForm.value.email.trim() })
    recoveryDone.value = data.message || 'Si la cuenta existe, un administrador la atenderá.'
  } catch (e: any) {
    const detail = e.response?.data?.detail
    recoveryError.value = typeof detail === 'object' ? detail.message : detail?.msg || detail || 'No se pudo registrar la solicitud'
  } finally {
    recoverySaving.value = false
  }
}

async function saveClient() {
  formError.value = ''
  notice.value = ''
  duplicate.value = null
  if (!nameOk.value || !emailOk.value || !phoneOk.value || !addressOk.value)
    return (formError.value = 'Complete y corrija los datos personales, contacto y domicilio antes de confirmar.')
  loading.value = true
  try {
    const { data: check } = await api.post('/clients/duplicate-check', payload())
    if (check.duplicate) {
      duplicate.value = check.client
      formError.value = 'Ya existe un cliente con ese nombre en la sucursal activa. No se creó ningún registro.'
      return
    }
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
          <v-col cols="12" sm="10" md="7" lg="5" xl="4">
            <v-card class="login-card" flat>
              <v-card-text class="text-center pt-10">
                <div class="brand-gradient login-mark mb-5">
                  <v-icon size="38" color="white">mdi-wrench</v-icon>
                </div>
                <h1 class="text-h5 font-weight-bold mb-1 login-title">Taller Mecánico</h1>
                <p class="text-body-2 text-medium-emphasis mb-7">Acceso seguro al módulo administrativo</p>
              </v-card-text>

              <v-divider class="mx-8" />

              <v-card-text class="pa-8 pt-6">
                <v-alert v-if="loginError" type="error" variant="tonal" density="compact" class="mb-5" closable @click:close="loginError = ''">
                  {{ loginError }}
                </v-alert>
                <v-alert v-if="branchLoadError" type="warning" variant="tonal" density="compact" class="mb-5">{{ branchLoadError }}</v-alert>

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

                <v-divider class="my-6" />

                <div class="text-center text-caption text-medium-emphasis mb-3">¿Aún no tienes cuenta?</div>
                <v-row dense>
                  <v-col cols="12" sm="6">
                    <v-btn block variant="tonal" color="accent" prepend-icon="mdi-account-plus-outline" class="text-none" @click="openRegister">
                      Crear cuenta
                    </v-btn>
                  </v-col>
                  <v-col cols="12" sm="6">
                    <v-btn block variant="outlined" color="primary" prepend-icon="mdi-key-chain" class="text-none" @click="recoveryDialog = true; recoveryError = ''; recoveryDone = ''; recoveryForm = { email: '' }">
                      Recuperar contraseña
                    </v-btn>
                  </v-col>
                </v-row>
              </v-card-text>

            </v-card>
          </v-col>
        </v-row>
      </v-container>
    </v-main>

    <!-- ================= APLICACIÓN ================= -->
    <template v-else>

<AppSidebar v-model:open="drawer" :active="tab" :is-staff="isStaff" :branch="session.branch.name" @go="tab = $event" />

      <v-app-bar class="app-bar" height="68" flat>
        <v-app-bar-nav-icon />
        <v-app-bar-title class="app-bar-title">
          <div class="bar-title">{{ TITULOS[tab] || 'Alta de cliente' }}</div>
          <div class="bar-sub d-none d-sm-block">{{ TITULOS_SUB[tab] || '' }}</div>
        </v-app-bar-title>
        <template #append>
          <v-btn
            icon
            variant="text"
            class="mr-1"
            :title="oscuro ? 'Cambiar a tema claro' : 'Cambiar a tema oscuro'"
            @click="alternarTema"
          >
            <v-icon>{{ oscuro ? 'mdi-weather-sunny' : 'mdi-weather-night' }}</v-icon>
          </v-btn>
          <v-chip class="mr-3 d-none d-md-flex" variant="tonal" color="primary" prepend-icon="mdi-store-outline" size="small">
            {{ session.branch.name }}
          </v-chip>
          <v-menu location="bottom end">
            <template #activator="{ props }">
              <v-btn v-bind="props" variant="text" class="user-btn px-1">
                <v-avatar size="36" color="primary" class="user-avatar">
                  <span class="text-subtitle-2 font-weight-bold">{{ initials }}</span>
                </v-avatar>
                <div class="d-none d-md-block text-left ml-2">
                  <div class="user-name">{{ session.user.full_name }}</div>
                  <div class="user-role">{{ roleLabel }}</div>
                </div>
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
        <v-container fluid class="pa-8" style="max-width: 1400px">
<!-- ============ PANEL DE CUENTAS Y ROLES ============ -->
          <AccountsPanel v-if="tab === 'cuentas'" />

          <!-- ============ PANEL DE CLIENTES ============ -->
          <ClientsPanel v-else-if="tab === 'panel'" />

          <!-- ============ ALTA DE VEHICULO ============ -->
          <VehiclesPanel v-else-if="tab === 'vehiculo'" />

          <!-- ============ ALTA DE TALLER ============ -->
          <WorkshopPanel v-else-if="tab === 'taller'" />

          <template v-else>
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
            <v-col cols="12">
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
                    <v-col cols="12" md="4">
                      <v-text-field
                        v-model="client.given_names"
                        label="Nombre(s) *"
                        prepend-inner-icon="mdi-account-outline"
                        hide-details="auto"
                      />
                    </v-col>
                    <v-col cols="12" md="4">
                      <v-text-field
                        v-model="client.paternal_surname"
                        label="Apellido paterno *"
                        prepend-inner-icon="mdi-account-outline"
                        hide-details="auto"
                      />
                    </v-col>
                    <v-col cols="12" md="4">
                      <v-text-field
                        v-model="client.maternal_surname"
                        label="Apellido materno *"
                        prepend-inner-icon="mdi-account-outline"
                        hide-details="auto"
                      />
                    </v-col>
                    <v-col cols="12"><div class="text-subtitle-2 font-weight-bold mt-2">Contacto</div></v-col>
                    <v-col cols="12" md="6">
                      <v-text-field v-model="client.primary_email" label="Correo principal *" type="email" prepend-inner-icon="mdi-email-outline" :error="!!client.primary_email && !emailOk" hide-details="auto" />
                    </v-col>
                    <v-col cols="12" md="6">
                      <v-text-field v-model="client.alternative_email" label="Correo alternativo" type="email" prepend-inner-icon="mdi-email-plus-outline" :error="!!client.alternative_email && !emailOk" hide-details="auto" />
                    </v-col>
                    <v-col cols="12" md="6">
                      <v-text-field v-model="client.primary_phone" label="Teléfono personal *" prepend-inner-icon="mdi-phone-outline" :error="!!client.primary_phone && !phoneOk" hint="Entre 10 y 15 dígitos." persistent-hint />
                    </v-col>
                    <v-col cols="12" md="6">
                      <v-text-field v-model="client.alternative_phone" label="Teléfono alternativo" prepend-inner-icon="mdi-phone-plus-outline" :error="!!client.alternative_phone && !phoneOk" hide-details="auto" />
                    </v-col>
                    <v-col cols="12"><div class="text-subtitle-2 font-weight-bold mt-3">Domicilio</div></v-col>
                    <v-col cols="12" md="4"><v-text-field v-model="client.state" label="Estado *" prepend-inner-icon="mdi-map-marker-outline" hide-details="auto" /></v-col>
                    <v-col cols="12" md="4"><v-text-field v-model="client.municipality" label="Municipio *" hide-details="auto" /></v-col>
                    <v-col cols="12" md="4"><v-text-field v-model="client.city" label="Ciudad *" hide-details="auto" /></v-col>
                    <v-col cols="12" md="4"><v-text-field v-model="client.neighborhood" label="Colonia *" hide-details="auto" /></v-col>
                    <v-col cols="12" md="5"><v-text-field v-model="client.street" label="Calle *" hide-details="auto" /></v-col>
                    <v-col cols="12" md="3"><v-text-field v-model="client.exterior_number" label="Número exterior *" hide-details="auto" /></v-col>
                    <v-col cols="12">
                      <div class="text-caption text-medium-emphasis">Los datos se normalizan y validan antes de enviarse. La revisión de duplicados considera nombre, correo y teléfono principal.</div>
                    </v-col>
                  </v-row>
                </v-card-text>

                <v-divider />

                <v-card-actions class="pa-5 flex-wrap ga-3">
                  <v-spacer />
                  <v-btn
                    color="accent"
                    prepend-icon="mdi-content-save-check-outline"
                    :loading="loading"
                    :disabled="loading"
                    @click="saveClient"
                  >
                    Confirmar y guardar
                  </v-btn>
                </v-card-actions>
              </v-card>
            </v-col>

          </v-row>
          </template>
        </v-container>
      </v-main>
    </template>

    <!-- ============ CREAR CUENTA ============ -->
    <v-dialog v-model="registerDialog" max-width="520">
      <v-card>
        <v-card-title class="text-h6 font-weight-bold">Crear cuenta de cliente</v-card-title>
        <v-card-subtitle>El registro es público y la cuenta se crea con rol Cliente.</v-card-subtitle>
        <v-card-text class="pt-4">
          <template v-if="!registerDone">
            <v-alert v-if="registerError" type="error" variant="tonal" density="compact" class="mb-4" closable @click:close="registerError = ''">{{ registerError }}</v-alert>
            <v-text-field
              v-model="registerForm.full_name"
              label="Nombre completo"
              prepend-inner-icon="mdi-account-outline"
              hide-details="auto"
              class="mb-3"
            />
            <v-text-field
              v-model="registerForm.email"
              label="Correo electrónico"
              type="email"
              prepend-inner-icon="mdi-email-outline"
              hide-details="auto"
              class="mb-3"
            />
            <v-text-field
              v-model="registerForm.password"
              label="Contraseña"
              type="password"
              prepend-inner-icon="mdi-lock-outline"
              :error="!!registerForm.password && registerForm.password.length < 8"
              hint="Mínimo 8 caracteres."
              persistent-hint
              @keyup.enter="submitRegister"
            />
          </template>
          <v-alert v-else type="success" variant="tonal" icon="mdi-check-circle">
            <div class="font-weight-bold mb-1">Cuenta creada correctamente</div>
            Ya puede iniciar sesión con su correo y contraseña. Su rol es <strong>Cliente</strong>.
          </v-alert>
        </v-card-text>
        <v-card-actions class="pa-4 pt-0">
          <v-spacer />
          <v-btn variant="text" @click="registerDialog = false">Cerrar</v-btn>
          <v-btn v-if="!registerDone" color="accent" prepend-icon="mdi-account-plus" :loading="registerSaving" :disabled="!registerOk" @click="submitRegister">
            Crear cuenta
          </v-btn>
          <v-btn v-else color="primary" @click="registerDialog = false">Ir al inicio de sesión</v-btn>
        </v-card-actions>
      </v-card>
    </v-dialog>

    <!-- ============ RECUPERAR CONTRASENA ============ -->
    <v-dialog v-model="recoveryDialog" max-width="520">
      <v-card>
        <v-card-title class="text-h6 font-weight-bold">Recuperar contraseña</v-card-title>
        <v-card-subtitle>Un administrador le entregará una contraseña temporal.</v-card-subtitle>
        <v-card-text class="pt-4">
          <template v-if="!recoveryDone">
            <v-alert type="info" variant="tonal" density="compact" class="mb-4" icon="mdi-information-outline">
              Registre su solicitud y acuda a administración. Por seguridad no podemos restablecerla sin verificar su identidad.
            </v-alert>
            <v-alert v-if="recoveryError" type="error" variant="tonal" density="compact" class="mb-4" closable @click:close="recoveryError = ''">{{ recoveryError }}</v-alert>
            <v-text-field
              v-model="recoveryForm.email"
              label="Correo electrónico"
              type="email"
              prepend-inner-icon="mdi-email-outline"
              @keyup.enter="submitRecovery"
            />
          </template>
          <v-alert v-else type="success" variant="tonal" icon="mdi-check-circle">
            <div class="font-weight-bold mb-1">Solicitud registrada</div>
            {{ recoveryDone }}
          </v-alert>
        </v-card-text>
        <v-card-actions class="pa-4 pt-0">
          <v-spacer />
          <v-btn variant="text" @click="recoveryDialog = false">Cerrar</v-btn>
          <v-btn v-if="!recoveryDone" color="primary" prepend-icon="mdi-key-chain" :loading="recoverySaving" @click="submitRecovery">
            Solicitar recuperación
          </v-btn>
        </v-card-actions>
      </v-card>
    </v-dialog>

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

<style>
:root {
  color-scheme: light;
}
.v-application--is-ltr {
  letter-spacing: -0.011em;
}
.app-drawer {
  border-right: none !important;
}
.app-bar {
  background: rgb(var(--v-theme-surface)) !important;
  border-bottom: 1px solid rgba(var(--v-border-color), var(--v-border-opacity));
}
.bar-title {
  font-weight: 700;
  font-size: 1.05rem;
  line-height: 1.25;
}
.bar-sub {
  font-size: 0.74rem;
  opacity: 0.66;
  font-weight: 400;
}
.user-btn {
  text-transform: none;
  letter-spacing: normal;
}
.user-avatar {
  box-shadow: 0 0 0 2px rgb(var(--v-theme-surface));
}
.user-name {
  font-size: 0.83rem;
  font-weight: 600;
  line-height: 1.2;
}
.user-role {
  font-size: 0.7rem;
  opacity: 0.62;
  line-height: 1.2;
}
.panel-card {
  background: rgb(var(--v-theme-surface)) !important;
  border: 1px solid rgba(var(--v-border-color), var(--v-border-opacity));
  border-radius: 16px !important;
}
.section-card {
  background: rgb(var(--v-theme-surface-container-low)) !important;
  border: 1px solid rgba(var(--v-border-color), var(--v-border-opacity));
  border-radius: 16px !important;
}
.v-table > .v-table__wrapper > table > thead > tr > th {
  background: rgb(var(--v-theme-surface-container-high)) !important;
  font-size: 0.7rem !important;
  letter-spacing: 0.06em;
  text-transform: uppercase;
  font-weight: 700 !important;
  color: rgba(var(--v-theme-on-surface-variant), 1) !important;
  white-space: nowrap;
}
.v-table > .v-table__wrapper > table > tbody > tr {
  transition: background-color 0.15s ease;
}
.v-table > .v-table__wrapper > table > tbody > tr:hover {
  background: rgba(var(--v-theme-primary), 0.045) !important;
}
.login-shell {
  background: radial-gradient(1200px 600px at 15% 10%, #1c6b9c 0%, transparent 55%),
    radial-gradient(900px 500px at 90% 85%, #b45309 0%, transparent 50%),
    linear-gradient(140deg, #0d3e5e 0%, #0a2c42 100%);
}
.brand-gradient {
  background: linear-gradient(135deg, #d96a0b 0%, #b45309 100%);
}
.login-card {
  background: rgb(var(--v-theme-surface)) !important;
  border: 1px solid rgba(var(--v-border-color), var(--v-border-opacity));
  border-radius: 20px !important;
  box-shadow: 0 24px 60px rgba(8, 20, 32, 0.28) !important;
}
.login-mark {
  width: 72px;
  height: 72px;
  border-radius: 20px;
  display: grid;
  place-items: center;
  margin-inline: auto;
  box-shadow: 0 10px 24px rgba(217, 106, 11, 0.4);
}
.login-title {
  letter-spacing: -0.02em;
}
</style>
