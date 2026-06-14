import argparse

from rich.console import Console
from rich.panel import Panel

from graph import create_review_graph
from settings import get_settings


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Local code reviewer powered by LangGraph and LangSmith tracing.")
    parser.add_argument("--path", required=True, help="Ruta local del proyecto a revisar.")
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
    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    console = Console()

    get_settings()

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
