# Taller Mecánico — Módulo 1

Aplicación local para autenticación, autorización por rol/sucursal y alta controlada de clientes.

## Arranque

Requiere **Python 3.12**. Las versiones fijadas en `requirements.txt`
(`pydantic-core==2.27.2`) no tienen ruedas para Python 3.13 o superior y fallarían
al compilar. No agregue 3.12 al `PATH`; invoque el intérprete por ruta completa.

En una terminal:

```powershell
cd backend
& "$env:LOCALAPPDATA\Programs\Python\Python312\python.exe" -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

En otra terminal:

```powershell
cd frontend
npm install
npm run dev
```

Abra la URL que indique Vite. Credenciales de demostración:

- Administrador: `admin@taller.com` / `Admin123!`
- Recepción: `recepcion@taller.com` / `Recepcion123!`

La base local se genera en `backend/taller.db`; no se versiona.
