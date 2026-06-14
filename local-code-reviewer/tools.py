import os
from pathlib import Path
from typing import Any, Dict, List

from langsmith import traceable


IGNORED_DIRS = {
    ".git",
    ".venv",
    "venv",
    "node_modules",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    "dist",
    "build",
    ".next",
    ".turbo",
}

IGNORED_FILES = {
    ".env",
    ".env.local",
    ".env.production",
    "package-lock.json",
    "pnpm-lock.yaml",
    "yarn.lock",
    "poetry.lock",
}

ALLOWED_EXTENSIONS = {
    ".py",
    ".js",
    ".jsx",
    ".ts",
    ".tsx",
    ".json",
    ".md",
    ".yml",
    ".yaml",
    ".toml",
    ".css",
    ".html",
}

SPECIAL_ALLOWED_FILES = {"Dockerfile"}


def _is_reviewable_file(path: Path) -> bool:
    if path.name in IGNORED_FILES:
        return False
    if path.name in SPECIAL_ALLOWED_FILES:
        return True
    return path.suffix.lower() in ALLOWED_EXTENSIONS


@traceable(run_type="tool", name="scan_repository_files")
def scan_repository_files(project_path: str) -> List[Dict[str, Any]]:
    root = Path(project_path).resolve()
    files: List[Dict[str, Any]] = []

    for current_root, dirs, filenames in os.walk(root):
        dirs[:] = [dirname for dirname in dirs if dirname not in IGNORED_DIRS]
        current_path = Path(current_root)

        for filename in filenames:
            file_path = current_path / filename
            if not _is_reviewable_file(file_path):
                continue

            try:
                stat = file_path.stat()
            except OSError:
                continue

            relative_path = file_path.relative_to(root).as_posix()
            files.append(
                {
                    "path": str(file_path),
                    "relative_path": relative_path,
                    "name": file_path.name,
                    "extension": file_path.suffix.lower(),
                    "size": stat.st_size,
                }
            )

    return sorted(files, key=lambda item: item["relative_path"])


@traceable(run_type="tool", name="read_text_file")
def read_text_file(path: str, max_chars: int) -> str:
    file_path = Path(path)
    if file_path.name in IGNORED_FILES:
        raise ValueError(f"Refusing to read ignored sensitive file: {file_path.name}")

    with file_path.open("rb") as binary_file:
        sample = binary_file.read(4096)
        if b"\x00" in sample:
            raise ValueError(f"Refusing to read binary file: {file_path}")

    with file_path.open("r", encoding="utf-8", errors="ignore") as text_file:
        content = text_file.read(max_chars + 1)

    if len(content) > max_chars:
        return content[:max_chars] + "\n[TRUNCATED_FILE_CONTENT]"

    return content


@traceable(run_type="tool", name="save_markdown_report")
def save_markdown_report(content: str, output_dir: str = "reports") -> str:
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)
    report_path = output_path / "code_review.md"
    report_path.write_text(content, encoding="utf-8")
    return str(report_path)
