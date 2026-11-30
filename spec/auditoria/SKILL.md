---
name: auditoria-taller
description: "Audita e inspecciona el proyecto Taller Mecánico (Vue 3 + Vuetify/Vite frontend, FastAPI + SQLite backend) desde un chat completamente nuevo. Verifica estructura, configuración, seguridad, base de datos/catálogo SEPOMEX, integridad de rutas y UI, estado de git, build/pruebas y coherencia de despliegue (local/Render/Netlify). Úsala cuando pidan revisar, diagnosticar, dar el estado real, validar antes de entregar/subir o detectar riesgos en este repositorio."
metadata:
  version: "1.2.0"
---

# Auditoría — Taller Mecánico

Inspecciona el repositorio **Taller Mecánico** y reporta su estado real con evidencia observable. No asumas: verifica leyendo archivos, ejecutando comprobaciones proporcionales y contrastando configuración con el comportamiento esperado. No modifiques código ni configuración salvo que el usuario lo pida explícitamente; si encuentras hallazgos, priorízalos y propón correcciones.

## Alcance del proyecto (referencia rápida)
- **Frontend**: Vue 3 + Vuetify 3 + TypeScript + Vite en `frontend/` (`src/`, `components/`, `api.ts`, `factories/`). UI local: `http://localhost:5173` (o `127.0.0.1:5173`).
- **Backend**: FastAPI (Python **3.12**) + SQLite en `backend/app/` (`main.py`, `accounts.py`, `vehicles.py`, `workshops.py`, `client_registration.py`), pruebas `backend/tests/` (`unittest`), BD local `backend/taller.db` (no versionada), uploads en `backend/uploads/` servidos en `/uploads`. API local: `http://127.0.0.1:8000` (`GET /health`).
- **Datos/geo**: catálogo SEPOMEX `backend/data/cpdescarga.txt` cargado a `codigos_postales` (`ensure_postal_catalog`); fallbacks en código (INEGI, captura manual, lookup externo Zippopotam cuando no hay catálogo) — verificar comportamiento real.
- **Documentación/estado**: `README.md`, `plan.md`, `spec/agents/AGENTS.md`, `spec/orquestador/` y skills en `spec/`.

## Flujo de inspección (chat nuevo)
1. **Contexto base**: lee `README.md`, `spec/agents/AGENTS.md` y `plan.md` para entender arranque, convenciones, módulos entregados y pendientes.
2. **Estado del repositorio**: ejecuta `git status --short --branch`, revisa remoto/rama y cambios sin commit; identifica archivos sensibles/locales presentes o rastreados (BD, `.env`, logs, `uploads`, `.scannerwork`, `node_modules`, `dist`, `.venv`, `__pycache__`). Contrasta con `.gitignore`.
3. **Configuración y secretos**:
   - Backend: `SEED_DEMO_USERS` (default `1`, en público debe ser `0`), `CORS_ORIGINS` (default local), montaje `/uploads`, rutas clave (`/health`, `/auth/login`, `/public/workshops`, `/geo/*`, `/postal-codes/*`, `/workshops`, `/vehicles`, `/clients`, `/users`, `/roles`). Busca credenciales/secretos hardcodeados expuestos y tokens en archivos no ignorados.
   - Frontend: `VITE_API_URL` en `frontend/src/api.ts` (fallback local) y uso de `apiBaseUrl` para recursos/imágenes; que no queden URLs fijas a `127.0.0.1:8000` en componentes.
4. **Autenticación, roles y reglas** (evidencia en código/rutas): login valida credenciales, `user_branches` para `branch_id`, rol/usuario activos; autorización por rol y sucursal en operaciones sensibles (ADMINISTRADOR/RECEPCIONISTA según módulo); suspensiones (no borrado) y reglas de negocio (vehículos: no suspender afiliado, no afiliar suspendido; edición sin cambiar VIN, etc.). Compara con `plan.md`/pruebas existentes.
5. **Datos, catálogo y dirección**: existencia y carga de `backend/data/cpdescarga.txt`, creación/llenado de `codigos_postales`, y fallbacks (entidades INEGI, combobox/manual, lookup externo) — detecta riesgo de 500 si falta tabla/catálogo y verifica respuestas seguras.
6. **Calidad y ejecución (proporcional, con evidencia)**:
   - Backend (desde `backend/`, Python 3.12): `& "$env:LOCALAPPDATA\Programs\Python\Python312\python.exe" -m unittest discover -s tests -v` (o `.\\.venv\\Scripts\\python.exe` si existe venv).
   - Frontend (desde `frontend/`): `npm run build`.
   - No afirmes “funciona” sin resultado observado; si no puedes ejecutar algo, indícalo y qué faltó.
7. **Despliegue (si aplica)**: coherencia front/back (Netlify/Vercel estático con `VITE_API_URL` → backend Render/Koyeb u otro), `CORS_ORIGINS` exacto, `SEED_DEMO_USERS=0` en público, comando/start sin `--reload`, runtime Python 3.12. Señala la limitación conocida: **SQLite + `uploads/` en FS efímero** (pérdida de datos/archivos en reinicios/redeploys en planes free).

## Criterios y hallazgos
- Clasifica hallazgos por severidad (crítico/alto/medio/bajo/informativo) con **archivo/línea o comando** que lo evidencie.
- Revisa: seguridad (secretos, CORS, seeds demo en público, exposición de info), integridad de datos/reglas, paridad validación front-back, errores silenciosos o 500 en rutas de uso, y deriva respecto a `plan.md`/AGENTS.
- Considera patrones del proyecto: Factory Method en payloads frontend, Facade/Observer en flujos backend, validación en ambos lados, auditoría en escrituras.

## Formato de reporte
Entrega:
- **Resumen ejecutivo**: estado general y principales riesgos.
- **Evidencia**: comandos ejecutados y resultados (tests/build/git), endpoints/config revisados.
- **Hallazgos**: tabla o lista (severidad, ubicación, descripción, impacto, recomendación).
- **Cobertura de la auditoría**: qué se revisó y qué no (y por qué).
- **Acciones sugeridas**: priorizadas, acotadas al alcance del proyecto (sin ampliar módulos futuros salvo que se pida).

## Límites
- Solo inspección/reporte por defecto. No instales dependencias, no cambies entornos remotos, no expongas ni inventes credenciales/tokens, y no ejecutes acciones destructivas sin autorización explícita. Conserva la funcionalidad y reglas existentes al proponer cambios.
