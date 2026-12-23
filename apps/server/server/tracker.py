"""Content tracker workbook (videos/content_tracker.xlsx) with Excel
formula-injection neutralisation on every written value."""
from __future__ import annotations

from pathlib import Path

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from . import config
from .db import utcnow_iso
from .security import sanitize_excel_value

TRACKER_NAME = "content_tracker.xlsx"
SHEET_TITLE = "Content Tracker"
HEADERS = [
    "Logged At (UTC)",
    "Video Skill",
    "Project Title",
    "SEO Title",
    "Caption",
    "Description",
    "Tags",
    "Thumbnail Headline",
    "Language",
    "Version",
    "Video File",
    "Thumbnail File",
]
_COL_WIDTHS = [22, 26, 34, 44, 50, 60, 36, 30, 12, 10, 48, 48]


def tracker_path() -> Path:
    return config.videos_dir() / TRACKER_NAME


def _style_header(ws) -> None:
    fill = PatternFill("solid", fgColor="DC2626")
    font = Font(color="FFFFFF", bold=True, size=11)
    thin = Side(style="thin", color="E4DED3")
    border = Border(bottom=thin, top=thin, left=thin, right=thin)
    for col, title in enumerate(HEADERS, start=1):
        cell = ws.cell(row=1, column=col, value=title)
        cell.fill = fill
        cell.font = font
        cell.alignment = Alignment(vertical="center", horizontal="left")
        cell.border = border
        ws.column_dimensions[get_column_letter(col)].width = _COL_WIDTHS[col - 1]
    ws.row_dimensions[1].height = 24
    ws.freeze_panes = "A2"


def log_content_row(
    *,
    skill: dict,
    project: dict,
    seo: dict,
    version: int,
    video_rel: str,
    thumb_rel: str,
) -> Path:
    """Append one real package row. All values are sanitised first."""
    path = tracker_path()
    path.parent.mkdir(parents=True, exist_ok=True)

    if path.is_file():
        wb = load_workbook(path)
        ws = wb[SHEET_TITLE] if SHEET_TITLE in wb.sheetnames else wb.active
        # Repair headers if the sheet was replaced/corrupted externally.
        if ws.max_row < 1 or ws.cell(row=1, column=1).value != HEADERS[0]:
            ws.delete_rows(1, ws.max_row)
            for col, title in enumerate(HEADERS, start=1):
                ws.cell(row=1, column=col, value=title)
            _style_header(ws)
    else:
        wb = Workbook()
        ws = wb.active
        ws.title = SHEET_TITLE
        for col, title in enumerate(HEADERS, start=1):
            ws.cell(row=1, column=col, value=title)
        _style_header(ws)

    row = [
        utcnow_iso(),
        skill.get("name") or skill.get("id") or "",
        project.get("title") or "",
        seo.get("seo_title") or "",
        seo.get("caption") or "",
        seo.get("description") or "",
        ", ".join("#" + str(tag) for tag in (seo.get("tags") or [])),
        seo.get("thumbnail_headline") or "",
        project.get("language") or "",
        f"v{version}",
        video_rel,
        thumb_rel,
    ]
    safe_row = [sanitize_excel_value(value) for value in row]
    ws.append(safe_row)
    new_row = ws.max_row
    wrap = Alignment(wrap_text=True, vertical="top")
    for col in range(1, len(HEADERS) + 1):
        ws.cell(row=new_row, column=col).alignment = wrap

    wb.save(path)
    return path
