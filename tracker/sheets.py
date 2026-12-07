"""Google Sheets logging, sorting, deduplication, and status dropdowns."""

from datetime import date
import json
import os
from typing import Any

import gspread
from gspread.utils import ValidationConditionType, rowcol_to_a1

from tracker.config import AppConfig
from tracker.models import Internship

SHEET_HEADERS = [
    "Date Added",
    "Priority",
    "Title",
    "Company",
    "Location",
    "Term",
    "Link",
    "Status",
]


def get_gspread_client(credentials_file: str) -> gspread.Client | None:
    """Authenticate via GOOGLE_CREDENTIALS_JSON env var (CI) or credentials.json."""
    creds_json = os.getenv("GOOGLE_CREDENTIALS_JSON", "").strip()
    if creds_json:
        return gspread.service_account_from_dict(json.loads(creds_json))

    if os.path.exists(credentials_file):
        return gspread.service_account(filename=credentials_file)

    return None


def get_tracker_worksheet(config: AppConfig) -> gspread.Worksheet | None:
    """Open the configured Google Sheet and ensure the header row exists."""
    try:
        client = get_gspread_client(config.credentials_file)
        if client is None:
            print(
                f"\n[Info] Neither GOOGLE_CREDENTIALS_JSON nor '{config.credentials_file}' "
                "was found. Skipping Google Sheets logging."
            )
            return None

        worksheet = client.open(config.sheet_name).sheet1
        first_row = worksheet.row_values(1)
        if not first_row:
            worksheet.append_row(SHEET_HEADERS, value_input_option="USER_ENTERED")
        elif "Link" not in first_row and "Title" not in first_row:
            worksheet.insert_row(SHEET_HEADERS, index=1, value_input_option="USER_ENTERED")
        return worksheet
    except gspread.SpreadsheetNotFound:
        print(
            f"\n[Warning] Google Sheet '{config.sheet_name}' was not found. "
            "Make sure it exists and is shared with the service account email in "
            f"{config.credentials_file}."
        )
    except Exception as error:
        print(f"\n[Warning] Could not open Google Sheet '{config.sheet_name}': {error}")

    return None


def sort_sheet_by_priority(
    worksheet: gspread.Worksheet,
    sheet_name: str,
    priority_col_index: int,
    date_col_index: int,
    total_rows: int,
    total_cols: int,
) -> None:
    """Sort all data rows by Priority ascending, newest Date Added first."""
    if total_rows < 2:
        return

    end_cell = rowcol_to_a1(total_rows, max(total_cols, worksheet.col_count))
    sort_range = f"A2:{end_cell}"

    try:
        worksheet.sort(
            (priority_col_index + 1, "asc"),
            (date_col_index + 1, "des"),
            range=sort_range,
        )
    except Exception as error:
        print(f"\n[Warning] Could not sort '{sheet_name}' by priority: {error}")


def apply_status_dropdown(
    worksheet: gspread.Worksheet,
    status_col_index: int,
    total_rows: int,
    status_options: list[str],
) -> None:
    """Add a Google Sheets dropdown menu on the Status column for all data rows."""
    if total_rows < 2:
        return

    start_cell = rowcol_to_a1(2, status_col_index + 1)
    end_cell = rowcol_to_a1(total_rows, status_col_index + 1)
    dropdown_range = f"{start_cell}:{end_cell}"

    try:
        worksheet.add_validation(
            dropdown_range,
            ValidationConditionType.one_of_list,
            status_options,
            showCustomUi=True,
            strict=True,
        )
    except Exception as error:
        print(f"\n[Warning] Could not apply Status dropdown ({dropdown_range}): {error}")


def log_new_internships_to_sheet(
    internships: list[Internship],
    config: AppConfig,
) -> list[Internship]:
    """Append unseen internships to Google Sheets and return only the new ones."""
    if not internships:
        return []

    worksheet = get_tracker_worksheet(config)
    if worksheet is None:
        return internships

    existing_rows = worksheet.get_all_values()
    has_header = bool(existing_rows and ("Link" in existing_rows[0] or "Title" in existing_rows[0]))
    headers = existing_rows[0] if has_header else SHEET_HEADERS
    data_rows = existing_rows[1:] if has_header else existing_rows

    date_col = headers.index("Date Added") if "Date Added" in headers else 0
    priority_col = headers.index("Priority") if "Priority" in headers else 1
    title_col = headers.index("Title") if "Title" in headers else 2
    company_col = headers.index("Company") if "Company" in headers else 3
    link_col = headers.index("Link") if "Link" in headers else 6
    status_col = headers.index("Status") if "Status" in headers else 7

    seen_links: set[str] = set()
    seen_roles: set[tuple[str, str]] = set()
    for row in data_rows:
        if len(row) > link_col and row[link_col].strip():
            seen_links.add(row[link_col].strip())
        if len(row) > max(title_col, company_col):
            role_key = (row[title_col].strip().lower(), row[company_col].strip().lower())
            if all(role_key):
                seen_roles.add(role_key)

    today = date.today().isoformat()
    default_status = config.status_options[0] if config.status_options else "not started"
    new_jobs: list[Internship] = []
    rows_to_add: list[list[Any]] = []

    for job in internships:
        role_key = (job.title.lower(), job.company.lower())
        if job.link in seen_links or role_key in seen_roles:
            continue

        seen_links.add(job.link)
        seen_roles.add(role_key)
        new_jobs.append(job)

        rows_to_add.append([
            today,
            job.priority_label,
            job.title,
            job.company,
            job.location,
            job.term_display(),
            job.link,
            default_status,
        ])

    if rows_to_add:
        try:
            worksheet.append_rows(rows_to_add, value_input_option="USER_ENTERED")
            print(f"\nLogged {len(rows_to_add)} new internship(s) to '{config.sheet_name}'.")
        except Exception as error:
            print(f"\n[Warning] Failed to write rows to '{config.sheet_name}': {error}")
            return internships
    else:
        print(f"\nNo new internships to add to '{config.sheet_name}' (all already logged).")

    total_rows = max(len(existing_rows), 1) + len(rows_to_add)
    sort_sheet_by_priority(
        worksheet,
        config.sheet_name,
        priority_col,
        date_col,
        total_rows,
        len(headers),
    )
    apply_status_dropdown(worksheet, status_col, total_rows, config.status_options)

    return new_jobs
