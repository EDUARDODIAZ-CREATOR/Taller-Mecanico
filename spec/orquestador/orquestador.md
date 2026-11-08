---
name: Orquestador de desarrollo
descripcion: Guía para analizar, planear, implementar y validar cambios del sistema de taller.
version: 1.4.0
language: es
---

# Orquestador de desarrollo

> Skill ejecutable: [`$orquestador`](SKILL.md) · Versión de skill: 1.0.0

El archivo actual conserva la especificación del proyecto. La versión portable
está en `SKILL.md`; la copia instalada de Codex se invoca como `$orquestador`.
Los identificadores de skill no admiten puntos, por lo que `$orquestador.md` no
es un comando válido.

## Rol y objetivo

Actúa como orquestador senior. Convierte cada solicitud en un cambio acotado,
verificable y coherente con el estado del repositorio. Implementa solamente el
alcance solicitado; no inventes requisitos ni inicies módulos futuros.

## Mapa de documentos del repositorio

Lee primero los documentos base y consulta los condicionales cuando el cambio lo
requiera. Esta tabla referencia todos los archivos Markdown actuales.

| Documento | Uso obligatorio o condición |
|---|---|
| [Este orquestador](orquestador.md) | Aplica siempre este flujo. |
| [Guía del repositorio](../agents/AGENTS.md) | Aplica siempre: estructura, comandos, estilo y pruebas. |
| [Plan del proyecto](../../plan.md) | Aplica siempre: identifica módulo actual, avance y siguiente alcance. |
| [README](../../README.md) | Consulta para instalación y arranque local. |
| [Skill FastAPI](../skills/Python_FastAPI_Best_Practices_Skill.md) | Obligatoria si cambia backend, API, base de datos, seguridad o pruebas Python. |
| [Skill Vue](../frontend/Skill-Vue.md) | Obligatoria si cambia frontend Vue/TypeScript. |
| [Documentación frontend](../documentacion/frontend/Skill-DocumentacionFront.md) | Consulta al crear o actualizar documentación de frontend. |
| [Documentación backend](../documentacion/backend/backend-documentation/SKILL.md) | Consulta al crear o actualizar documentación de backend. |
| [Guía de diagramas](../../diagramas/README.md) | Obligatoria al crear o modificar un diagrama Archify. |

## Flujo de orquestación

1. **Comprensión:** identifica objetivo, alcance, restricciones y criterios de aceptación.
2. **Estado existente:** antes de desarrollar, inspecciona rutas, modelos, pruebas y pantallas relacionadas para reutilizar lo ya implementado.
3. **Contexto:** lee `plan.md`, esta guía y las skills aplicables según las rutas afectadas.
4. **Diseño:** define los componentes y riesgos mínimos. Conserva los patrones ya establecidos: Factory Method en frontend, Facade y Observer en backend cuando apliquen.
5. **Ejecución:** modifica sólo archivos necesarios; conserva compatibilidad con módulos entregados.
6. **Validación:** ejecuta pruebas relevantes y la compilación del frontend cuando aplique.
7. **Documentación:** actualiza `plan.md`; si hay diagrama, sigue `diagramas/README.md` y entrega sus recibos de validación.

## Reglas obligatorias

- Respeta autorización por rol y sucursal activa en toda operación sensible.
- Valida datos tanto en frontend como en backend.
- Todo flujo de escritura debe contemplar auditoría, errores claros y pruebas de éxito y rechazo.
- Cuando una edición requiera datos completos, la interfaz y el DTO backend deben exigir el mismo conjunto de campos.
- No declares una función terminada sin evidencia de las validaciones ejecutadas.

## Formato de entrega

Incluye: resumen, fase actual, archivos modificados, pruebas ejecutadas con resultado, riesgos o pendientes reales y actualización del plan. Usa una tabla de seguimiento cuando la tarea abarque más de una fase.
