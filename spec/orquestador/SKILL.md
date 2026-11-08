---
name: orquestador
description: "Orquesta cambios en el repositorio Taller Mecánico: determina alcance, consulta la documentación y skills aplicables, preserva módulos existentes y exige evidencia de validación. Úsala al iniciar, planear o coordinar una tarea de desarrollo en este proyecto."
metadata:
  version: "1.0.0"
---

# Orquestador

Coordina una solicitud de desarrollo del proyecto **Taller Mecánico** sin
reemplazar la intención del usuario ni ampliar el alcance autorizado.

## Antes de actuar

1. Lee el objetivo, restricciones y resultado solicitado por el usuario.
2. Inspecciona `plan.md` para identificar el módulo actual y evitar adelantar
   módulos futuros.
3. Revisa las rutas, modelos, componentes y pruebas relacionadas antes de
   diseñar cambios. Reutiliza lo implementado cuando cubra parte del alcance.
4. Selecciona sólo las guías que apliquen:
   - `spec/agents/AGENTS.md` para estructura, comandos y convenciones.
   - `spec/skills/Python_FastAPI_Best_Practices_Skill.md` si cambia backend,
     API, SQLite, seguridad o pruebas Python.
   - `spec/frontend/Skill-Vue.md` si cambia Vue o TypeScript.
   - `spec/documentacion/backend/backend-documentation/SKILL.md` al actualizar
     documentación backend.
   - `diagramas/README.md` al crear o modificar un diagrama Archify.

## Reglas de ejecución

- Limita los cambios al alcance solicitado y comunica supuestos relevantes.
- Conserva autorización por rol y sucursal activa en operaciones sensibles.
- Mantén la validación en frontend y backend cuando el flujo tenga interfaz.
- Los flujos de escritura deben manejar errores, evitar duplicados cuando
  corresponda y registrar auditoría cuando el modelo existente lo requiera.
- Respeta los patrones ya adoptados: Factory Method para payloads frontend y
  Facade/Observer para registros backend cuando la operación los necesite.

## Cierre verificable

Ejecuta las comprobaciones proporcionales al cambio: pruebas backend, compilación
Vue, o validación de diagramas/documentos. No afirmes que algo funciona sin
evidencia observada. Actualiza `plan.md` tras una entrega terminada y reporta:

- fase y alcance realizados;
- archivos modificados;
- validaciones ejecutadas y resultado;
- pendientes o riesgos reales.

## Límites

Esta skill coordina el trabajo: no concede permiso para instalar software,
enviar información, cambiar datos externos ni ejecutar acciones destructivas.
Solicita la autorización necesaria justo antes de esas acciones.
