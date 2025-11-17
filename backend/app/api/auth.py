"""
Authentication API endpoints (simplified version)
"""
from fastapi import APIRouter

router = APIRouter()


@router.post("/login")
async def login():
    """Login endpoint (to be implemented with proper auth)"""
    return {"message": "Authentication to be implemented"}


@router.post("/logout")
async def logout():
    """Logout endpoint"""
    return {"message": "Logged out successfully"}
