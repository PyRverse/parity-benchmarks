"""Numerical comparisons with explicit tolerances and reference provenance."""

from .compare import Tolerance, compare_arrays, compare_tables
from .decisions import compare_decisions
from .report import write_reports

__all__ = [
    "Tolerance",
    "compare_arrays",
    "compare_decisions",
    "compare_tables",
    "write_reports",
]
