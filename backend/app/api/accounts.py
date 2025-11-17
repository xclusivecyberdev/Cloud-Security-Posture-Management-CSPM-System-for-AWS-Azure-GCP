"""
Cloud Accounts API endpoints
"""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List
from pydantic import BaseModel
from datetime import datetime

from app.core.database import get_db
from app.models.database import CloudAccount, CloudProvider

router = APIRouter()


# Pydantic models
class CloudAccountCreate(BaseModel):
    name: str
    provider: CloudProvider
    account_id: str
    credentials: dict
    regions: List[str] = []
    tags: dict = {}


class CloudAccountResponse(BaseModel):
    id: str
    name: str
    provider: CloudProvider
    account_id: str
    regions: List[str]
    tags: dict
    is_active: bool
    last_scan_at: datetime | None
    created_at: datetime

    class Config:
        from_attributes = True


@router.get("/", response_model=List[CloudAccountResponse])
async def list_accounts(
    skip: int = 0,
    limit: int = 100,
    provider: CloudProvider | None = None,
    db: Session = Depends(get_db),
):
    """List all cloud accounts"""
    query = db.query(CloudAccount)

    if provider:
        query = query.filter(CloudAccount.provider == provider)

    accounts = query.offset(skip).limit(limit).all()
    return accounts


@router.post("/", response_model=CloudAccountResponse, status_code=status.HTTP_201_CREATED)
async def create_account(
    account: CloudAccountCreate,
    db: Session = Depends(get_db),
):
    """Create a new cloud account"""
    # Check if account already exists
    existing = (
        db.query(CloudAccount)
        .filter(
            CloudAccount.provider == account.provider,
            CloudAccount.account_id == account.account_id,
        )
        .first()
    )

    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Account already exists",
        )

    # Create new account
    db_account = CloudAccount(
        name=account.name,
        provider=account.provider,
        account_id=account.account_id,
        credentials=account.credentials,  # Should be encrypted in production
        regions=account.regions,
        tags=account.tags,
        organization_id="default",  # TODO: Get from auth context
    )

    db.add(db_account)
    db.commit()
    db.refresh(db_account)

    return db_account


@router.get("/{account_id}", response_model=CloudAccountResponse)
async def get_account(
    account_id: str,
    db: Session = Depends(get_db),
):
    """Get a specific cloud account"""
    account = db.query(CloudAccount).filter(CloudAccount.id == account_id).first()

    if not account:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Account not found",
        )

    return account


@router.delete("/{account_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_account(
    account_id: str,
    db: Session = Depends(get_db),
):
    """Delete a cloud account"""
    account = db.query(CloudAccount).filter(CloudAccount.id == account_id).first()

    if not account:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Account not found",
        )

    db.delete(account)
    db.commit()

    return None
