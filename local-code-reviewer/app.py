import argparse
from typing import Optional

from dotenv import dotenv_values
from langsmith import Client
from rich.console import Console
from rich.panel import Panel

from graph import create_review_graph
from settings import get_settings


LANGSMITH_DIAGNOSTIC_VARS = [
    "LANGSMITH_TRACING",
    "LANGSMITH_API_KEY",
    "LANGSMITH_PROJECT",
    "LANGSMITH_ENDPOINT",
    "LANGSMITH_WORKSPACE_ID",
]


def _mask_secret(value: Optional[str]) -> str:
    if not value:
        return "<missing>"
    if len(value) <= 8:
        return "*" * len(value)
    return f"{value[:4]}...{value[-4:]} (len={len(value)})"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Local code reviewer powered by LangGraph and LangSmith tracing.")
    parser.add_argument("--path", help="Ruta local del proyecto a revisar.")
    parser.add_argument("--max-files", type=int, default=15, help="Numero maximo de archivos a revisar.")
    parser.add_argument(
        "--max-chars-per-file",
        type=int,
        default=12000,
        help="Numero maximo de caracteres a leer por archivo.",
    )
    parser.add_argument(
        "--mode",
        choices=["full", "security", "architecture", "bugs", "maintainability"],
        default="full",
        help="Modo de revision.",
    )
    parser.add_argument(
        "--diagnose-langsmith",
        action="store_true",
        help="Muestra diagnostico de configuracion LangSmith sin ejecutar la revision.",
    )
    return parser


def diagnose_langsmith(console: Console) -> None:
    settings = get_settings()
    env_file_values = dotenv_values(".env")

    console.print("[bold]Diagnostico LangSmith[/bold]")
    console.print(f"Endpoint efectivo: {settings.langsmith_endpoint}")
    console.print(f"Proyecto efectivo: {settings.langsmith_project}")
    console.print(f"Workspace ID efectivo: {settings.langsmith_workspace_id or '<missing>'}")
    console.print(f"Tracing efectivo: {settings.langsmith_tracing}")
    console.print(f"API key efectiva: {_mask_secret(settings.langsmith_api_key)}")

    console.print("\n[bold]Comparacion .env vs runtime[/bold]")
    for name in LANGSMITH_DIAGNOSTIC_VARS:
        file_value = env_file_values.get(name)
        runtime_value = getattr(
            settings,
            name.lower().replace("langsmith_", "langsmith_"),
            None,
        )
        if name == "LANGSMITH_API_KEY":
            file_display = _mask_secret(file_value)
            runtime_display = _mask_secret(runtime_value)
        else:
            file_display = file_value or "<missing>"
            runtime_display = runtime_value or "<missing>"

        same = "yes" if file_value == runtime_value else "no"
        console.print(f"{name}: .env={file_display} | runtime={runtime_display} | same={same}")

    console.print("\n[bold]Prueba de autenticacion[/bold]")
    try:
        client = Client(
            api_url=settings.langsmith_endpoint,
            api_key=settings.langsmith_api_key,
        )
        next(iter(client.list_projects()), None)
    except Exception as exc:
        console.print(f"[red]Fallo autenticacion/conexion:[/red] {type(exc).__name__}: {exc}")
        return

    console.print("[green]Autenticacion LangSmith correcta.[/green]")


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    console = Console()

    get_settings()

    if args.diagnose_langsmith:
        diagnose_langsmith(console)
        return

    if not args.path:
        parser.error("--path is required unless --diagnose-langsmith is used.")

    console.print(f"[bold]Proyecto:[/bold] {args.path}")
    console.print(f"[bold]Modo:[/bold] {args.mode}")

    graph = create_review_graph()
    final_state = graph.invoke(
        {
            "project_path": args.path,
            "max_files": args.max_files,
            "max_chars_per_file": args.max_chars_per_file,
            "mode": args.mode,
            "review_focus": "",
            "files": [],
            "selected_files": [],
            "repository_summary": "",
            "findings": [],
            "prioritized_findings": [],
            "final_report": "",
            "report_path": "",
            "error": None,
        }
    )

    report_path = final_state.get("report_path", "")
    final_report = final_state.get("final_report", "")

    console.print(f"[bold]Reporte generado:[/bold] {report_path}")
    console.print(Panel(final_report[:1200], title="Vista previa del reporte", expand=False))


if __name__ == "__main__":
    main()
