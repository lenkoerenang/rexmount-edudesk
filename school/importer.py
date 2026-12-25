"""Import learners from a CSV or Excel (.xlsx) file.

Expected columns (header row, any order, case-insensitive):
    student_number, first_name, last_name, class, gender, guardian_name, guardian_phone

`class` is written like "Grade 3A" or "Grade 3" (grade name + optional stream).
Grades and classes that don't exist yet are created. Existing learners (same
student_number) are updated.
"""

import csv
import io
import re

from django.db import transaction

from .models import ClassRoom, Grade, Student

REQUIRED = ["student_number", "first_name", "last_name", "class"]
OPTIONAL = ["gender", "guardian_name", "guardian_phone", "guardian_email"]


def _rows_from_upload(uploaded):
    name = uploaded.name.lower()
    if name.endswith(".xlsx"):
        from openpyxl import load_workbook

        wb = load_workbook(uploaded, read_only=True, data_only=True)
        ws = wb.active
        rows = list(ws.iter_rows(values_only=True))
        if not rows:
            return []
        header = [str(h or "").strip().lower() for h in rows[0]]
        return [
            {header[i]: ("" if v is None else str(v).strip()) for i, v in enumerate(r) if i < len(header)}
            for r in rows[1:]
            if any(v not in (None, "") for v in r)
        ]
    text = uploaded.read().decode("utf-8-sig")
    reader = csv.DictReader(io.StringIO(text))
    return [
        {(k or "").strip().lower(): (v or "").strip() for k, v in row.items()}
        for row in reader
        if any((v or "").strip() for v in row.values())
    ]


def _classroom_for(label):
    label = " ".join(label.split())
    m = re.match(r"^(.*?\d+)\s*([A-Za-z]?)$", label)
    if m:
        grade_name, stream = m.group(1).strip(), m.group(2).upper()
    else:
        grade_name, stream = label, ""
    digits = re.findall(r"\d+", grade_name)
    grade, _ = Grade.objects.get_or_create(
        name=grade_name, defaults={"order": int(digits[0]) if digits else 0}
    )
    classroom, _ = ClassRoom.objects.get_or_create(grade=grade, stream=stream)
    return classroom


def import_students(uploaded):
    """Returns (created, updated, errors) where errors is a list of 'Row N: message'."""
    try:
        rows = _rows_from_upload(uploaded)
    except Exception as exc:  # unreadable file
        return 0, 0, [f"Could not read the file: {exc}"]
    if not rows:
        return 0, 0, ["The file has no learners in it."]
    missing = [c for c in REQUIRED if c not in rows[0]]
    if missing:
        return 0, 0, [f"Missing column(s): {', '.join(missing)}"]

    created = updated = 0
    errors = []
    with transaction.atomic():
        for n, row in enumerate(rows, start=2):
            empty = [c for c in REQUIRED if not row.get(c)]
            if empty:
                errors.append(f"Row {n}: missing {', '.join(empty)}")
                continue
            gender = (row.get("gender") or "")[:1].upper()
            data = {
                "first_name": row["first_name"],
                "last_name": row["last_name"],
                "classroom": _classroom_for(row["class"]),
                "gender": gender if gender in ("F", "M") else "",
                "guardian_name": row.get("guardian_name", ""),
                "guardian_phone": row.get("guardian_phone", ""),
                "guardian_email": row.get("guardian_email", ""),
            }
            _, was_created = Student.objects.update_or_create(
                student_number=row["student_number"], defaults=data
            )
            if was_created:
                created += 1
            else:
                updated += 1
    return created, updated, errors
