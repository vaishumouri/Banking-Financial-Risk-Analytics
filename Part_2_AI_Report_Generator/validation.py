"""
validation.py - load the Part 1 workbook and validate sheets / columns.

The original workbook is never modified. Aliases from config.py are applied to
an in-memory copy only. Structural problems (missing sheet / column, empty
sheet, unreadable file) are ERRORS and stop the analysis. Data problems
(blank values, non-numeric text) are WARNINGS and are reported, then handled
safely in analysis.py.
"""
from __future__ import annotations

import difflib
import re
from dataclasses import dataclass, field
from typing import Any

import pandas as pd

import config as cfg


class WorkbookValidationError(ValueError):
    """Raised by load_and_validate_workbook() when the workbook is invalid."""

    def __init__(self, errors: list[str]):
        self.errors = errors
        super().__init__("; ".join(errors))


@dataclass
class ValidationResult:
    ok: bool
    file_name: str = ""
    data: dict[str, pd.DataFrame] = field(default_factory=dict)
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    sheet_summary: list[dict[str, Any]] = field(default_factory=list)


def _norm(name: object) -> str:
    return re.sub(r"[\s_\-]+", "_", str(name).strip()).lower()


def _suggest(name: str, options: list[str]) -> str:
    match = difflib.get_close_matches(name, options, n=1, cutoff=0.6)
    return f" (did you mean '{match[0]}'?)" if match else ""


def _match_sheets(actual: list[str]) -> tuple[dict[str, str], list[str], list[str]]:
    """Map canonical sheet name -> actual sheet name. Returns (map, missing, notes)."""
    mapping: dict[str, str] = {}
    notes: list[str] = []
    by_norm = {_norm(s): s for s in actual}
    alias_norm = {_norm(k): v for k, v in cfg.SHEET_ALIASES.items()}
    for canonical in cfg.REQUIRED_COLUMNS:
        if canonical in actual:
            mapping[canonical] = canonical
            continue
        hit = by_norm.get(_norm(canonical))
        if hit is None:
            for a_norm, target in alias_norm.items():
                if target == canonical and a_norm in by_norm:
                    hit = by_norm[a_norm]
                    break
        if hit is not None:
            mapping[canonical] = hit
            notes.append(f"Sheet '{hit}' was read as '{canonical}'.")
    missing = [s for s in cfg.REQUIRED_COLUMNS if s not in mapping]
    return mapping, missing, notes


def _standardise_columns(df: pd.DataFrame, sheet: str) -> pd.DataFrame:
    df = df.copy()
    df.columns = [str(c).strip() for c in df.columns]
    wanted = cfg.REQUIRED_COLUMNS.get(sheet, []) + cfg.OPTIONAL_COLUMNS.get(sheet, [])
    rename: dict[str, str] = {}
    aliases = {_norm(k): v for k, v in cfg.COLUMN_ALIASES.get(sheet, {}).items()}
    wanted_norm = {_norm(c): c for c in wanted}
    for col in df.columns:
        if col in wanted:
            continue
        n = _norm(col)
        if n in aliases:
            rename[col] = aliases[n]
        elif n in wanted_norm and wanted_norm[n] not in df.columns:
            rename[col] = wanted_norm[n]
    return df.rename(columns=rename)


def validate_workbook(source, file_name: str | None = None) -> ValidationResult:
    """Validate a workbook (path, file-like object or Streamlit UploadedFile)."""
    name = file_name or getattr(source, "name", None) or str(source)
    res = ValidationResult(ok=False, file_name=str(name))

    if not str(name).lower().endswith((".xlsx", ".xlsm")):
        res.errors.append(
            f"'{name}' is not an Excel .xlsx file. Please upload the Part 1 final workbook "
            "(Banking_Risk_Analysis_Final.xlsx)."
        )
        return res

    try:
        if hasattr(source, "seek"):
            source.seek(0)
        xl = pd.ExcelFile(source, engine="openpyxl")
    except Exception as exc:  # unreadable / corrupt / password protected
        res.errors.append(
            f"The file could not be read as an Excel workbook ({type(exc).__name__}: {exc}). "
            "It may be corrupt, password-protected or not a real .xlsx file."
        )
        return res

    mapping, missing, notes = _match_sheets(xl.sheet_names)
    res.warnings.extend(notes)
    if missing:
        for sheet in missing:
            res.errors.append(
                f"Missing sheet '{sheet}'{_suggest(sheet, xl.sheet_names)}. "
                f"Sheets found: {xl.sheet_names}."
            )
        return res

    for sheet, required in cfg.REQUIRED_COLUMNS.items():
        try:
            raw = xl.parse(mapping[sheet])
        except Exception as exc:
            res.errors.append(f"Sheet '{sheet}' could not be read: {exc}")
            continue
        raw = raw.dropna(how="all")
        if raw.empty:
            res.errors.append(f"Sheet '{sheet}' is empty (no data rows).")
            res.sheet_summary.append({"Sheet": sheet, "Records": 0, "Columns": 0, "Status": "Empty"})
            continue

        df = _standardise_columns(raw, sheet)
        absent = [c for c in required if c not in df.columns]
        if absent:
            hints = "".join(_suggest(c, list(df.columns)) for c in absent[:1])
            res.errors.append(
                f"Sheet '{sheet}' is missing required column(s): {absent}{hints}. "
                f"Columns found: {list(df.columns)}."
            )
            res.sheet_summary.append(
                {"Sheet": sheet, "Records": len(df), "Columns": df.shape[1],
                 "Status": f"Missing {absent}"}
            )
            continue

        issues = []
        for col in required:
            blanks = int(df[col].isna().sum())
            if blanks == len(df):
                res.errors.append(f"Sheet '{sheet}': required column '{col}' is completely blank.")
            elif blanks:
                res.warnings.append(
                    f"Sheet '{sheet}': {blanks} blank value(s) in required column '{col}'. "
                    "These rows are handled safely and counted in the data-quality summary."
                )
                issues.append(f"{col}: {blanks} blank")

        for col in cfg.NUMERIC_COLUMNS:
            if col in df.columns:
                before = df[col].notna().sum()
                df[col] = pd.to_numeric(df[col], errors="coerce")
                bad = int(before - df[col].notna().sum())
                if bad:
                    res.warnings.append(
                        f"Sheet '{sheet}': {bad} non-numeric value(s) in '{col}' were treated as blank."
                    )
                    issues.append(f"{col}: {bad} non-numeric")
        for col in cfg.DATE_COLUMNS:
            if col in df.columns:
                before = df[col].notna().sum()
                df[col] = pd.to_datetime(df[col], errors="coerce")
                bad = int(before - df[col].notna().sum())
                if bad:
                    res.warnings.append(
                        f"Sheet '{sheet}': {bad} unreadable date(s) in '{col}' were treated as blank."
                    )
                    issues.append(f"{col}: {bad} bad dates")

        res.data[sheet] = df.reset_index(drop=True)
        res.sheet_summary.append(
            {"Sheet": sheet, "Records": len(df), "Columns": df.shape[1],
             "Status": "OK" if not issues else "OK with warnings"}
        )

    res.ok = not res.errors
    if not res.ok:
        res.data = {}
    return res


def load_and_validate_workbook(source, file_name: str | None = None) -> dict[str, pd.DataFrame]:
    """Spec-style helper: returns the data dict or raises WorkbookValidationError."""
    res = validate_workbook(source, file_name)
    if not res.ok:
        raise WorkbookValidationError(res.errors)
    return res.data
