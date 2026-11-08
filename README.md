# Taller Mecánico

> Versión de documentación: 1.1.0 · Actualizada: 2026-11-05

Aplicación local para administrar talleres, usuarios, clientes y vehículos por
sucursal. El acceso, la autorización por rol y la auditoría son transversales.

## Arranque

Requiere **Python 3.12**. Las versiones fijadas en `requirements.txt`
(`pydantic-core==2.27.2`) no tienen ruedas para Python 3.13 o superior y fallarían
al compilar. No agregue 3.12 al `PATH`; invoque el intérprete por ruta completa.

En una terminal, desde `backend/`:

```powershell
cd backend
& "$env:LOCALAPPDATA\Programs\Python\Python312\python.exe" -m pip install -r requirements.txt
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

## Validación antes de entregar

```powershell
# backend/
& "$env:LOCALAPPDATA\Programs\Python\Python312\python.exe" -m unittest discover -s tests -v

# frontend/
npm run build
```

## Acceso inicial (desarrollo local)

Para desarrollo local, el sistema puede cargar datos/cuentas de demostración **solo si** `SEED_DEMO_USERS=1` (comportamiento por defecto en local). **No uses cuentas de demostración en un despliegue público**: desactívalas (`SEED_DEMO_USERS=0`) y crea usuarios/contraseñas seguras desde la administración.

La base local se genera en `backend/taller.db`; no se versiona.
