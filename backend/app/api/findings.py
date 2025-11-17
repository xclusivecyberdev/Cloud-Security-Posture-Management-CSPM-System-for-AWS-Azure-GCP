"""
Findings API endpoints
"""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List
from pydantic import BaseModel
from datetime import datetime

from app.core.database import get_db
from app.models.database import Finding, FindingStatus, SeverityLevel

router = APIRouter()


# Pydantic models
class FindingResponse(BaseModel):
    id: str
    scan_id: str
    rule_id: str
    resource_id: str
    severity: SeverityLevel
    status: FindingStatus
    title: str
    description: str | None
    risk_score: float | None
    evidence: dict
    remediation_steps: dict | None
    first_detected_at: datetime
    last_detected_at: datetime

    class Config:
        from_attributes = True


@router.get("/", response_model=List[FindingResponse])
async def list_findings(
    skip: int = 0,
    limit: int = 100,
    severity: SeverityLevel | None = None,
    status_filter: FindingStatus | None = None,
    scan_id: str | None = None,
    db: Session = Depends(get_db),
):
    """List all findings"""
    query = db.query(Finding)

    if severity:
        query = query.filter(Finding.severity == severity)

    if status_filter:
        query = query.filter(Finding.status == status_filter)

    if scan_id:
        query = query.filter(Finding.scan_id == scan_id)

    findings = (
        query.order_by(Finding.risk_score.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )
    return findings


@router.get("/{finding_id}", response_model=FindingResponse)
async def get_finding(
    finding_id: str,
    db: Session = Depends(get_db),
):
    """Get a specific finding"""
    finding = db.query(Finding).filter(Finding.id == finding_id).first()

    if not finding:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Finding not found",
        )

    return finding


@router.patch("/{finding_id}/status")
async def update_finding_status(
    finding_id: str,
    status: FindingStatus,
    db: Session = Depends(get_db),
):
    """Update finding status"""
    finding = db.query(Finding).filter(Finding.id == finding_id).first()

    if not finding:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Finding not found",
        )

    finding.status = status

    if status == FindingStatus.RESOLVED:
        finding.resolved_at = datetime.utcnow()

    db.commit()

    return {"message": "Finding status updated", "status": status}
