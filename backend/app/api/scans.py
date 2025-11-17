"""
Scans API endpoints
"""
from fastapi import APIRouter, Depends, HTTPException, status, BackgroundTasks
from sqlalchemy.orm import Session
from typing import List
from pydantic import BaseModel
from datetime import datetime

from app.core.database import get_db
from app.models.database import Scan, ScanStatus
from app.services.scanner import ScannerService

router = APIRouter()


# Pydantic models
class ScanCreate(BaseModel):
    account_id: str


class ScanResponse(BaseModel):
    id: str
    account_id: str
    status: ScanStatus
    started_at: datetime | None
    completed_at: datetime | None
    duration_seconds: int | None
    resources_scanned: int
    findings_count: int
    error_message: str | None

    class Config:
        from_attributes = True


@router.get("/", response_model=List[ScanResponse])
async def list_scans(
    skip: int = 0,
    limit: int = 100,
    account_id: str | None = None,
    status_filter: ScanStatus | None = None,
    db: Session = Depends(get_db),
):
    """List all scans"""
    query = db.query(Scan)

    if account_id:
        query = query.filter(Scan.account_id == account_id)

    if status_filter:
        query = query.filter(Scan.status == status_filter)

    scans = query.order_by(Scan.created_at.desc()).offset(skip).limit(limit).all()
    return scans


@router.post("/", response_model=dict, status_code=status.HTTP_202_ACCEPTED)
async def create_scan(
    scan: ScanCreate,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
):
    """Initiate a new scan for a cloud account"""
    scanner = ScannerService(db)

    # Start scan in background
    async def run_scan():
        await scanner.scan_account(scan.account_id)

    background_tasks.add_task(run_scan)

    return {
        "message": "Scan initiated",
        "account_id": scan.account_id,
        "status": "pending",
    }


@router.get("/{scan_id}", response_model=ScanResponse)
async def get_scan(
    scan_id: str,
    db: Session = Depends(get_db),
):
    """Get a specific scan"""
    scan = db.query(Scan).filter(Scan.id == scan_id).first()

    if not scan:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Scan not found",
        )

    return scan
