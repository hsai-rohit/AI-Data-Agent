from __future__ import annotations

import csv
import io
import re
import sqlite3
import tempfile
import uuid
import zipfile
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd
from sqlalchemy import create_engine

from .catalog import DatasetCatalog, catalog
from .config import Settings, settings
from .errors import AgentError

SAFE_NAME = re.compile(r"\W+", flags=re.UNICODE)
NUMBER = re.compile(r"^[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?$")
DATE_LIKE = re.compile(r"^(?:\d{4}[-/]\d{1,2}[-/]\d{1,2}|\d{1,2}[-/]\d{1,2}[-/]\d{2,4})")


def safe_identifier(value: Any, fallback: str) -> str:
    name = SAFE_NAME.sub("_", str(value).strip()).strip("_").lower()
    if not name or name[0].isdigit():
        name = f"{fallback}_{name}" if name else fallback
    return name[:60]


def unique_identifiers(labels: list[Any]) -> list[str]:
    used: set[str] = set()
    names: list[str] = []
    for index, label in enumerate(labels, start=1):
        text = "" if label is None else str(label).strip()
        base = safe_identifier(text if text and not text.lower().startswith("unnamed") else "", f"column_{index}")
        candidate = base
        count = 1
        while candidate in used:
            count += 1
            candidate = f"{base}_{count}"
        used.add(candidate)
        names.append(candidate)
    return names


def clean_frame(frame: pd.DataFrame, csv_input: bool = False) -> tuple[pd.DataFrame, list[dict[str, str]]]:
    """Normalize identifiers while preserving source values and leading-zero strings."""
    data = frame.copy()
    data.columns = unique_identifiers(["" if column is None else str(column) for column in data.columns])
    warnings: list[dict[str, str]] = []
    for column in data.columns:
        series = data[column]
        # Blank strings are nulls; literal strings such as "None" and "nan" remain strings.
        if series.dtype == object or pd.api.types.is_string_dtype(series):
            series = series.map(lambda value: value.strip() if isinstance(value, str) else value)
            series = series.map(lambda value: None if value == "" else value)
        non_null = [value for value in series.tolist() if value is not None and not pd.isna(value)]
        if non_null and all(isinstance(value, str) for value in non_null):
            tokens = [str(value) for value in non_null]
            has_leading_zero = any(re.fullmatch(r"[+-]?0\d+", token) for token in tokens)
            if not has_leading_zero and all(NUMBER.fullmatch(token) for token in tokens):
                try:
                    numeric = pd.to_numeric(series, errors="raise")
                    series = numeric
                except (ValueError, TypeError):
                    pass
            elif csv_input and any(DATE_LIKE.match(token) for token in tokens):
                warnings.append({"column": column, "message": "Text values retained; automatic date conversion is disabled."})
        data[column] = series
    return data, warnings


def _read_csv(content: bytes, config: Settings) -> pd.DataFrame:
    try:
        # UTF-8 with optional BOM; keep tokens as text so identifiers like 00123 survive.
        text = content.decode("utf-8-sig")
        if not text.strip():
            raise ValueError("The CSV file is empty")
        reader = csv.reader(io.StringIO(text), strict=True)
        headers = next(reader)
        if not headers:
            raise ValueError("The CSV file has no header")
        if len(headers) > config.max_columns:
            raise ValueError(f"CSV exceeds the maximum of {config.max_columns} columns")
        for row_count, row in enumerate(reader, start=1):
            if row_count > config.max_rows:
                raise ValueError(f"CSV exceeds the maximum of {config.max_rows} rows")
            if len(row) > config.max_columns or row_count * max(len(headers), len(row)) > config.max_cells:
                raise ValueError("CSV exceeds configured column or cell limits")
        # Integer placeholders prevent pandas from silently renaming duplicate source labels.
        frame = pd.read_csv(io.StringIO(text), header=0, names=list(range(len(headers))), dtype=str, keep_default_na=False)
        frame.columns = headers
        return frame
    except UnicodeDecodeError as exc:
        raise ValueError("CSV must be UTF-8 encoded") from exc
    except csv.Error as exc:
        raise ValueError("CSV contains malformed quoting or row structure") from exc
    except StopIteration as exc:
        raise ValueError("The CSV file has no header or data") from exc
    except pd.errors.EmptyDataError as exc:
        raise ValueError("The CSV file has no header or data") from exc


def _read_xlsx(content: bytes, config: Settings) -> dict[str, pd.DataFrame]:
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            names = archive.namelist()
            if "xl/workbook.xml" not in names or len(names) > 10_000:
                raise ValueError("File is not a supported Excel workbook")
            expanded_size = sum(info.file_size for info in archive.infolist())
            if expanded_size > config.max_upload_bytes * 20:
                raise ValueError("Excel archive expands beyond the configured safety limit")
        from openpyxl import load_workbook

        workbook = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
        try:
            if len(workbook.sheetnames) > config.max_sheets:
                raise ValueError(f"Workbook exceeds the maximum of {config.max_sheets} sheets")
            frames: dict[str, pd.DataFrame] = {}
            for worksheet in workbook.worksheets:
                if ((worksheet.max_row is not None and worksheet.max_row > config.max_rows + 1)
                        or (worksheet.max_column is not None and worksheet.max_column > config.max_columns)):
                    raise ValueError("Sheet exceeds configured row or column limits")
                if worksheet.max_row and worksheet.max_column and worksheet.max_row * worksheet.max_column > config.max_cells + config.max_columns:
                    raise ValueError("Sheet exceeds configured cell limit")
                rows = worksheet.iter_rows()
                headers = [cell.value for cell in next(rows, ())]
                records = []
                for row_number, cells in enumerate(rows, start=1):
                    if row_number > config.max_rows:
                        raise ValueError(f"Sheet exceeds the maximum of {config.max_rows} rows")
                    values = []
                    for cell in cells:
                        value = cell.value
                        fmt = cell.number_format or ""
                        if (isinstance(value, (int, float)) and not isinstance(value, bool)
                                and float(value).is_integer() and re.fullmatch(r"0+", fmt)):
                            value = f"{int(value):0{len(fmt)}d}"
                        values.append(value)
                    if any(value is not None for value in values):
                        records.append(values)
                    if len(records) * max(len(headers), 1) > config.max_cells:
                        raise ValueError("Sheet exceeds configured cell limit")
                frames[worksheet.title] = pd.DataFrame(records, columns=headers)
            return frames
        finally:
            workbook.close()
    except (zipfile.BadZipFile, KeyError, OSError, ValueError, ImportError) as exc:
        if isinstance(exc, ValueError) and str(exc).startswith(("File is not", "Excel archive", "Workbook exceeds", "Sheet exceeds")):
            raise
        raise ValueError("Unable to read Excel workbook") from exc
    except Exception as exc:
        raise ValueError("Unable to read Excel workbook") from exc


def ingest_dataset(
    filename: str,
    content: bytes,
    config: Settings = settings,
    dataset_catalog: DatasetCatalog = catalog,
) -> dict[str, Any]:
    extension = Path(filename).suffix.lower()
    if extension == ".csv":
        try:
            sheets = {Path(filename).stem or "data": _read_csv(content, config)}
        except (ValueError, pd.errors.ParserError) as exc:
            raise AgentError(400, "invalid_file", str(exc)) from exc
        is_csv = True
    elif extension == ".xlsx":
        try:
            sheets = _read_xlsx(content, config)
        except ValueError as exc:
            raise AgentError(400, "invalid_file", str(exc)) from exc
        is_csv = False
    else:
        raise AgentError(415, "unsupported_file_type", "Upload a UTF-8 CSV or .xlsx workbook.")

    if len(dataset_catalog.list()) >= config.max_datasets:
        raise AgentError(409, "dataset_limit_reached", "Delete a dataset before uploading another one.")

    dataset_id = str(uuid.uuid4())
    final_path = dataset_catalog.database_path(dataset_id)
    temp_path: Path | None = None
    sheet_metadata: list[dict[str, Any]] = []
    config.datasets_dir.mkdir(parents=True, exist_ok=True)
    try:
        with tempfile.NamedTemporaryFile(prefix="ingest-", suffix=".sqlite3", dir=config.datasets_dir, delete=False) as temp:
            temp_path = Path(temp.name)
        engine = create_engine(f"sqlite:///{temp_path.as_posix()}")
        try:
            for index, (sheet_name, source_frame) in enumerate(sheets.items(), start=1):
                if index > config.max_sheets:
                    raise AgentError(400, "sheet_limit_exceeded", f"Workbook exceeds {config.max_sheets} sheets.")
                if source_frame.empty:
                    continue
                if len(source_frame) > config.max_rows or len(source_frame.columns) > config.max_columns:
                    raise AgentError(413, "dataset_limit_exceeded", "Sheet exceeds configured row or column limits.")
                if len(source_frame) * max(len(source_frame.columns), 1) > config.max_cells:
                    raise AgentError(413, "dataset_limit_exceeded", "Sheet exceeds the configured cell limit.")
                frame, warnings = clean_frame(source_frame, csv_input=is_csv)
                table_name = f"sheet_{index}_{safe_identifier(sheet_name, f'sheet_{index}')[:40]}"
                frame.to_sql(table_name, engine, if_exists="fail", index=False, chunksize=1000)
                # Schema-only response: do not disclose cell samples by default.
                type_map = {column: str(frame[column].dtype) for column in frame.columns}
                sheet_metadata.append({
                    "original_name": str(sheet_name),
                    "table_name": table_name,
                    "columns": [
                        {"name": str(column), "original_name": original, "type": type_map[str(column)]}
                        for column, original in zip(frame.columns, source_frame.columns)
                    ],
                    "rows": int(len(frame)),
                    "warnings": warnings,
                })
            with closing(sqlite3.connect(temp_path)) as connection, connection:
                connection.execute("PRAGMA journal_mode=DELETE")
                connection.execute("PRAGMA optimize")
                result = connection.execute("PRAGMA integrity_check").fetchone()
                if not result or result[0] != "ok":
                    raise RuntimeError("Dataset database integrity check failed")
        finally:
            engine.dispose()
        if not sheet_metadata:
            raise AgentError(400, "empty_dataset", "The uploaded file does not contain a non-empty table.")
        if dataset_catalog.storage_usage_bytes() + temp_path.stat().st_size > config.max_storage_bytes:
            raise AgentError(413, "storage_limit_exceeded", "Dataset storage is at the configured capacity.")
        temp_path.replace(final_path)
        metadata = {
            "dataset_id": dataset_id,
            "filename": Path(filename).name[:200],
            "format": extension[1:],
            "created_at": datetime.now(timezone.utc).isoformat(),
            "sheets": sheet_metadata,
        }
        try:
            dataset_catalog.add(metadata)
        except Exception:
            final_path.unlink(missing_ok=True)
            raise
        return metadata
    except AgentError:
        raise
    except Exception as exc:
        raise AgentError(500, "ingestion_failed", "Dataset could not be processed; no dataset was added.") from exc
    finally:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)
