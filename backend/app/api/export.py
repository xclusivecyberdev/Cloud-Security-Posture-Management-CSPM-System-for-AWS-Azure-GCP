"""
Export API endpoints for findings reports
"""
from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session
from datetime import datetime
import json
import csv
import io

from app.core.database import get_db
from app.models.database import Finding, FindingStatus

router = APIRouter()


@router.get("/findings/json")
async def export_findings_json(
    status_filter: FindingStatus | None = None,
    db: Session = Depends(get_db),
):
    """Export findings as JSON"""
    query = db.query(Finding)

    if status_filter:
        query = query.filter(Finding.status == status_filter)

    findings = query.all()

    data = [
        {
            "id": f.id,
            "title": f.title,
            "severity": f.severity.value,
            "status": f.status.value,
            "risk_score": f.risk_score,
            "first_detected_at": f.first_detected_at.isoformat(),
            "description": f.description,
        }
        for f in findings
    ]

    return Response(
        content=json.dumps(data, indent=2),
        media_type="application/json",
        headers={"Content-Disposition": "attachment; filename=findings.json"},
    )


@router.get("/findings/csv")
async def export_findings_csv(
    status_filter: FindingStatus | None = None,
    db: Session = Depends(get_db),
):
    """Export findings as CSV"""
    query = db.query(Finding)

    if status_filter:
        query = query.filter(Finding.status == status_filter)

    findings = query.all()

    # Create CSV
    output = io.StringIO()
    writer = csv.writer(output)

    # Write header
    writer.writerow([
        "ID",
        "Title",
        "Severity",
        "Status",
        "Risk Score",
        "First Detected",
        "Description",
    ])

    # Write data
    for f in findings:
        writer.writerow([
            f.id,
            f.title,
            f.severity.value,
            f.status.value,
            f.risk_score,
            f.first_detected_at.isoformat(),
            f.description,
        ])

    return Response(
        content=output.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=findings.csv"},
    )
