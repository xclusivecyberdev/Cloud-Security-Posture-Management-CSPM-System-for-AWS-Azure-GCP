"""
Rules API endpoints
"""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from typing import List
from pydantic import BaseModel

from app.core.database import get_db
from app.models.database import Rule, CloudProvider, SeverityLevel

router = APIRouter()


class RuleResponse(BaseModel):
    id: str
    rule_id: str
    name: str
    description: str | None
    provider: CloudProvider
    service: str
    resource_type: str
    severity: SeverityLevel
    compliance_frameworks: list
    is_active: bool

    class Config:
        from_attributes = True


@router.get("/", response_model=List[RuleResponse])
async def list_rules(
    provider: CloudProvider | None = None,
    severity: SeverityLevel | None = None,
    db: Session = Depends(get_db),
):
    """List all security rules"""
    query = db.query(Rule)

    if provider:
        query = query.filter(Rule.provider == provider)

    if severity:
        query = query.filter(Rule.severity == severity)

    rules = query.all()
    return rules
