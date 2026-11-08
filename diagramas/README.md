# Diagramas de arquitectura

> Versión de documentación: 1.1.0 · Actualizada: 2026-11-05

Todos los diagramas del proyecto viven en esta carpeta. Cada módulo tiene su
diagrama en HTML autónomo: se abre con doble clic y funciona sin internet ni servidor.

## Convenciones

- **Nombre del archivo**: `modulo-<n>-<slug>.html`. Ejemplo: `modulo-4-alta-taller.html`.
- **Artefacto**: HTML autónomo con SVG interactivo, tema claro y oscuro, y exportación a PNG/SVG.
- **Fuente**: junto al HTML va el `<slug>.json` con el que se generó.
- **Evidencia**: los archivos `*.delivery.json`, `*.finalize.json` y `*.browser-check.json`
  son los recibos de validación de Archify. No son necesarios para ver el diagrama,
  pero prueban que pasó las cuatro compuertas: `validate`, `deliver`, `check` y `browser-check`.

## Diagramas

| Módulo | Archivo | Qué documenta |
|---|---|---|
| 2 | `modulo-2-registro-clientes.html` | Registro detallado de clientes con Factory Method, Facade y Observer. |
| 4 | `modulo-4-alta-taller.html` | Alta de taller: RFC, duplicados, imagen en disco y ubicación INEGI. |
| 5 | `modulo-5-panel-clientes.html` | Panel de clientes: consulta, edición y suspensión por sucursal. |
| 6 | `modulo-6-alta-vehiculo.html` | Vehículos: alta sin cliente, afiliación de uno a muchos y edición validada de datos principales. |

## Generar uno nuevo

Archify está instalado en `~\.agents\skills\archify`. Desde la raíz del proyecto:

```powershell
# 1. Escribe el archivo JSON candidato con los componentes y conexiones
# 2. Valida y genera el HTML en una sola pasada
node "$HOME\.agents\skills\archify\bin\archify.mjs" finalize architecture `
  "diagramas\modulo-6-mi-modulo.json" `
  "diagramas\modulo-6-mi-modulo.html" `
  --repo-root "C:\Users\jedua\Desktop\Taller Mecanico" `
  --quality showcase --json
```

Tipos disponibles: `architecture`, `workflow`, `sequence`, `dataflow` y `lifecycle`.

Si vuelves a regenerar un diagrama y el comando falla con
`browser-check will not replace the existing unowned evidence path`, borra primero
el archivo de evidencia viejo:

```powershell
Remove-Item "diagramas\modulo-6-mi-modulo.browser-check.json" -Force
```

## Advertencia

Un diagrama describe lo que el código **debe** hacer en el momento de generarse.
No observa la aplicación en ejecución: si después se borra una validación, el
diagrama la sigue mostrando. Para reflejar la realidad hay que regenerarlo.
