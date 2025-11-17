"""
Dashboard API endpoints
"""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import func
from datetime import datetime, timedelta

from app.core.database import get_db
from app.models.database import (
    Finding, Scan, CloudAccount, SecurityScore,
    SeverityLevel, FindingStatus
)

router = APIRouter()


@router.get("/overview")
async def get_dashboard_overview(
    organization_id: str | None = None,
    db: Session = Depends(get_db),
):
    """Get dashboard overview with key metrics"""

    # Get total accounts
    accounts_query = db.query(CloudAccount).filter(CloudAccount.is_active == True)
    if organization_id:
        accounts_query = accounts_query.filter(
            CloudAccount.organization_id == organization_id
        )
    total_accounts = accounts_query.count()

    # Get findings by severity
    findings_query = db.query(Finding).filter(Finding.status == FindingStatus.OPEN)

    critical_count = findings_query.filter(
        Finding.severity == SeverityLevel.CRITICAL
    ).count()
    high_count = findings_query.filter(Finding.severity == SeverityLevel.HIGH).count()
    medium_count = findings_query.filter(
        Finding.severity == SeverityLevel.MEDIUM
    ).count()
    low_count = findings_query.filter(Finding.severity == SeverityLevel.LOW).count()

    # Get latest security score
    score_query = db.query(SecurityScore).order_by(
        SecurityScore.calculated_at.desc()
    )
    if organization_id:
        score_query = score_query.filter(
            SecurityScore.organization_id == organization_id
        )
    latest_score = score_query.first()

    # Get recent scans
    recent_scans = (
        db.query(Scan)
        .order_by(Scan.created_at.desc())
        .limit(10)
        .all()
    )

    return {
        "total_accounts": total_accounts,
        "security_score": latest_score.score if latest_score else 0,
        "findings": {
            "critical": critical_count,
            "high": high_count,
            "medium": medium_count,
            "low": low_count,
            "total": critical_count + high_count + medium_count + low_count,
        },
        "recent_scans": [
            {
                "id": scan.id,
                "account_id": scan.account_id,
                "status": scan.status.value,
                "started_at": scan.started_at.isoformat() if scan.started_at else None,
                "findings_count": scan.findings_count,
            }
            for scan in recent_scans
        ],
        "timestamp": datetime.utcnow().isoformat(),
    }


@router.get("/trends")
async def get_security_trends(
    days: int = 30,
    organization_id: str | None = None,
    db: Session = Depends(get_db),
):
    """Get security score trends over time"""
    start_date = datetime.utcnow() - timedelta(days=days)

    query = (
        db.query(SecurityScore)
        .filter(SecurityScore.calculated_at >= start_date)
        .order_by(SecurityScore.calculated_at)
    )

    if organization_id:
        query = query.filter(SecurityScore.organization_id == organization_id)

    scores = query.all()

    return {
        "period_days": days,
        "data_points": [
            {
                "date": score.calculated_at.isoformat(),
                "score": score.score,
                "critical_count": score.critical_count,
                "high_count": score.high_count,
                "medium_count": score.medium_count,
                "low_count": score.low_count,
            }
            for score in scores
        ],
    }


@router.get("/findings-by-service")
async def get_findings_by_service(
    db: Session = Depends(get_db),
):
    """Get findings breakdown by cloud service"""
    from app.models.database import Resource

    findings = (
        db.query(
            Resource.service,
            Resource.provider,
            func.count(Finding.id).label("count"),
        )
        .join(Finding, Finding.resource_id == Resource.id)
        .filter(Finding.status == FindingStatus.OPEN)
        .group_by(Resource.service, Resource.provider)
        .all()
    )

    return {
        "breakdown": [
            {
                "service": service,
                "provider": provider.value,
                "count": count,
            }
            for service, provider, count in findings
        ]
    }
