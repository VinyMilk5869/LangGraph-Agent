from enum import Enum
from typing import Any, Dict, List, Optional, TypedDict

from pydantic import BaseModel


class FindingCategory(str, Enum):
    BUG = "BUG"
    SECURITY = "SECURITY"
    PERFORMANCE = "PERFORMANCE"
    MAINTAINABILITY = "MAINTAINABILITY"
    ARCHITECTURE = "ARCHITECTURE"
    STYLE = "STYLE"


class FindingSeverity(str, Enum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class FindingConfidence(str, Enum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class Finding(BaseModel):
    title: str
    category: FindingCategory
    severity: FindingSeverity
    file: str
    line_hint: str
    problem: str
    recommendation: str
    confidence: FindingConfidence


class ReviewState(TypedDict, total=False):
    project_path: str
    max_files: int
    max_chars_per_file: int
    mode: str
    review_focus: str
    files: List[Dict[str, Any]]
    selected_files: List[Dict[str, Any]]
    repository_summary: str
    findings: List[Finding]
    prioritized_findings: List[Finding]
    final_report: str
    report_path: str
    error: Optional[str]
