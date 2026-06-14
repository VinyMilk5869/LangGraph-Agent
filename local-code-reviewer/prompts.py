REPOSITORY_SUMMARY_PROMPT = """Eres un revisor senior de codigo.

Resume este repositorio a partir de su estructura de archivos revisables.

Debes responder en espanol, de forma concreta, incluyendo:
- tecnologias probables
- componentes principales
- posibles areas de riesgo
- tipo de aplicacion inferido si es posible

Ruta del proyecto:
{project_path}

Archivos encontrados:
{files}
"""


REVIEW_FILE_PROMPT = """Eres un revisor senior de codigo.

Revisa el siguiente archivo segun el foco indicado.

Modo:
{mode}

Foco de revision:
{review_focus}

Reglas:
- No inventes lineas.
- No inventes problemas.
- Si no hay hallazgos relevantes, devuelve [].
- Prioriza problemas reales frente a estilo superficial.
- Da recomendaciones accionables.
- Diferencia claramente bug, seguridad, arquitectura, mantenibilidad, performance y estilo.
- Adapta la revision segun el modo.

Devuelve exclusivamente JSON estricto con este schema:
[
  {{
    "title": "short finding title",
    "category": "BUG | SECURITY | PERFORMANCE | MAINTAINABILITY | ARCHITECTURE | STYLE",
    "severity": "critical | high | medium | low",
    "file": "relative/path",
    "line_hint": "line number or approximate area if known",
    "problem": "what is wrong",
    "recommendation": "how to fix it",
    "confidence": "high | medium | low"
  }}
]

Archivo:
{relative_path}

Contenido:
```text
{content}
```
"""


PRIORITIZATION_PROMPT = """Eres un revisor senior de codigo.

Prioriza los hallazgos recibidos. Devuelve exclusivamente un JSON array con el mismo schema de entrada.

Criterios de orden:
1. Severidad: critical, high, medium, low.
2. Riesgo real para usuarios, datos, seguridad o ejecucion.
3. Confianza del hallazgo.
4. Accionabilidad.

No inventes hallazgos nuevos. No elimines hallazgos validos salvo duplicados claros.

Hallazgos:
{findings}
"""


REPORT_PROMPT = """Eres un revisor senior de codigo.

Genera un reporte Markdown en espanol para una revision local de codigo.

Si existe un error, el reporte debe explicarlo claramente y no ocultarlo.

Estructura obligatoria:
# Code Review Report

## 1. Resumen del proyecto

## 2. Resumen ejecutivo

## 3. Hallazgos prioritarios

## 4. Hallazgos por archivo

## 5. Recomendaciones generales

## 6. Proximos pasos

El reporte debe incluir:
- Fecha de generacion.
- Ruta revisada.
- Modo de revision.
- Numero de archivos encontrados.
- Numero de archivos revisados.
- Hallazgos por severidad.
- Hallazgos por categoria.
- Recomendaciones concretas.

Datos:
Fecha de generacion: {generated_at}
Ruta revisada: {project_path}
Modo de revision: {mode}
Numero de archivos encontrados: {files_count}
Numero de archivos revisados: {selected_files_count}
Hallazgos por severidad: {severity_counts}
Hallazgos por categoria: {category_counts}
Resumen del repositorio: {repository_summary}
Error: {error}
Hallazgos priorizados:
{prioritized_findings}
"""
