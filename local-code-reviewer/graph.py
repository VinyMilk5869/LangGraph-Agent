import json
import re
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List

from langchain_core.messages import HumanMessage
from langchain_openai import ChatOpenAI
from langgraph.graph import END, START, StateGraph
from pydantic import ValidationError

from prompts import PRIORITIZATION_PROMPT, REPORT_PROMPT, REPOSITORY_SUMMARY_PROMPT, REVIEW_FILE_PROMPT
from settings import get_settings
from state import Finding, FindingCategory, FindingConfidence, FindingSeverity, ReviewState
from tools import read_text_file, save_markdown_report, scan_repository_files


MODE_FOCUS = {
    "full": "Revisar bugs, seguridad, arquitectura, mantenibilidad, performance y estilo relevante.",
    "security": (
        "Centrarse en secretos, credenciales, inyeccion, validacion de inputs, "
        "dependencias inseguras, exposicion de datos y manejo de errores sensible."
    ),
    "architecture": (
        "Centrarse en separacion de responsabilidades, acoplamiento, estructura del proyecto, "
        "patrones, escalabilidad y duplicacion logica."
    ),
    "bugs": (
        "Centrarse en errores logicos, errores de tipos, edge cases, validaciones faltantes "
        "y errores en flujos de ejecucion."
    ),
    "maintainability": (
        "Centrarse en legibilidad, funciones demasiado largas, duplicacion, nombres confusos, "
        "falta de separacion y configuracion mezclada con logica."
    ),
}

HIGH_PRIORITY_NAMES = {
    "main.py",
    "app.py",
    "server.py",
    "api.py",
    "index.js",
    "index.ts",
    "App.jsx",
    "App.tsx",
    "package.json",
    "pyproject.toml",
    "requirements.txt",
    "Dockerfile",
}

SEVERITY_RANK = {
    FindingSeverity.CRITICAL: 0,
    FindingSeverity.HIGH: 1,
    FindingSeverity.MEDIUM: 2,
    FindingSeverity.LOW: 3,
}


def _get_llm() -> ChatOpenAI:
    settings = get_settings()
    return ChatOpenAI(
        model=settings.azure_openai_deployment_name,
        base_url=settings.azure_openai_base_url,
        api_key=settings.azure_openai_api_key,
        temperature=0,
    )


def _message_content_to_text(content: Any) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for item in content:
            if isinstance(item, dict) and "text" in item:
                parts.append(str(item["text"]))
            else:
                parts.append(str(item))
        return "\n".join(parts)
    return str(content)


def _strip_json_fences(text: str) -> str:
    cleaned = text.strip()
    match = re.fullmatch(r"```(?:json)?\s*(.*?)\s*```", cleaned, flags=re.DOTALL | re.IGNORECASE)
    if match:
        return match.group(1).strip()
    return cleaned


def _validate_finding(item: Dict[str, Any]) -> Finding:
    if hasattr(Finding, "model_validate"):
        return Finding.model_validate(item)
    return Finding.parse_obj(item)


def _finding_to_dict(finding: Finding) -> Dict[str, Any]:
    if hasattr(finding, "model_dump"):
        return finding.model_dump(mode="json")
    return json.loads(finding.json())


def _findings_to_json(findings: List[Finding]) -> str:
    return json.dumps([_finding_to_dict(finding) for finding in findings], ensure_ascii=False, indent=2)


def _parsing_error_finding(file_path: str, reason: str) -> Finding:
    return Finding(
        title="No se pudo parsear la respuesta del modelo",
        category=FindingCategory.MAINTAINABILITY,
        severity=FindingSeverity.LOW,
        file=file_path,
        line_hint="N/A",
        problem=f"La respuesta del modelo no cumplio el JSON esperado: {reason}",
        recommendation="Revisar el prompt o repetir la revision del archivo para obtener JSON valido.",
        confidence=FindingConfidence.HIGH,
    )


def parse_model_findings(response_text: str, file_path: str = "N/A") -> List[Finding]:
    cleaned = _strip_json_fences(response_text)

    try:
        payload = json.loads(cleaned)
    except json.JSONDecodeError as exc:
        return [_parsing_error_finding(file_path, f"JSON invalido ({exc.msg})")]

    if not isinstance(payload, list):
        return [_parsing_error_finding(file_path, "la raiz de la respuesta no es un array")]

    findings: List[Finding] = []
    validation_errors = 0
    for item in payload:
        if not isinstance(item, dict):
            validation_errors += 1
            continue
        try:
            findings.append(_validate_finding(item))
        except ValidationError:
            validation_errors += 1

    if validation_errors:
        findings.append(_parsing_error_finding(file_path, f"{validation_errors} hallazgo(s) no validaron"))

    return findings


def validate_input(state: ReviewState) -> ReviewState:
    project_path = Path(state["project_path"]).expanduser()

    if not project_path.exists():
        return {"error": f"La ruta no existe: {project_path}"}

    if not project_path.is_dir():
        return {"error": f"La ruta no es una carpeta: {project_path}"}

    return {"project_path": str(project_path.resolve()), "error": None}


def scan_repository(state: ReviewState) -> ReviewState:
    files = scan_repository_files(state["project_path"])
    if not files:
        return {"files": [], "error": "No se encontraron archivos revisables en la ruta indicada."}
    return {"files": files, "error": None}


def summarize_repository(state: ReviewState) -> ReviewState:
    files_text = json.dumps(state.get("files", []), ensure_ascii=False, indent=2)
    prompt = REPOSITORY_SUMMARY_PROMPT.format(
        project_path=state["project_path"],
        files=files_text,
    )
    response = _get_llm().invoke([HumanMessage(content=prompt)])
    return {"repository_summary": _message_content_to_text(response.content)}


def _score_file(file_info: Dict[str, Any]) -> int:
    score = 0
    name = file_info["name"]
    relative_path = file_info["relative_path"]
    extension = file_info["extension"]
    size = int(file_info["size"])
    path_parts = Path(relative_path).parts

    if name in HIGH_PRIORITY_NAMES:
        score += 100
    if extension in {".py", ".ts", ".tsx", ".js", ".jsx"}:
        score += 40
    if extension in {".json", ".toml", ".yml", ".yaml"}:
        score += 20
    if any(part in {"src", "app", "server", "api", "lib", "core"} for part in path_parts):
        score += 25
    if any(part in {"test", "tests", "docs", "examples"} for part in path_parts):
        score -= 20
    if size == 0:
        score -= 50
    elif size < 50_000:
        score += 15
    elif size > 250_000:
        score -= 30

    return score


def select_files(state: ReviewState) -> ReviewState:
    max_files = int(state["max_files"])
    selected = sorted(
        state.get("files", []),
        key=lambda item: (-_score_file(item), int(item["size"]), item["relative_path"]),
    )[:max_files]
    return {"selected_files": selected}


def route_review_mode(state: ReviewState) -> ReviewState:
    mode = state["mode"]
    return {"review_focus": MODE_FOCUS[mode]}


def review_files(state: ReviewState) -> ReviewState:
    llm = _get_llm()
    all_findings: List[Finding] = []

    for file_info in state.get("selected_files", []):
        relative_path = file_info["relative_path"]
        try:
            content = read_text_file(file_info["path"], int(state["max_chars_per_file"]))
        except Exception as exc:
            all_findings.append(
                Finding(
                    title="No se pudo leer el archivo",
                    category=FindingCategory.MAINTAINABILITY,
                    severity=FindingSeverity.LOW,
                    file=relative_path,
                    line_hint="N/A",
                    problem=str(exc),
                    recommendation="Revisar permisos, codificacion o si el archivo debe excluirse.",
                    confidence=FindingConfidence.HIGH,
                )
            )
            continue

        prompt = REVIEW_FILE_PROMPT.format(
            mode=state["mode"],
            review_focus=state["review_focus"],
            relative_path=relative_path,
            content=content,
        )
        response = llm.invoke([HumanMessage(content=prompt)])
        all_findings.extend(parse_model_findings(_message_content_to_text(response.content), relative_path))

    return {"findings": all_findings}


def prioritize_findings(state: ReviewState) -> ReviewState:
    findings = state.get("findings", [])
    prompt = PRIORITIZATION_PROMPT.format(findings=_findings_to_json(findings))
    response = _get_llm().invoke([HumanMessage(content=prompt)])
    prioritized = parse_model_findings(_message_content_to_text(response.content), "prioritization")

    return {
        "prioritized_findings": sorted(
            prioritized,
            key=lambda finding: (SEVERITY_RANK[finding.severity], finding.file, finding.title),
        )
    }


def _count_by_field(findings: List[Finding], field_name: str) -> Dict[str, int]:
    counter = Counter(str(getattr(finding, field_name).value) for finding in findings)
    return dict(counter)


def _build_error_report(state: ReviewState, generated_at: str) -> str:
    files_count = len(state.get("files", []))
    selected_files_count = len(state.get("selected_files", []))
    error = state.get("error") or "Error no especificado."

    return f"""# Code Review Report

## 1. Resumen del proyecto

No se pudo completar la revision del proyecto porque el flujo detecto un error antes de revisar archivos.

- Fecha de generacion: {generated_at}
- Ruta revisada: {state.get("project_path", "")}
- Modo de revision: {state.get("mode", "")}
- Numero de archivos encontrados: {files_count}
- Numero de archivos revisados: {selected_files_count}

## 2. Resumen ejecutivo

La revision se detuvo de forma anticipada para evitar ejecutar nodos innecesarios despues de detectar un error.

Error detectado:

```text
{error}
```

## 3. Hallazgos prioritarios

- No se generaron hallazgos de codigo porque no se pudo completar la lectura del proyecto.

## 4. Hallazgos por archivo

- No hay archivos revisados.

## 5. Recomendaciones generales

- Corrige el error indicado y vuelve a ejecutar el agente.
- Verifica que la ruta exista y apunte a una carpeta local.
- Si el problema esta relacionado con permisos, ejecuta el programa desde una terminal con acceso a esa ruta.

## 6. Proximos pasos

1. Corrige la ruta o la condicion que produjo el error.
2. Ejecuta de nuevo el agente con el mismo modo de revision.
"""


def generate_report(state: ReviewState) -> ReviewState:
    prioritized_findings = state.get("prioritized_findings", [])
    generated_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    if state.get("error"):
        final_report = _build_error_report(state, generated_at)
        report_path = save_markdown_report(final_report)
        return {"final_report": final_report, "report_path": report_path}

    report_context = {
        "generated_at": generated_at,
        "project_path": state.get("project_path", ""),
        "mode": state.get("mode", ""),
        "files_count": len(state.get("files", [])),
        "selected_files_count": len(state.get("selected_files", [])),
        "repository_summary": state.get("repository_summary", ""),
        "error": state.get("error") or "N/A",
        "severity_counts": _count_by_field(prioritized_findings, "severity"),
        "category_counts": _count_by_field(prioritized_findings, "category"),
    }
    findings_json = _findings_to_json(prioritized_findings)
    prompt = REPORT_PROMPT.format(
        prioritized_findings=findings_json,
        **report_context,
    )
    response = _get_llm().invoke([HumanMessage(content=prompt)])
    final_report = _message_content_to_text(response.content)
    report_path = save_markdown_report(final_report)
    return {"final_report": final_report, "report_path": report_path}


def _route_after_validate(state: ReviewState) -> str:
    if state.get("error"):
        return "generate_report"
    return "scan_repository"


def _route_after_scan(state: ReviewState) -> str:
    if state.get("error"):
        return "generate_report"
    return "summarize_repository"


def create_review_graph():
    graph = StateGraph(ReviewState)
    graph.add_node("validate_input", validate_input)
    graph.add_node("scan_repository", scan_repository)
    graph.add_node("summarize_repository", summarize_repository)
    graph.add_node("select_files", select_files)
    graph.add_node("route_review_mode", route_review_mode)
    graph.add_node("review_files", review_files)
    graph.add_node("prioritize_findings", prioritize_findings)
    graph.add_node("generate_report", generate_report)

    graph.add_edge(START, "validate_input")
    graph.add_conditional_edges(
        "validate_input",
        _route_after_validate,
        {
            "scan_repository": "scan_repository",
            "generate_report": "generate_report",
        },
    )
    graph.add_conditional_edges(
        "scan_repository",
        _route_after_scan,
        {
            "summarize_repository": "summarize_repository",
            "generate_report": "generate_report",
        },
    )
    graph.add_edge("summarize_repository", "select_files")
    graph.add_edge("select_files", "route_review_mode")
    graph.add_edge("route_review_mode", "review_files")
    graph.add_edge("review_files", "prioritize_findings")
    graph.add_edge("prioritize_findings", "generate_report")
    graph.add_edge("generate_report", END)

    return graph.compile()
