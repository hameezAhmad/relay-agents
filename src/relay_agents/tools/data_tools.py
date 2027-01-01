"""Read-only CSV inspection and profiling tools (standard library only)."""

from __future__ import annotations

import csv
import statistics
from collections import Counter
from typing import Any

from relay_agents.models import RiskLevel
from relay_agents.tools.base import BaseTool, ToolError, require_str


def _read_rows(tool: BaseTool, arguments: dict[str, Any]) -> tuple[str, list[str], list[dict[str, str]]]:
    path = tool.resolve_inside(require_str(arguments, "path"))
    if not path.is_file():
        raise ToolError(f"csv file not found: {arguments['path']}")
    with path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        columns = list(reader.fieldnames or [])
        rows = [dict(row) for row in reader]
    if not columns:
        raise ToolError("csv file has no header row")
    return str(path.relative_to(tool.project_root)), columns, rows


def _numbers(rows: list[dict[str, str]], column: str) -> list[float]:
    values: list[float] = []
    for row in rows:
        raw = (row.get(column) or "").strip()
        if not raw:
            continue
        try:
            values.append(float(raw))
        except ValueError:
            return []
    return values


class InspectCsvSchemaTool(BaseTool):
    name = "inspect_csv_schema"
    description = "Report columns, row count, missing values, and inferred types."
    risk_level = RiskLevel.READ_ONLY

    def execute(self, arguments: dict[str, Any]) -> dict[str, Any]:
        rel_path, columns, rows = _read_rows(self, arguments)
        schema = []
        for column in columns:
            missing = sum(1 for row in rows if not (row.get(column) or "").strip())
            numeric = bool(rows) and len(_numbers(rows, column)) == len(rows) - missing
            schema.append(
                {
                    "column": column,
                    "type": "numeric" if numeric else "text",
                    "missing": missing,
                }
            )
        return {"path": rel_path, "row_count": len(rows), "columns": schema}


class ProfileCsvTool(BaseTool):
    name = "profile_csv"
    description = "Summary statistics, top categories, and simple anomaly flags."
    risk_level = RiskLevel.READ_ONLY

    def execute(self, arguments: dict[str, Any]) -> dict[str, Any]:
        rel_path, columns, rows = _read_rows(self, arguments)
        numeric_stats: dict[str, Any] = {}
        anomalies: list[dict[str, Any]] = []
        top_categories: dict[str, Any] = {}
        for column in columns:
            values = _numbers(rows, column)
            if values and len(values) >= 3:
                mean = statistics.fmean(values)
                stdev = statistics.pstdev(values)
                numeric_stats[column] = {
                    "count": len(values),
                    "mean": round(mean, 4),
                    "median": round(statistics.median(values), 4),
                    "min": min(values),
                    "max": max(values),
                    "stdev": round(stdev, 4),
                }
                if stdev > 0:
                    for index, value in enumerate(values):
                        z_score = abs(value - mean) / stdev
                        if z_score >= 2.5:
                            anomalies.append(
                                {
                                    "column": column,
                                    "row": index,
                                    "value": value,
                                    "z_score": round(z_score, 2),
                                }
                            )
            else:
                counter = Counter(
                    (row.get(column) or "").strip() for row in rows if (row.get(column) or "").strip()
                )
                if counter:
                    top_categories[column] = [
                        {"value": value, "count": count}
                        for value, count in counter.most_common(3)
                    ]
        return {
            "path": rel_path,
            "row_count": len(rows),
            "numeric": numeric_stats,
            "top_categories": top_categories,
            "anomalies": anomalies[:10],
        }
