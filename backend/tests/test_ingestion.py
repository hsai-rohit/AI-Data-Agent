import io
import sqlite3

import pandas as pd
import pytest
from openpyxl import Workbook

from backend.app.errors import AgentError
from backend.app.ingestion import clean_frame, ingest_dataset, unique_identifiers


def test_column_names_are_stable_and_unique():
    assert unique_identifiers(["Name", "Name", "Name_2", "", "Unnamed: 4"]) == [
        "name", "name_2", "name_2_2", "column_4", "column_5"
    ]


def test_cleaning_keeps_leading_zero_identifiers_and_numeric_values():
    frame = pd.DataFrame({"code": ["00123", "00456"], "age": ["25", "31"], "blank": ["", ""]})
    cleaned, _ = clean_frame(frame, csv_input=True)
    assert cleaned["code"].tolist() == ["00123", "00456"]
    assert cleaned["age"].tolist() == [25, 31]
    assert cleaned["blank"].isna().all()


def test_csv_ingestion_creates_schema_and_keeps_original_duplicate_labels(test_settings, test_catalog):
    content = b"code,age,code,,\n00123,25,A,,\n00456,31,B,,\n"
    metadata = ingest_dataset("sales.csv", content, test_settings, test_catalog)
    assert metadata["format"] == "csv"
    assert metadata["sheets"][0]["rows"] == 2
    columns = metadata["sheets"][0]["columns"]
    assert [column["original_name"] for column in columns] == ["code", "age", "code", "", ""]
    assert [column["name"] for column in columns] == ["code", "age", "code_2", "column_4", "column_5"]
    db_path = test_catalog.database_path(metadata["dataset_id"])
    import sqlite3
    with sqlite3.connect(db_path) as connection:
        rows = connection.execute("SELECT code, age, code_2 FROM sheet_1_sales ORDER BY age").fetchall()
    assert rows == [("00123", 25, "A"), ("00456", 31, "B")]


def test_rejects_unsupported_format_without_dataset(test_settings, test_catalog):
    with pytest.raises(AgentError) as caught:
        ingest_dataset("payload.xlsm", b"not a workbook", test_settings, test_catalog)
    assert caught.value.status_code == 415
    assert test_catalog.list() == []


def test_rejects_invalid_xlsx(test_settings, test_catalog):
    with pytest.raises(AgentError) as caught:
        ingest_dataset("bad.xlsx", b"not zip data", test_settings, test_catalog)
    assert caught.value.status_code == 400
    assert test_catalog.list() == []


def test_multisheet_excel_ingestion(test_settings, test_catalog):
    stream = io.BytesIO()
    with pd.ExcelWriter(stream, engine="openpyxl") as writer:
        pd.DataFrame({"age": [24, 32]}).to_excel(writer, sheet_name="People", index=False)
        pd.DataFrame({"price": [4.5]}).to_excel(writer, sheet_name="Products", index=False)
    metadata = ingest_dataset("multi.xlsx", stream.getvalue(), test_settings, test_catalog)
    assert [sheet["original_name"] for sheet in metadata["sheets"]] == ["People", "Products"]
    assert [sheet["rows"] for sheet in metadata["sheets"]] == [2, 1]


def test_excel_zero_padded_number_format_is_preserved(test_settings, test_catalog):
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Identifiers"
    sheet.append(["postal_code"])
    cell = sheet.cell(row=2, column=1, value=123)
    cell.number_format = "00000"
    stream = io.BytesIO()
    workbook.save(stream)
    metadata = ingest_dataset("codes.xlsx", stream.getvalue(), test_settings, test_catalog)
    with sqlite3.connect(test_catalog.database_path(metadata["dataset_id"])) as connection:
        row = connection.execute("SELECT postal_code FROM sheet_1_identifiers").fetchone()
    assert row == ("00123",)
