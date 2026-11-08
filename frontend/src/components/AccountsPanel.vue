<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { api } from '../api'
import PageHeader from './PageHeader.vue'

type Role = {
  name: string
  description: string | null
  status: string
  active: boolean
  deleted: boolean
  created_at: string
  updated_at: string
  users_count: number
}
type UserRow = { id: number; full_name: string; email: string; active?: number }
type UserAccount = { id: number; full_name: string; email: string; role: string; active: number; branch_ids?: number[]; branches?: Array<{ id: number; name: string }> }
type PasswordRequest = { id: number; email: string; requested_at: string; status: string; full_name: string | null }

const roles = ref<Role[]>([])
const requests = ref<PasswordRequest[]>([])
const selected = ref<string>('')
const assigned = ref<UserRow[]>([])
const available = ref<UserRow[]>([])
const search = ref('')
const statusFilter = ref('TODOS')
const viewMode = ref<'roles' | 'usuarios'>('roles')
const userSearch = ref('')

const roleDialog = ref(false)
const roleForm = ref({ name: '', description: '' })
const roleError = ref('')
const roleSaving = ref(false)
const roleNameOk = computed(() => /^[A-Za-z][A-Za-z0-9_]{2,39}$/.test(roleForm.value.name.trim()))

const busy = ref('')
const error = ref('')
const notice = ref('')
const snackbar = ref(false)
const editingRole = computed(() => roles.value.find((r) => r.name === editForm.value.current) || null)
const role = computed(() => editingRole.value)
const delivery = ref<{ email: string; full_name: string; temporary_password: string; expires_at: string } | null>(null)
const users = ref<UserAccount[]>([])
const branches = ref<{ title: string; value: number }[]>([])
const userForm = ref({ full_name: '', email: '', password: '', role: '', branch_ids: [] as number[] })
const userError = ref('')
const userSaving = ref(false)
const pwForm = ref({ email: '', password: '' })
const pwError = ref('')
const pwSaving = ref(false)
const userOk = computed(() => userForm.value.full_name.trim().length >= 3 && /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(userForm.value.email.trim()) && userForm.value.password.length >= 8 && !!userForm.value.role && userForm.value.branch_ids.length > 0)
const actionTab = ref('alta')

const editUserDialog = ref(false)
const editUserError = ref('')
const editUserSaving = ref(false)
const editUserForm = ref({ id: 0, full_name: '', email: '', role: '', branch_ids: [] as number[] })
const editUserOk = computed(() => editUserForm.value.full_name.trim().length >= 3 && /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(editUserForm.value.email.trim()) && !!editUserForm.value.role && editUserForm.value.branch_ids.length > 0)
const userStatusDialog = ref(false)
const userStatusTarget = ref<UserAccount | null>(null)
const userStatusNext = ref<'ACTIVO' | 'SUSPENDIDO'>('SUSPENDIDO')
const userStatusBusy = ref(false)

const filtered = computed(() =>
  roles.value.filter((role) => {
    const term = search.value.trim().toLowerCase()
    const matchesText = !term || role.name.toLowerCase().includes(term) || (role.description || '').toLowerCase().includes(term)
    const matchesStatus =
      statusFilter.value === 'TODOS' ||
      (statusFilter.value === 'ACTIVOS' && role.active) ||
      (statusFilter.value === 'SUSPENDIDOS' && !role.active) ||
      (statusFilter.value === 'ELIMINADOS' && role.deleted)
    return matchesText && matchesStatus
  }),
)
const filteredUsers = computed(() => {
  const term = userSearch.value.trim().toLowerCase()
  return users.value.filter((u) => {
    const matchesText = !term || u.full_name.toLowerCase().includes(term) || u.email.toLowerCase().includes(term) || (u.role || '').toLowerCase().includes(term)
    const matchesStatus = statusFilter.value === 'TODOS' || (statusFilter.value === 'ACTIVOS' && u.active === 1) || (statusFilter.value === 'SUSPENDIDOS' && u.active !== 1)
    return matchesText && matchesStatus
  })
})
const activeCount = computed(() => roles.value.filter((r) => r.active).length)
const suspendedCount = computed(() => roles.value.filter((r) => !r.active && !r.deleted).length)
const linkedUsers = computed(() => roles.value.reduce((total, r) => total + r.users_count, 0))
const pendingRequests = computed(() => requests.value.filter((r) => r.status === 'PENDIENTE'))

const PROTECTED = ['ADMINISTRADOR', 'CLIENTE']

function formatDate(value: string | null) {
  if (!value) return '—'
  return new Date(value).toLocaleDateString('es-MX', { day: '2-digit', month: 'short', year: 'numeric' })
}

async function load() {
  error.value = ''
  try {
    const [{ data: catalog }, { data: reqs }, { data: branchList }, { data: userList }] = await Promise.all([
      api.get('/roles/catalogo'),
      api.get('/password-requests'),
      api.get('/workshops'),
      api.get('/users'),
    ])
    roles.value = catalog
    requests.value = reqs
    branches.value = (branchList || [])
      .filter((b: any) => b.active === undefined || b.active === 1 || b.active === true)
      .map((b: any) => ({
        title: b.title ?? b.name ?? `Sucursal ${b.value ?? b.id}`,
        value: b.value ?? b.id,
        id: b.id ?? b.value,
        name: b.name ?? b.title,
      }))
    users.value = userList
    if (!userForm.value.role) userForm.value.role = roles.value.find((r) => r.active)?.name || ''
    if (!roles.value.some((r) => r.name === selected.value)) selected.value = roles.value.find((r) => r.active)?.name || roles.value[0]?.name || ''
    await loadRoleUsers()
  } catch (e: any) {
    error.value = e.response?.data?.detail?.message || e.response?.data?.detail || 'No se pudo cargar el panel de cuentas'
  }
}

async function createUser() {
  userError.value = ''
  if (!userOk.value) {
    userError.value = 'Complete nombre, correo válido, rol, al menos una sucursal y una contraseña de 8 caracteres.'
    return
  }
  userSaving.value = true
  try {
    await api.post('/users', {
      full_name: userForm.value.full_name.trim(),
      email: userForm.value.email.trim(),
      password: userForm.value.password,
      role: userForm.value.role,
      branch_ids: userForm.value.branch_ids,
    })
    notice.value = `Usuario ${userForm.value.full_name.trim()} creado.`
    snackbar.value = true
    userForm.value = { full_name: '', email: '', password: '', role: userForm.value.role, branch_ids: [] }
    await load()
  } catch (e: any) {
    const detail = e.response?.data?.detail
    userError.value = typeof detail === 'object' ? detail.message : detail?.msg || detail || 'No se pudo crear el usuario'
  } finally {
    userSaving.value = false
  }
}

async function resetPassword() {
  pwError.value = ''
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(pwForm.value.email.trim()) || pwForm.value.password.length < 8) {
    pwError.value = 'Indique un correo válido y una contraseña de al menos 8 caracteres.'
    return
  }
  pwSaving.value = true
  try {
    const { data } = await api.put('/users/password', { email: pwForm.value.email.trim(), password: pwForm.value.password })
    notice.value = data.message
    snackbar.value = true
    pwForm.value = { email: '', password: '' }
  } catch (e: any) {
    const detail = e.response?.data?.detail
    pwError.value = typeof detail === 'object' ? detail.message : detail?.msg || detail || 'No se pudo restablecer la contraseña'
  } finally {
    pwSaving.value = false
  }
}

async function loadRoleUsers() {
  if (!selected.value) {
    assigned.value = []
    available.value = []
    return
  }
  try {
    const { data } = await api.get(`/roles/${selected.value}/usuarios`)
    assigned.value = data.assigned
    available.value = data.available
  } catch {
    assigned.value = []
    available.value = []
  }
}

function openCreateRole() {
  roleForm.value = { name: '', description: '' }
  roleError.value = ''
  roleDialog.value = true
}

async function createRole() {
  roleError.value = ''
  const name = roleForm.value.name.trim()
  if (!roleNameOk.value) {
    roleError.value = 'El rol debe iniciar con letra y sólo admite letras, números y guiones bajos.'
    return
  }
  roleSaving.value = true
  try {
    await api.post('/roles', { name, description: roleForm.value.description.trim() || null })
    roleDialog.value = false
    notice.value = `Rol ${name.toUpperCase()} creado.`
    snackbar.value = true
    selected.value = name.toUpperCase()
    await load()
  } catch (e: any) {
    const detail = e.response?.data?.detail
    roleError.value = typeof detail === 'object' ? detail.message : detail?.msg || detail || 'No se pudo crear el rol'
  } finally {
    roleSaving.value = false
  }
}

const editDialog = ref(false)
const editForm = ref({ current: '', name: '', description: '' })
const editError = ref('')
const editSaving = ref(false)
const editNameOk = computed(() => /^[A-Za-z][A-Za-z0-9_]{2,39}$/.test(editForm.value.name.trim()))

function openEditRole(role: Role) {
  editForm.value = { current: role.name, name: role.name, description: role.description || '' }
  editError.value = ''
  editDialog.value = true
}

async function saveRole() {
  editError.value = ''
  const name = editForm.value.name.trim()
  if (!editNameOk.value) {
    editError.value = 'El rol debe iniciar con letra y sólo admite letras, números y guiones bajos.'
    return
  }
  editSaving.value = true
  try {
    const { data } = await api.put(`/roles/${editForm.value.current}`, { name, description: editForm.value.description.trim() || null })
    if (selected.value === editForm.value.current) selected.value = data.name
    editDialog.value = false
    notice.value = `Rol ${data.name} actualizado.`
    snackbar.value = true
    await load()
  } catch (e: any) {
    const detail = e.response?.data?.detail
    editError.value = typeof detail === 'object' ? detail.message : detail?.msg || detail || 'No se pudo actualizar el rol'
  } finally {
    editSaving.value = false
  }
}

async function setStatus(role: Role, status: 'ACTIVO' | 'SUSPENDIDO') {
  error.value = ''
  busy.value = role.name
  try {
    await api.put('/roles/estado', { name: role.name, status })
    notice.value = `Rol ${role.name} ${status === 'ACTIVO' ? 'reactivado' : 'suspendido'}.`
    snackbar.value = true
    await load()
  } catch (e: any) {
    const detail = e.response?.data?.detail
    error.value = typeof detail === 'object' ? detail.message : detail || 'No se pudo cambiar el estado'
  } finally {
    busy.value = ''
  }
}


async function deliver(item: PasswordRequest) {
  error.value = ''
  busy.value = `req-${item.id}`
  try {
    const { data } = await api.post(`/password-requests/${item.id}/entregar`)
    delivery.value = data
    await load()
  } catch (e: any) {
    error.value = e.response?.data?.detail?.message || e.response?.data?.detail || 'No se pudo entregar la contraseña'
  } finally {
    busy.value = ''
  }
}

function branchNames(u: UserAccount) {
  if (u.branches && u.branches.length) {
    return u.branches.map((b: any) => b.name ?? b.title ?? `#${b.id ?? b.value ?? '?'}`).join(', ')
  }
  const ids = u.branch_ids || []
  if (!ids.length) return '—'
  return ids.map((id) => {
    const b: any = branches.value.find((x: any) => (x.value ?? x.id) === id)
    return b ? (b.title ?? b.name ?? `#${id}`) : `#${id}`
  }).join(', ')
}

function openEditUser(u: UserAccount) {
  editUserError.value = ''
  editUserForm.value = {
    id: u.id,
    full_name: u.full_name,
    email: u.email,
    role: u.role,
    branch_ids: [...(u.branch_ids || (u.branches || []).map((b) => b.id) || [])],
  }
  editUserDialog.value = true
}

async function saveUser() {
  editUserError.value = ''
  if (!editUserOk.value) {
    editUserError.value = 'Complete nombre, correo válido, rol y al menos una sucursal.'
    return
  }
  editUserSaving.value = true
  try {
    await api.put(`/users/${editUserForm.value.id}`, {
      full_name: editUserForm.value.full_name.trim(),
      email: editUserForm.value.email.trim(),
      role: editUserForm.value.role,
      branch_ids: editUserForm.value.branch_ids,
    })
    notice.value = `Usuario ${editUserForm.value.full_name.trim()} actualizado.`
    snackbar.value = true
    editUserDialog.value = false
    await load()
  } catch (e: any) {
    const detail = e.response?.data?.detail
    editUserError.value = typeof detail === 'object' ? (detail.message || JSON.stringify(detail)) : detail?.msg || detail || 'No se pudo actualizar el usuario'
  } finally {
    editUserSaving.value = false
  }
}

function openUserStatusDialog(u: UserAccount) {
  userStatusTarget.value = u
  userStatusNext.value = u.active === 1 ? 'SUSPENDIDO' : 'ACTIVO'
  userStatusDialog.value = true
}

async function confirmUserStatus() {
  if (!userStatusTarget.value) return
  userStatusBusy.value = true
  error.value = ''
  try {
    await api.put(`/users/${userStatusTarget.value.id}/estado`, { status: userStatusNext.value })
    notice.value = `Usuario ${userStatusTarget.value.full_name} ${userStatusNext.value === 'ACTIVO' ? 'activado' : 'suspendido'} correctamente.`
    snackbar.value = true
    userStatusDialog.value = false
    userStatusTarget.value = null
    await load()
  } catch (e: any) {
    const detail = e.response?.data?.detail
    error.value = typeof detail === 'object' ? (detail.message || JSON.stringify(detail)) : detail?.msg || detail || 'No se pudo cambiar el estado del usuario'
  } finally {
    userStatusBusy.value = false
  }
}

onMounted(load)
defineExpose({ reload: load, openCreateRole })
</script>

<template>
  <div>
    <div class="d-flex flex-wrap align-center mb-1">
      <div>
        <div class="text-overline text-primary font-weight-bold">Configuración de acceso</div>
        <h2 class="text-h4 font-weight-bold">{{ viewMode === 'roles' ? 'Administración de roles' : 'Administración de usuarios' }}</h2>
        <p class="text-body-2 text-medium-emphasis mb-0">
          {{ viewMode === 'roles' ? 'Mantén el catálogo de roles y sus asignaciones desde una sola operación.' : 'Administra los usuarios registrados, su rol y su estado.' }}
        </p>
      </div>
      <v-spacer />
      <v-btn variant="tonal" color="primary" prepend-icon="mdi-swap-horizontal" size="large" class="text-none mr-2" @click="viewMode = viewMode === 'roles' ? 'usuarios' : 'roles'">
        {{ viewMode === 'roles' ? 'Ver usuarios' : 'Ver roles' }}
      </v-btn>
      <v-btn v-if="viewMode === 'roles'" color="accent" prepend-icon="mdi-plus" size="large" class="text-none" @click="openCreateRole">
        Crear rol
      </v-btn>
    </div>

    <v-alert v-if="error" type="error" variant="tonal" closable class="mt-4" @click:close="error = ''">{{ error }}</v-alert>

    <v-row v-if="viewMode === 'roles'" class="mt-2">
      <v-col cols="12" sm="4">
        <v-card class="panel-card pa-4 d-flex align-center ga-4" flat>
          <v-avatar color="primary" variant="tonal" size="44"><v-icon>mdi-shield-account</v-icon></v-avatar>
          <div><div class="text-h5 font-weight-bold">{{ roles.length }}</div><div class="text-caption text-medium-emphasis">Roles registrados</div></div>
        </v-card>
      </v-col>
      <v-col cols="12" sm="4">
        <v-card class="panel-card pa-4 d-flex align-center ga-4" flat>
          <v-avatar color="success" variant="tonal" size="44"><v-icon>mdi-check-circle</v-icon></v-avatar>
          <div><div class="text-h5 font-weight-bold">{{ activeCount }}</div><div class="text-caption text-medium-emphasis">Roles activos</div></div>
        </v-card>
      </v-col>
      <v-col cols="12" sm="4">
        <v-card class="panel-card pa-4 d-flex align-center ga-4" flat>
          <v-avatar color="warning" variant="tonal" size="44"><v-icon>mdi-account-group</v-icon></v-avatar>
          <div><div class="text-h5 font-weight-bold">{{ linkedUsers }}</div><div class="text-caption text-medium-emphasis">Usuarios asociados</div></div>
        </v-card>
      </v-col>
    </v-row>

    <v-row v-if="viewMode === 'usuarios'" class="mt-2">
      <v-col cols="12" sm="4">
        <v-card class="panel-card pa-4 d-flex align-center ga-4" flat>
          <v-avatar color="primary" variant="tonal" size="44"><v-icon>mdi-account-multiple</v-icon></v-avatar>
          <div><div class="text-h5 font-weight-bold">{{ users.length }}</div><div class="text-caption text-medium-emphasis">Usuarios registrados</div></div>
        </v-card>
      </v-col>
      <v-col cols="12" sm="4">
        <v-card class="panel-card pa-4 d-flex align-center ga-4" flat>
          <v-avatar color="success" variant="tonal" size="44"><v-icon>mdi-check-circle</v-icon></v-avatar>
          <div><div class="text-h5 font-weight-bold">{{ users.filter((u)=>u.active===1).length }}</div><div class="text-caption text-medium-emphasis">Usuarios activos</div></div>
        </v-card>
      </v-col>
      <v-col cols="12" sm="4">
        <v-card class="panel-card pa-4 d-flex align-center ga-4" flat>
          <v-avatar color="warning" variant="tonal" size="44"><v-icon>mdi-pause-circle</v-icon></v-avatar>
          <div><div class="text-h5 font-weight-bold">{{ users.filter((u)=>u.active!==1).length }}</div><div class="text-caption text-medium-emphasis">Usuarios suspendidos</div></div>
        </v-card>
      </v-col>
    </v-row>

    <v-row class="mt-2">
      <v-col cols="12" :lg="viewMode === 'roles' ? 8 : 12">
        <v-card v-if="viewMode === 'roles'" class="panel-card" flat>
          <v-card-item>
            <v-card-title class="text-subtitle-1 font-weight-bold">Catálogo de roles</v-card-title>
            <v-card-subtitle>Selecciona un rol para administrar sus asignaciones.</v-card-subtitle>
            <template #append>
              <v-text-field v-model="search" density="compact" variant="solo" flat hide-details prepend-inner-icon="mdi-magnify" placeholder="Buscar rol" style="max-width: 220px" />
              <v-select v-model="statusFilter" density="compact" variant="outlined" hide-details :items="['TODOS','ACTIVOS','SUSPENDIDOS','ELIMINADOS']" style="max-width: 160px" class="ml-2" />
            </template>
          </v-card-item>
          <v-divider />
          <v-table density="comfortable" hover>
            <thead>
              <tr>
                <th>Rol</th><th>Usuarios</th><th>Estado</th><th>Actualización</th><th class="text-right">Acciones</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="role in filtered" :key="role.name" :class="{ 'bg-primary-lighten-5': role.name === selected }">
                <td>
                  <div class="font-weight-medium">{{ role.name }}</div>
                  <div class="text-caption text-medium-emphasis">{{ role.description || 'Sin descripción' }}</div>
                </td>
                <td>{{ role.users_count }}</td>
                <td>
                  <v-chip size="small" variant="tonal" :color="role.deleted ? 'secondary' : role.active ? 'success' : 'warning'" :prepend-icon="role.deleted ? 'mdi-delete-outline' : role.active ? 'mdi-check-circle' : 'mdi-pause-circle'">
                    {{ role.deleted ? 'Eliminado' : role.status }}
                  </v-chip>
                </td>
                <td class="text-caption">{{ formatDate(role.updated_at) }}</td>
                <td class="text-right">
                  <div class="d-flex justify-end ga-1">
                    <v-tooltip text="Administrar usuarios">
                      <template #activator="{ props }">
                        <v-btn v-bind="props" size="small" variant="text" color="primary" icon="mdi-account-group-outline" @click="selected = role.name; loadRoleUsers()" />
                      </template>
                    </v-tooltip>
                    <v-tooltip v-if="!role.deleted" text="Editar nombre y descripción">
                      <template #activator="{ props }">
                        <v-btn v-bind="props" size="small" variant="text" color="info" icon="mdi-pencil-outline" :loading="busy === role.name" @click="openEditRole(role)" />
                      </template>
                    </v-tooltip>
                    <v-tooltip v-if="!role.deleted" :text="role.active ? 'Suspender' : 'Reactivar'">
                      <template #activator="{ props }">
                        <v-btn v-bind="props" size="small" variant="text" :color="role.active ? 'warning' : 'success'" :icon="role.active ? 'mdi-pause-circle-outline' : 'mdi-play-circle-outline'" :loading="busy === role.name" :disabled="PROTECTED.includes(role.name) && role.active" @click="setStatus(role, role.active ? 'SUSPENDIDO' : 'ACTIVO')" />
                      </template>
                    </v-tooltip>
                  </div>
                </td>
              </tr>
              <tr v-if="!filtered.length">
                <td colspan="5" class="text-center text-medium-emphasis py-6">No hay roles que coincidan con el filtro.</td>
              </tr>
            </tbody>
          </v-table>
        </v-card>

        <v-card v-if="viewMode === 'usuarios'" class="panel-card" flat>
          <v-card-item>
            <v-card-title class="text-subtitle-1 font-weight-bold">Catálogo de usuarios</v-card-title>
            <v-card-subtitle>Lista de usuarios registrados. Puede editar datos o suspender/activar cuentas (como en roles).</v-card-subtitle>
            <template #append>
              <v-text-field v-model="userSearch" density="compact" variant="solo" flat hide-details prepend-inner-icon="mdi-magnify" placeholder="Buscar usuario" style="max-width: 220px" />
              <v-select v-model="statusFilter" density="compact" variant="outlined" hide-details :items="['TODOS','ACTIVOS','SUSPENDIDOS']" style="max-width: 160px" class="ml-2" />
            </template>
          </v-card-item>
          <v-divider />
          <v-table density="comfortable" hover>
            <thead>
              <tr>
                <th>Usuario</th><th>Correo</th><th>Rol</th><th>Sucursales</th><th>Estado</th><th class="text-right">Acciones</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="u in filteredUsers" :key="u.id" :class="{ 'bg-surface-variant': u.active !== 1 }">
                <td><div class="font-weight-medium">{{ u.full_name }}</div></td>
                <td>{{ u.email }}</td>
                <td><v-chip size="small" variant="tonal" color="primary">{{ u.role }}</v-chip></td>
                <td><span class="text-caption">{{ branchNames(u) }}</span></td>
                <td>
                  <v-chip size="small" variant="tonal" :color="u.active === 1 ? 'success' : 'warning'" :prepend-icon="u.active === 1 ? 'mdi-check-circle' : 'mdi-pause-circle'">
                    {{ u.active === 1 ? 'ACTIVO' : 'SUSPENDIDO' }}
                  </v-chip>
                </td>
                <td class="text-right">
                  <div class="d-flex justify-end ga-1">
                    <v-tooltip text="Editar usuario">
                      <template #activator="{ props }">
                        <v-btn v-bind="props" size="small" variant="text" color="info" icon="mdi-pencil-outline" @click="openEditUser(u)" />
                      </template>
                    </v-tooltip>
                    <v-tooltip :text="u.active === 1 ? 'Suspender usuario' : 'Activar usuario'">
                      <template #activator="{ props }">
                        <v-btn v-bind="props" size="small" variant="text" :color="u.active === 1 ? 'warning' : 'success'" :icon="u.active === 1 ? 'mdi-pause-circle-outline' : 'mdi-play-circle-outline'" @click="openUserStatusDialog(u)" />
                      </template>
                    </v-tooltip>
                  </div>
                </td>
              </tr>
              <tr v-if="!filteredUsers.length">
                <td colspan="6" class="text-center text-medium-emphasis py-6">No hay usuarios que coincidan con el filtro.</td>
              </tr>
            </tbody>
          </v-table>
        </v-card>

        <v-card v-if="pendingRequests.length" elevation="2" class="mt-4">
          <v-card-item>
            <v-card-title class="text-subtitle-1 font-weight-bold">
              <v-icon color="warning" class="mr-2">mdi-key-chain</v-icon>Solicitudes de recuperación
            </v-card-title>
            <v-card-subtitle>Genere la contraseña temporal y entréguela en persona al usuario.</v-card-subtitle>
          </v-card-item>
          <v-divider />
          <v-list density="comfortable">
            <v-list-item v-for="item in pendingRequests" :key="item.id" :title="item.full_name || item.email" :subtitle="item.email">
              <template #append>
                <v-btn size="small" color="warning" variant="tonal" prepend-icon="mdi-key" :loading="busy === `req-${item.id}`" @click="deliver(item)">Generar temporal</v-btn>
              </template>
            </v-list-item>
          </v-list>
        </v-card>
      </v-col>

      <v-col v-if="viewMode === 'roles'" cols="12" lg="4">
        <v-card class="panel-card" flat>
          <v-tabs v-model="actionTab" grow density="comfortable" color="primary">
            <v-tab value="alta" prepend-icon="mdi-account-plus-outline">Crear usuario</v-tab>
            <v-tab value="clave" prepend-icon="mdi-lock-reset">Contraseña</v-tab>
          </v-tabs>
          <v-divider />
          <v-window v-model="actionTab">
            <v-window-item value="alta">
              <v-card-text class="pa-5">
                <v-alert v-if="userError" type="error" variant="tonal" density="compact" class="mb-4" closable @click:close="userError = ''">{{ userError }}</v-alert>
                <v-text-field v-model="userForm.full_name" label="Nombre completo" prepend-inner-icon="mdi-account-outline" hide-details="auto" class="mb-3" />
                <v-text-field v-model="userForm.email" label="Correo" type="email" prepend-inner-icon="mdi-email-outline" hide-details="auto" class="mb-3" />
                <v-select v-model="userForm.role" label="Rol" :items="roles.filter((r) => r.active && !r.deleted).map((r) => r.name)" prepend-inner-icon="mdi-shield-account-outline" hide-details="auto" class="mb-3" />
                <v-select v-model="userForm.branch_ids" label="Sucursales" :items="branches" multiple chips closable-chips prepend-inner-icon="mdi-store-outline" hide-details="auto" class="mb-3" />
                <v-text-field v-model="userForm.password" label="Contraseña" type="password" prepend-inner-icon="mdi-lock-outline" :error="!!userForm.password && userForm.password.length < 8" hint="Mínimo 8 caracteres." persistent-hint class="mb-4" />
                <v-btn block color="accent" prepend-icon="mdi-account-plus" :loading="userSaving" :disabled="!userOk" @click="createUser">Crear usuario</v-btn>
              </v-card-text>
            </v-window-item>
            <v-window-item value="clave">
              <v-card-text class="pa-5">
                <v-alert v-if="pwError" type="error" variant="tonal" density="compact" class="mb-4" closable @click:close="pwError = ''">{{ pwError }}</v-alert>
                <v-alert type="warning" variant="tonal" density="compact" class="mb-4" icon="mdi-alert-outline">Comunique la nueva contraseña por un canal seguro.</v-alert>
                <v-text-field v-model="pwForm.email" label="Correo del usuario" type="email" prepend-inner-icon="mdi-email-outline" hide-details="auto" class="mb-3" />
                <v-text-field v-model="pwForm.password" label="Nueva contraseña" type="password" prepend-inner-icon="mdi-lock-reset" :error="!!pwForm.password && pwForm.password.length < 8" hint="Mínimo 8 caracteres." persistent-hint class="mb-4" />
                <v-btn block color="warning" prepend-icon="mdi-key-change" :loading="pwSaving" @click="resetPassword">Restablecer contraseña</v-btn>
              </v-card-text>
            </v-window-item>
          </v-window>
        </v-card>
      </v-col>
    </v-row>

    <v-dialog v-model="roleDialog" max-width="520">
      <v-card>
        <v-card-title class="text-h6 font-weight-bold">Crear nuevo rol</v-card-title>
        <v-card-subtitle>El nombre se normaliza a mayúsculas y no puede repetirse.</v-card-subtitle>
        <v-card-text class="pt-4">
          <v-alert v-if="roleError" type="error" variant="tonal" density="compact" class="mb-4">{{ roleError }}</v-alert>
          <v-text-field
            v-model="roleForm.name"
            label="Nombre del rol"
            placeholder="SUPERVISOR"
            prepend-inner-icon="mdi-shield-account-outline"
            :error="!!roleForm.name && !roleNameOk"
            hint="Sin espacios. Ejemplo: SUPERVISOR, JEFE_TALLER"
            persistent-hint
            class="mb-4"
            @keyup.enter="createRole"
          />
          <v-textarea v-model="roleForm.description" label="Descripción (opcional)" rows="2" maxlength="200" counter hide-details="auto" />
        </v-card-text>
        <v-card-actions class="pa-4 pt-0">
          <v-spacer />
          <v-btn variant="text" @click="roleDialog = false">Cancelar</v-btn>
          <v-btn color="accent" prepend-icon="mdi-plus" :loading="roleSaving" @click="createRole">Crear rol</v-btn>
        </v-card-actions>
      </v-card>
    </v-dialog>

    <v-dialog v-model="editDialog" max-width="520">
      <v-card>
        <v-card-title class="text-h6 font-weight-bold">Editar rol</v-card-title>
        <v-card-subtitle>
          <template v-if="editForm.name.trim().toUpperCase() !== editForm.current">
            Se renombrará de <strong>{{ editForm.current }}</strong> a <strong>{{ editForm.name.trim().toUpperCase() }}</strong> y los {{ role?.users_count ?? 0 }} usuario(s) asignados lo seguirán automáticamente.
          </template>
          <template v-else>Modifique el nombre o la descripción del rol.</template>
        </v-card-subtitle>
        <v-card-text class="pt-4">
          <v-alert v-if="editError" type="error" variant="tonal" density="compact" class="mb-4">{{ editError }}</v-alert>
          <v-text-field
            v-model="editForm.name"
            label="Nombre del rol"
            prepend-inner-icon="mdi-shield-account-outline"
            :error="!!editForm.name && !editNameOk"
            hint="Sin espacios. Ejemplo: SUPERVISOR, JEFE_TALLER"
            persistent-hint
            class="mb-4"
            @keyup.enter="saveRole"
          />
          <v-textarea v-model="editForm.description" label="Descripción" rows="2" maxlength="200" counter hide-details="auto" />
        </v-card-text>
        <v-card-actions class="pa-4 pt-0">
          <v-spacer />
          <v-btn variant="text" @click="editDialog = false">Cancelar</v-btn>
          <v-btn color="info" prepend-icon="mdi-content-save-outline" :loading="editSaving" @click="saveRole">Guardar cambios</v-btn>
        </v-card-actions>
      </v-card>
    </v-dialog>

    <v-dialog :model-value="!!delivery" max-width="520" @update:model-value="delivery = null">
      <v-card v-if="delivery">
        <v-card-title class="text-h6 font-weight-bold">Contraseña temporal</v-card-title>
        <v-card-subtitle>Entréguesela ahora a {{ delivery.full_name }}. No se volverá a mostrar.</v-card-subtitle>
        <v-card-text class="pt-4">
          <v-alert type="warning" variant="tonal" density="compact" icon="mdi-alert-outline" class="mb-4">
            Comuníquela por un canal seguro. Caduca el {{ new Date(delivery.expires_at).toLocaleString('es-MX') }}.
          </v-alert>
          <v-sheet color="surface-variant" rounded="lg" class="pa-4 text-center">
            <div class="text-caption text-medium-emphasis mb-1">{{ delivery.email }}</div>
            <div class="text-h5 font-weight-bold" style="letter-spacing: 2px">{{ delivery.temporary_password }}</div>
          </v-sheet>
        </v-card-text>
        <v-card-actions class="pa-4 pt-0">
          <v-spacer />
          <v-btn color="primary" @click="delivery = null">Entendido</v-btn>
        </v-card-actions>
      </v-card>
    </v-dialog>

    <v-dialog v-model="editUserDialog" max-width="560">
      <v-card>
        <v-card-title class="text-h6 font-weight-bold">Editar usuario</v-card-title>
        <v-card-subtitle>Modifique nombre, correo, rol y sucursales. La contraseña se gestiona desde “Contraseña”.</v-card-subtitle>
        <v-card-text class="pt-4">
          <v-alert v-if="editUserError" type="error" variant="tonal" density="compact" class="mb-4" closable @click:close="editUserError = ''">{{ editUserError }}</v-alert>
          <v-text-field v-model="editUserForm.full_name" label="Nombre completo" prepend-inner-icon="mdi-account-outline" hide-details="auto" class="mb-3" />
          <v-text-field v-model="editUserForm.email" label="Correo" type="email" prepend-inner-icon="mdi-email-outline" hide-details="auto" class="mb-3" />
          <v-select v-model="editUserForm.role" label="Rol" :items="roles.filter((r) => r.active && !r.deleted).map((r) => r.name)" prepend-inner-icon="mdi-shield-account-outline" hide-details="auto" class="mb-3" />
          <v-select v-model="editUserForm.branch_ids" label="Sucursales" :items="branches" multiple chips closable-chips prepend-inner-icon="mdi-store-outline" hide-details="auto" class="mb-1" />
          <div class="text-caption text-medium-emphasis">Debe asignar al menos una sucursal activa.</div>
        </v-card-text>
        <v-divider />
        <v-card-actions class="pa-4">
          <v-spacer />
          <v-btn variant="text" @click="editUserDialog = false">Cancelar</v-btn>
          <v-btn color="info" prepend-icon="mdi-content-save-outline" :loading="editUserSaving" :disabled="!editUserOk" @click="saveUser">Guardar cambios</v-btn>
        </v-card-actions>
      </v-card>
    </v-dialog>

    <v-dialog v-model="userStatusDialog" max-width="520">
      <v-card>
        <v-card-title class="text-h6 font-weight-bold">{{ userStatusNext === 'SUSPENDIDO' ? 'Suspender usuario' : 'Activar usuario' }}</v-card-title>
        <v-card-subtitle v-if="userStatusTarget">{{ userStatusTarget.full_name }} · {{ userStatusTarget.email }}</v-card-subtitle>
        <v-card-text class="pt-4">
          <v-alert :type="userStatusNext === 'SUSPENDIDO' ? 'warning' : 'success'" variant="tonal" density="comfortable">
            <template v-if="userStatusNext === 'SUSPENDIDO'">
              Va a suspender este usuario. No podrá iniciar sesión mientras esté suspendido. Confirme la acción para continuar.
            </template>
            <template v-else>
              Va a activar este usuario nuevamente. Podrá iniciar sesión si su rol y credenciales son válidos. Confirme la acción para continuar.
            </template>
          </v-alert>
        </v-card-text>
        <v-divider />
        <v-card-actions class="pa-4">
          <v-spacer />
          <v-btn variant="text" @click="userStatusDialog = false">Cancelar</v-btn>
          <v-btn :color="userStatusNext === 'SUSPENDIDO' ? 'warning' : 'success'" :loading="userStatusBusy" @click="confirmUserStatus">Confirmar</v-btn>
        </v-card-actions>
      </v-card>
    </v-dialog>

    <v-snackbar v-model="snackbar" color="success" timeout="3500" location="bottom right">
      <v-icon class="mr-2">mdi-check-circle</v-icon>{{ notice }}
    </v-snackbar>
  </div>
</template>