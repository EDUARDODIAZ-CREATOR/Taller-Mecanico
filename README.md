# Taller Mecánico

> Versión de documentación: 1.2.0 · Actualizada: 2026-12-02

Aplicación para administrar talleres, usuarios, clientes y vehículos por
sucursal. El acceso, la autorización por rol y la auditoría son transversales.

## Arranque

Requiere **Python 3.12**. Las versiones fijadas en `requirements.txt`
(`pydantic-core==2.27.2`) no tienen ruedas para Python 3.13 o superior y fallarían
al compilar. No agregue 3.12 al `PATH`; invoque el intérprete por ruta completa.

En una terminal, desde `backend/`:

```powershell
cd backend
& "$env:LOCALAPPDATA\Programs\Python\Python312\python.exe" -m pip install -r requirements.txt
$env:SEED_DEMO_USERS = "1"   # sólo para probar con cuentas de demostración
& "$env:LOCALAPPDATA\Programs\Python\Python312\python.exe" -m uvicorn app.main:app --reload --port 8000
```

En otra terminal, desde `frontend/`:

```powershell
cd frontend
npm install
npm run dev
```

Abra [http://127.0.0.1:5173](http://127.0.0.1:5173). La API queda en
`http://127.0.0.1:8000`; puede comprobarse con `GET /health`.

## Variables de entorno

La referencia completa está en `.env.example`. El backend no lee archivos
`.env`: defina las variables en el shell o en el panel de la plataforma.

| Variable | Uso |
|---|---|
| `TALLER_JWT_SECRET` | Firma de tokens. **Obligatoria en producción**, mínimo 32 caracteres; el arranque falla si falta o conserva el valor por defecto. |
| `APP_ENV` | `production` activa las validaciones de producción. En Render se detecta automáticamente. |
| `DOCS_ENABLED` | `1` muestra `/docs`, `/redoc` y `/openapi.json`; `0` los oculta. Por defecto `1` en desarrollo y `0` en producción. |
| `SEED_DEMO_USERS` | `0` por defecto. Con `1` crea las cuentas de demostración; úsalo sólo en local/demo. |
| `BOOTSTRAP_ADMIN_EMAIL` / `BOOTSTRAP_ADMIN_PASSWORD` | Opcional: crea el primer administrador en una base nueva, sin cuentas conocidas. Sólo actúa si no existe ningún administrador y la contraseña tiene 12+ caracteres. |
| `CORS_ORIGINS` | Orígenes permitidos, separados por coma. |
| `VITE_API_URL` | URL plana del backend para el frontend (sin barra final). Se define al compilar. |

## Acceso inicial

Con una base nueva y sin variables de arranque no hay usuarios: defina
`BOOTSTRAP_ADMIN_EMAIL` y `BOOTSTRAP_ADMIN_PASSWORD`, o use
`SEED_DEMO_USERS=1` en local. Las cuentas de demostración
(`admin@taller.com` / `Admin123!`, `recepcion@taller.com` / `Recepcion123!`)
**no deben usarse en un despliegue público**.

## Seguridad relevante

- Contraseñas con PBKDF2-SHA256 (310 000 iteraciones + salt) y tokens HMAC con expiración.
- Autorización por rol y sucursal activa en cada operación; un rol suspendido invalida las sesiones.
- `ADMINISTRADOR` y `CLIENTE` son roles del sistema: no pueden renombrarse ni suspenderse.
- Recuperación de contraseña con respuesta genérica (no revela si la cuenta existe).
- Las contraseñas temporales caducan y el login rechaza las vencidas.
- `/uploads` exige sesión válida; las imágenes se validan por bytes reales (JPG, PNG o WebP).
- Límite de intentos en login, registro público y recuperación.
- Cabeceras de seguridad y CSP tanto en la API como en el frontend.

## Respaldos

En Render el sistema de archivos es efímero: `taller.db` y `uploads/` pueden
perderse en cada redespliegue. Descargue respaldos con frecuencia:

```powershell
cd backend
.\.venv\Scripts\python.exe scripts\backup_database.py
```

El archivo se guarda en `backend/backups/` (ignorado por git). Para producción se
recomienda migrar a PostgreSQL y almacenamiento persistente (por ejemplo S3).

## Validación antes de entregar

```powershell
# backend/
& "$env:LOCALAPPDATA\Programs\Python\Python312\python.exe" -m unittest discover -s tests -v

# frontend/
npm run build
```

## Despliegue actual

- Frontend: Netlify (`https://tallermec.netlify.app`).
- Backend: Render (`https://taller-mecanico-backend-eijv.onrender.com`).

En Render configure `TALLER_JWT_SECRET` con un valor aleatorio de 32+ caracteres,
`SEED_DEMO_USERS=0`, `APP_ENV=production` y `CORS_ORIGINS` con la URL de Netlify.
La documentación interactiva queda oculta en producción; si desea conservarla,
defina `DOCS_ENABLED=1`.
La base local se genera en `backend/taller.db`; no se versiona.
