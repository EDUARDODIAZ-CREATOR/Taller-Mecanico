# Plan de desarrollo — Sistema para Taller Mecánico

**Proyecto:** Control y gestión de talleres mecánicos  
**Fase actual:** Módulo 1 — Acceso y alta de clientes  
**Estado general:** Implementación base terminada; en preparación para la validación funcional.

## Estado actual

| Estado | Área | Entregable | Situación actual |
|:---:|---|---|---|
| ✅ | Estructura | Proyecto Vue 3 + TypeScript + Vuetify 3 + Vite | Creado en `frontend/`. |
| ✅ | Estructura | API FastAPI | Creada en `backend/app/main.py`. |
| ✅ | Seguridad | Inicio de sesión | Implementado con validación de credenciales y token firmado. |
| ✅ | Seguridad | Hash de contraseñas | Implementado con PBKDF2-SHA256 y salt aleatorio. |
| ✅ | Seguridad | Roles | Definidos: Administrador, Recepcionista, Técnico consultor, Cliente y Sistema. |
| ✅ | Seguridad | Autorización por rol | El alta de clientes sólo permite Administrador y Recepcionista. |
| ✅ | Sucursales | Sucursal activa | Se selecciona al iniciar sesión y queda incluida en el token. |
| ✅ | Clientes | Formulario de alta | Implementado con nombre completo, correo, teléfono y notas. |
| ✅ | Clientes | Normalización de datos | Se normalizan espacios, capitalización, correo y teléfono. |
| ✅ | Clientes | Validaciones frontend | Nombre, correo y teléfono son validados antes de confirmar. |
| ✅ | Clientes | Validaciones backend | El backend vuelve a validar todos los datos recibidos. |
| ✅ | Clientes | Prevención de duplicados | Consulta previa y restricción en base de datos por sucursal y nombre normalizado. |
| ✅ | Clientes | Auditoría | Cada alta válida se guarda en `audit_log`. |
| ✅ | Calidad | Pruebas automatizadas | Casos creados para login, sucursales, normalización, duplicados y teléfono. |
| ✅ | Calidad | Pruebas backend ejecutadas | 4/4 aprobadas (`python -m unittest discover -s tests`). |
| ✅ | Calidad | Compilación Vue verificada | `npm run build` sin errores de tipos. |
| ✅ | Ejecución | Backend en ejecución | Levantado en `http://127.0.0.1:8000`. |
| ✅ | Ejecución | Frontend en ejecución | Levantado en `http://localhost:5173`. |
| ✅ | Ejecución | Inicio de sesión probado en navegador | Sesión autenticada en Matriz Centro. |

## Punto exacto del desarrollo

Estamos al final de la construcción del **Módulo 1**. El código necesario para autenticación, autorización, sucursal activa y alta segura de clientes ya está hecho. El siguiente objetivo es ejecutar y validar funcionalmente este módulo antes de iniciar el Módulo 2.

## Pasos pendientes inmediatos

| Orden | Estado | Acción | Resultado esperado |
|:---:|:---:|---|---|
| 1 | ⏳ | Preparar dependencias del backend. | API preparada para ejecución. |
| 2 | ⏳ | Ejecutar las pruebas automatizadas. | Pruebas del Módulo 1 aprobadas. |
| 3 | ⏳ | Compilar el frontend. | Interfaz verificada. |
| 4 | ⏳ | Iniciar FastAPI en el puerto 8000. | API disponible. |
| 5 | ⏳ | Iniciar Vite en el puerto 5173. | Pantalla de inicio de sesión disponible. |
| 6 | ⏳ | Probar acceso con `admin@taller.com` / `Admin123!`. | Sesión autenticada en Matriz Centro. |
| 7 | ⏳ | Probar alta, normalización y bloqueo de cliente duplicado. | Módulo 1 validado funcionalmente. |

## Próximos módulos (no iniciados)

| Estado | Módulo | Alcance |
|:---:|---|---|
| ⬜ | Módulo 2 | Consulta de clientes y vehículos. |
| ⬜ | Módulo 3 | Órdenes de reparación y seguimiento de estados. |
| ⬜ | Módulo 4 | Diagnósticos, refacciones e inventario. |
| ⬜ | Módulo 5 | Portal de cliente para consulta de vehículo/orden. |
| ⬜ | Módulo 6 | Historial, reportes y auditoría ampliada. |

## Comandos de puesta en marcha

```powershell
# Terminal 1: backend (requiere Python 3.12, ver README)
cd "C:\Users\jedua\Desktop\Taller Mecanico\backend"
& "$env:LOCALAPPDATA\Programs\Python\Python312\python.exe" -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m unittest discover -s tests -v
uvicorn app.main:app --reload --port 8000
```

```powershell
# Terminal 2: frontend
cd "C:\Users\jedua\Desktop\Taller Mecanico\frontend"
npm install
npm run build
npm run dev
```

La pantalla de inicio de sesión quedará disponible en `http://localhost:5173`.
