---
name: Python FastAPI Best Practices
version: 1.1.0
language: es
---

# Python FastAPI Best Practices

## Objetivo
Garantizar desarrollo de módulos FastAPI escalables, mantenibles, seguros y eficientes.

## Principios Obligatorios
- Clean Architecture
- SOLID
- DRY
- KISS
- Separation of Concerns
- Type Hints obligatorios
- Validación mediante Pydantic
- Async First cuando aplique
- Repository Pattern para acceso a datos
- Unit Of Work para transacciones complejas

## Estructura de Proyecto
```text
backend/
├── app/                 # rutas, fachadas, observadores y modelos Pydantic
├── tests/               # pruebas funcionales unittest
├── uploads/             # archivos locales no versionados
└── requirements.txt
```

## Reglas FastAPI
### Endpoints
- Máximo una responsabilidad.
- No lógica de negocio en controllers.
- Toda lógica de negocio en fachadas o módulos de dominio; las rutas sólo adaptan la solicitud y respuesta.

### Dependency Injection
- Utilizar Depends.
- Preferir `Depends` para usuario actual, permisos y recursos compartidos.

### Validación
- Utilizar Pydantic.
- Validar entrada y salida.

## Base de Datos
### Reglas
- Prohibido SELECT *.
- Consultar únicamente columnas necesarias.
- Utilizar índices apropiados.
- Implementar paginación.
- Evitar N+1 Queries.
- Utilizar eager loading cuando corresponda.

### Persistencia del proyecto
- El repositorio usa SQLite con conexiones controladas mediante el contexto `db()`.
- Mantener consultas parametrizadas, transacciones cortas e índices únicos de reglas de negocio.
- Si se migra a SQLAlchemy, conservar repositorios explícitos y sesiones controladas; no introducirlo parcialmente.

### Optimización
- Revisar explain plans.
- Minimizar round trips.
- Batch operations para inserciones masivas.

## Seguridad
- JWT.
- Gestión segura de secretos.
- Variables de entorno.
- Validación de permisos.
- Sanitización de entradas.

## Logging
- Logging estructurado.
- Correlation Id.
- Auditoría de errores.

## Testing
### Cobertura mínima
- Pruebas de API para autorización, validación, duplicados, persistencia y auditoría de cada escritura.
- Ejecutar `python -m unittest discover -s tests -v` antes de entregar.

## Convenciones IA
Cuando una IA genere código:
1. Analizar requerimiento.
2. Diseñar arquitectura.
3. Crear DTOs.
4. Crear servicios.
5. Crear repositorios.
6. Crear endpoints.
7. Crear pruebas.
8. Revisar rendimiento.
9. Revisar seguridad.
10. Entregar resultado final.

## Checklist
- [ ] SOLID
- [ ] Clean Architecture
- [ ] Validación
- [ ] Logging
- [ ] Testing
- [ ] Seguridad
- [ ] Optimización SQL
- [ ] Documentación
