# Plan de desarrollo — Sistema para Taller Mecánico

> Versión del plan: 1.3.0 · Actualizada: 2026-12-02

**Proyecto:** Control y gestión de talleres mecánicos  
**Fase actual:** Módulo 6 — Alta de vehículos y asociación a cliente
**Estado general:** Módulos 1 a 6 terminados; la suspensión y reactivación de vehículos ya está implementada en backend y UI. La revisión de seguridad de diciembre de 2026 corrigió los hallazgos críticos y altos sin retirar funcionalidad.

> **Nota sobre la numeración.** El plan original numeraba el módulo de vehículos como
> «Módulo 3», pero a lo largo del desarrollo se agregaron el panel de cuentas y roles,
> el alta de taller y el panel de clientes. Para evitar dos «Módulo 3» distintos, el
> módulo de vehículos quedó como **Módulo 6**, que es el sexto entregado. Los módulos 1
> (autenticación), 2 (clientes) y 3 (cuentas y roles) conservan su número original.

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
| ✅ | Módulo 2 | Registro detallado de cliente | Captura nombres y apellidos separados, contactos principal/alternativo y domicilio completo. |
| ✅ | Módulo 2 | Factory Method en frontend | `ClientRegistrationFactory` crea y normaliza el payload enviado a la API. |
| ✅ | Módulo 2 | Validación de cliente | Frontend y backend validan datos obligatorios, correos y teléfonos. |
| ✅ | Módulo 2 | Autorización de creación | Sólo Administrador y Recepcionista pueden registrar clientes. |
| ✅ | Módulo 2 | Control de duplicados | Bloquea alta por nombre completo, correo principal o teléfono principal dentro de la sucursal activa. |
| ✅ | Módulo 2 | Facade en backend | `ClientRegistrationFacade` centraliza duplicado, persistencia, transacción y publicación del evento. |
| ✅ | Módulo 2 | Observer y bitácora | `AuditLogObserver` registra fecha, acción, usuario actor y persona registrada. |
| ✅ | Módulo 2 | Experiencia de registro | El botón se bloquea durante el envío y muestra notificación discreta de éxito o error. |
| ✅ | Módulo 2 | Diagrama Archify | Flujo de autorización, Factory, Facade, Observer, clientes y bitácora generado y validado. |
| ✅ | Calidad | Pruebas Módulo 2 | 6/6 pruebas aprobadas: autenticación, autorización, validaciones, duplicados y bitácora. |
| ✅ | Calidad | Compilación Módulo 2 | `npm run build` aprobado sin errores de tipos. |

## Módulo 3 — Panel de control de cuentas y roles

| Estado | Área | Entregable | Situación actual |
|:---:|---|---|---|
| ✅ | Base de datos | Tabla exclusiva de estados | `estados` con ACTIVO, SUSPENDIDO, PENDIENTE y ENTREGADO, preparada para reutilizarla en otros módulos. |
| ✅ | Base de datos | Roles administrables | `roles` ahora guarda descripción, estado, fecha de actualización y `eliminado_at` para el borrado lógico. |
| ✅ | Reglas | Sin roles repetidos | La clave primaria de `roles` lo impide y el backend responde 409. |
| ✅ | Reglas | Sólo el administrador crea roles | Todos los endpoints del catálogo exigen rol ADMINISTRADOR (403 en el resto). |
| ✅ | Reglas | Suspender y reactivar | `PUT /roles/estado` alterna ACTIVO y SUSPENDIDO sin perder el historial. |
| ✅ | Reglas | Borrado lógico | La tabla `roles` conserva `eliminado_at`; la API no expone `DELETE /roles/{nombre}`, de modo que los roles se suspenden o reactivan sin perder historial. |
| ✅ | Reglas | Roles protegidos | ADMINISTRADOR y CLIENTE no pueden renombrarse ni suspenderse; un rol con usuarios asignados conserva su trazabilidad. |
| ✅ | Interfaz | Panel de cuentas y roles | Navegación lateral, tarjetas de indicadores, catálogo con buscador y filtro de estado. |
| ✅ | Interfaz | Usuarios por rol | Panel lateral con usuarios asignados y disponibles del rol seleccionado. |
| ✅ | Interfaz | Botón crear rol | En la barra superior derecha, sólo visible para administradores. |
| ✅ | Cuentas | Registro público | Botón «Crear cuenta» en el inicio de sesión; el backend asigna siempre el rol CLIENTE. |
| ✅ | Cuentas | Recuperar contraseña | Botón en el inicio de sesión que registra una solicitud; el administrador genera y entrega una contraseña temporal. |
| ✅ | Cuentas | Gestión de usuarios | El panel incluye alta de usuarios con rol y sucursales, y restablecimiento de contraseña. |
| ✅ | Seguridad | Recuperación sin robo de cuentas | Nadie puede cambiar su contraseña desde el login; sólo un administrador la genera y la entrega en persona. |
| ✅ | Calidad | Pruebas del panel | Verificadas contra la API: 201/403/404/409 en creación, suspensión, reactivación y borrado. |
| ✅ | Calidad | Compilación del panel | `npm run build` aprobado con 350 módulos. |

## Módulo 4 — Alta de taller mecánico

| Estado | Área | Entregable | Situación actual |
|:---:|---|---|---|
| ✅ | Modelo | El taller es la sucursal | Se amplía `branches` con RFC, correo, domicilio y foto, conservando los identificadores para no romper usuarios ni clientes. |
| ✅ | Reglas | RFC con expresión regular | `^[A-ZÑ&]{3,4}\d{6}[A-Z0-9]{3}$`: 12 caracteres para persona moral y 13 para persona física. Normalizado a mayúsculas. |
| ✅ | Reglas | Sin talleres repetidos | Índice único sobre RFC y sobre nombre. Ambos casos responden 409. |
| ✅ | Reglas | Sólo administrador o recepción | Los demás roles obtienen 403. |
| ✅ | Reglas | Límite de imagen de 15 MB | Validación en el navegador y en el backend. JPG, PNG y WebP únicamente. |
| ✅ | Reglas | Foto obligatoria | Coherente con el diseño de referencia. Sin foto se rechaza el alta. |
| ✅ | Almacenamiento | Imagen en disco | `backend/uploads/talleres/` con la ruta en la base, servida como archivos estáticos. |
| ✅ | Códigos postales | Catálogo oficial de SEPOMEX | 144,261 códigos con colonia, municipio y estado. Sin clave ni límite de uso. |
| ✅ | Códigos postales | Código postal hacia dirección | Al escribir el CP se llenan colonia, municipio y estado. |
| ✅ | Códigos postales | Dirección hacia código postal | Si no se conoce el CP, se busca por colonia, municipio o estado y se ofrecen resultados. |
| ✅ | Búsqueda | Sin acentos ni mayúsculas | Columnas normalizadas: escribir `Benito Juarez` encuentra `Benito Juárez`. |
| ✅ | Integración | El taller alimenta el inicio de sesión | El selector de sucursal se carga con los talleres registrados. |
| ✅ | Calidad | Pruebas del alta | Verificadas contra el servidor: permisos, duplicados, RFC, imagen y códigos postales. |

## Punto exacto del desarrollo

El **Módulo 6** está consolidado: alta, consulta, asociación a clientes y edición completa de vehículos. La edición se realiza en una pantalla independiente, exige todos los datos principales y registra cada actualización en la bitácora. El siguiente alcance pendiente es el panel de control de vehículos (consulta ampliada, suspensión y reactivación).

## Pasos pendientes inmediatos

| Orden | Estado | Acción | Resultado esperado |
|:---:|:---:|---|---|
| 1 | ✅ | Revisar el Módulo 1 y el entorno. | Se conservó la autenticación, roles y sucursal activa ya existentes. |
| 2 | ✅ | Modelar el registro detallado. | Se añadieron datos personales, contacto alternativo y domicilio. |
| 3 | ✅ | Aplicar patrones requeridos. | Factory Method, Facade y Observer implementados. |
| 4 | ✅ | Registrar la bitácora de creación. | Guarda fecha, usuario actor, persona registrada y acción. |
| 5 | ✅ | Validar backend y frontend. | 6 pruebas aprobadas y compilación Vue exitosa. |
| 6 | ✅ | Documentar con Archify. | Diagrama HTML validado con validación, entrega y browser-check. |

## Próximos módulos

| Estado | Módulo | Alcance |
|:---:|---|---|
| ✅ | Módulo 6 | Alta, asociación y edición completa de vehículos. |
| ✅ | Módulo 7 | Panel de control de vehículos: suspensión y reactivación implementadas en backend y UI; filtros ampliados quedan como mejora futura. |
| ⬜ | Módulo 8 | Órdenes de reparación y seguimiento de estados. |
| ⬜ | Módulo 9 | Diagnósticos, refacciones e inventario. |
| ⬜ | Módulo 10 | Portal de cliente, historial, reportes y auditoría ampliada. |


## Módulo 5 — Panel de control de clientes

| Estado | Área | Entregable | Situación actual |
|:---:|---|---|---|
| ✅ | Modelo | Estado del cliente | `clients` incorpora `estado_id`, `actualizado_at` y `eliminado_at`, apoyándose en el catálogo `estados`. |
| ✅ | Backend | Listar clientes | `GET /clients` con búsqueda por nombre, correo o teléfono, y filtro de activos. |
| ✅ | Backend | Editar cliente | `PUT /clients/{id}` con los mismos campos del alta y control de duplicados al renombrar. |
| ✅ | Backend | Suspender y reactivar | `PUT /clients/{id}/estado` alterna ACTIVO y SUSPENDIDO sin borrar el registro. |
| ✅ | Aislamiento | Solo la sucursal activa | Un cliente de otra sucursal responde 404, tanto al leerlo como al editarlo. |
| ✅ | Auditoría | Cambios registrados | La bitácora guarda CREATE, UPDATE y STATUS_CHANGE con actor y fecha. |
| ✅ | Frontend | Catálogo de clientes | Tarjetas de indicadores, buscador, filtro por estado y tabla con contacto y domicilio. |
| ✅ | Frontend | Editar desde el panel | Diálogo con los tres bloques: nombre, contacto y domicilio. |
| ✅ | Frontend | Suspender en un clic | Botón de pausa o reproducción por cliente con confirmación visual. |
| ✅ | Navegación | Paneles separados | «Panel de clientes» para consultar y editar; «Alta de cliente» conserva el formulario de registro. |
| ✅ | Calidad | Pruebas del panel | Verificadas contra la API: listado, búsqueda, edición, suspensión, permisos y aislamiento por sucursal. |

## Módulo 6 — Alta de vehículos y asociación a cliente

| Estado | Área | Entregable | Situación actual |
|:---:|---|---|---|
| ✅ | Modelo | Tabla de vehículos | VIN, placa, número de serie, marca, modelo, año, versión, color y kilometraje, más estado, fecha de actualización y borrado lógico. |
| ✅ | Reglas | VIN validado | 17 caracteres alfanuméricos sin las letras I, O ni Q, normalizado a mayúsculas. |
| ✅ | Reglas | Placa validada | Letras y números con guiones opcionales, entre 4 y 12 caracteres. |
| ✅ | Reglas | Sin vehículos repetidos | Índices únicos por VIN, placa y número de serie dentro de la sucursal. |
| ✅ | Reglas | Sólo administrador o recepción | Los demás roles obtienen 403. |
| ✅ | Reglas | Imagen de hasta 15 MB | JPG, PNG y WebP, validada en el navegador y en el backend. A diferencia del taller, aquí la foto es opcional. |
| ✅ | Reglas | Kilometraje obligatorio en edición | La edición requiere un valor entre 0 y 2,000,000 km, validado en frontend y backend. |
| ✅ | Asociación | Un cliente admite muchos vehículos | Un vehículo pertenece a un solo cliente. La relación es de uno a muchos, no de muchos a muchos. |
| ✅ | Asociación | Alta sin cliente | El formulario de vehículo ya **no** pide cliente. El vehículo queda registrado en el taller sin afiliación. |
| ✅ | Asociación | Afiliación desde el panel de clientes | Cada fila del catálogo tiene una acción para afilar, quitar o eliminar vehículos de ese cliente. |
| ✅ | Asociación | Listado de disponibles | `GET /vehicles/disponibles` devuelve los vehículos sin afiliar, con buscador. |
| ✅ | Asociación | Quitar no elimina | Desvincular un vehículo lo devuelve a la lista de disponibles sin borrarlo del taller. |
| ✅ | Esquema | `client_id` admite nulos | La tabla se reconstruyó para permitir vehículos sin propietario, conservando los datos. |
| ✅ | Bitácora | Tres acciones registradas | `CREATE` al dar de alta, `AFFILIATE` al afiliar y `DETACH` al quitar. |
| ✅ | Frontend | Contador por cliente | Columna de vehículos con el número de unidades de cada cliente. |
| ✅ | Calidad | Pruebas de afiliación | Verificadas: alta libre, tres vehículos en un cliente, re-afiliación, desvinculación y permisos. |
| ✅ | Calidad | Diagrama Archify | `diagramas/modulo-6-alta-vehiculo.html` actualizado con la cardinalidad correcta. |
| ✅ | Backend | Listado de vehículos | `GET /vehicles` con filtro por cliente y búsqueda por placa, VIN, marca, modelo o propietario. |
| ✅ | Aislamiento | Solo la sucursal activa | Un vehículo de otra sucursal no aparece en el listado. La afiliación respeta la sucursal del cliente y del vehículo. |
| ✅ | Auditoría | Alta registrada | La bitácora guarda la acción, la fecha, el usuario actor y la persona afectada con su detalle. |
| ✅ | Frontend | Formulario con selector de cliente | Al elegir cliente se muestra su correo y teléfono; solo aparecen los de la sucursal. |
| ✅ | Frontend | Botón bloqueado durante el envío | El botón queda deshabilitado y con indicador de carga mientras corre el alta. |
| ✅ | Frontend | Notificación discreta | Aviso verde con el detalle del registro, o mensaje de error en línea. |
| ✅ | Frontend | Imagen junto al formulario | Columna lateral con vista previa, límite de 15 MB y listado de vehículos ya registrados. |
| ✅ | Calidad | Pruebas del alta | Verificadas contra la API: permisos, duplicados, VIN, placa, año, kilometraje, imagen, listado y aislamiento. |
| ✅ | Calidad | Diagrama Archify | `diagramas/modulo-6-alta-vehiculo.html`, validado con las cuatro compuertas. |

## Caso 8 — Edición completa de vehículo

| Estado | Área | Entregable | Situación actual |
|:---:|---|---|---|
| ✅ | Interfaz | Pantalla de edición | Desde el catálogo o el detalle, «Editar vehículo» abre una pantalla completa independiente del listado. |
| ✅ | Interfaz | Datos obligatorios e inmutabilidad | VIN, placa, serie, marca, modelo, año, versión, color y kilometraje deben estar completos para guardar; durante la edición el VIN se muestra bloqueado. |
| ✅ | Backend | Validación de actualización | `PUT /vehicles/{id}` exige los mismos datos completos mediante `VehicleCreate` y rechaza con `422` cualquier VIN distinto al registrado. |
| ✅ | Seguridad | Permisos de edición | Sólo Administrador y Recepcionista pueden modificar vehículos de la sucursal activa. |
| ✅ | Auditoría | Cambio registrado | Cada actualización inserta la acción `UPDATE` con fecha, actor y vehículo afectado. |
| ✅ | Calidad | Pruebas funcionales | Se validaron edición exitosa, campos obligatorios, permisos, auditoría e intento de modificación del VIN, confirmando que se conserva el valor registrado. |

### Pasos realizados en el caso 8

| Paso | Resultado |
|---:|---|
| 1 | Se revisaron el orquestador, el plan y el módulo existente de vehículos. |
| 2 | Se confirmó que la API de actualización y la bitácora ya existían. |
| 3 | Se convirtió la edición en una pantalla completa para diferenciarla del catálogo. |
| 4 | Se hizo obligatorio el kilometraje, completando todos los datos principales del vehículo. |
| 5 | Se añadieron pruebas para actualización, validación de campos, autorización y auditoría. |
| 6 | Se bloqueó el VIN en la pantalla de edición y se añadió la indicación visual de que no puede modificarse. |
| 7 | La fachada compara el VIN recibido con el persistido; una diferencia se rechaza con `422` y no actualiza el registro. |
| 8 | Se ejecutaron la suite backend (9/9) y la compilación del frontend, ambas sin errores. |

## Pasos seguidos en el Módulo 6

| Paso | Resultado |
|---:|---|
| 1 | Se revisaron las precondiciones: entorno arriba, usuario autorizado y estado del plan. |
| 2 | Se corrigió la desalineación de numeración de módulos del plan. |
| 3 | Se creó el módulo `vehicles.py` con la fachada y el observador de auditoría. |
| 4 | Se añadió la tabla con índices únicos para VIN, placa y número de serie. |
| 5 | Se construyeron el alta y el listado con validación de imagen en disco. |
| 6 | Se detectó que la cardinalidad estaba invertida: el vehículo pedía cliente en su propio formulario. |
| 7 | Se reconstruyó la tabla para que `client_id` admita nulos, conservando los datos. |
| 8 | Se quitó el selector de cliente del formulario de vehículo. |
| 9 | Se agregaron al panel de clientes las acciones de afiliar, quitar y eliminar vehículos. |
| 10 | Se corrigió un `INNER JOIN` a `LEFT JOIN` que ocultaba los vehículos sin cliente. |
| 11 | Se probó la afiliación múltiple, la re-afiliación y la desvinculación contra la API. |
| 12 | Se generaron el diagrama con Archify y se limpió la base de prueba. |


## Decisiones de seguridad tomadas

| Decisión | Motivo |
|---|---|
| El registro público asigna siempre el rol CLIENTE | El backend lo impone, no la interfaz: nadie puede autopromocionarse aunque manipule el formulario. |
| Recuperar contraseña no verifica identidad | No hay servidor de correo. La solicitud se registra y un administrador genera una contraseña temporal que entrega en persona. Así nadie puede robar una cuenta autocompletando el formulario. |
| La respuesta de recuperación es genérica | Un correo inexistente responde igual que uno existente, para no revelar qué cuentas hay registradas. |
| ADMINISTRADOR y CLIENTE no se pueden eliminar | ADMINISTRADOR es quien administra el sistema y CLIENTE es el rol del registro público; sin ellos el sistema quedaría sin salida. |
| Un rol con usuarios no se elimina | Obliga a reasignar antes de borrar, evitando dejar cuentas sin rol. |

## Desarrollo realizado en el Módulo 2

| Paso | Resultado |
|---:|---|
| 1 | Se revisó el plan y se verificó que autenticación, roles, sucursales y el acceso autorizado ya estaban implementados. |
| 2 | Se extendió el modelo de cliente para nombres y apellidos, dos correos, dos teléfonos y domicilio dividido. |
| 3 | Se incorporó la fábrica de frontend para formar y normalizar el payload del registro. |
| 4 | Se creó la fachada de backend para coordinar validación, detección de duplicados, almacenamiento y eventos. |
| 5 | Se agregó un observador que inserta la bitácora con fecha, actor, persona y acción. |
| 6 | Se ajustó el formulario para bloquear el botón durante la creación y mostrar una notificación discreta al finalizar. |
| 7 | Se ejecutaron pruebas funcionales y compilación del frontend. |
| 8 | Se descargó y aplicó Archify; el flujo quedó documentado en un artefacto HTML validado. |

## Artefacto de arquitectura

El diagrama interactivo del Módulo 2 se encuentra en:

`C:\Users\jedua\Desktop\Taller Mecanico\.archify\architecture-clientes-modulo2-20261007-173000\registro-clientes.html`

## Comandos de puesta en marcha

```powershell
# Terminal 1: backend (requiere Python 3.12, ver README)
# Nota: no uses .\.venv\Scripts\Activate.ps1 — la ExecutionPolicy de Windows
# PowerShell 5.1 está en Restricted y bloquea los scripts .ps1.
cd "C:\Users\jedua\Desktop\Taller Mecanico\backend"
& "$env:LOCALAPPDATA\Programs\Python\Python312\python.exe" -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

```powershell
# Terminal 2: frontend
cd "C:\Users\jedua\Desktop\Taller Mecanico\frontend"
npm install
npm run build
npm run dev
```

La pantalla de inicio de sesión quedará disponible en `http://localhost:5173`.
