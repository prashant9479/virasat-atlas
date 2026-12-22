from fastapi import APIRouter, Depends, HTTPException, Request, status
from app.core.rate_limit import client_ip, hit, rate_limit
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.schemas.auth import RegisterRequest, LoginRequest, TokenResponse
from app.schemas.user import UserOut
from app.services.auth_service import register_user, login_user, demo_login, demo_enabled

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=UserOut, status_code=status.HTTP_201_CREATED,
             dependencies=[Depends(rate_limit("register", 5, 600))])
async def register(data: RegisterRequest, db: AsyncSession = Depends(get_db)):
    return await register_user(data, db)


@router.get("/demo-status")
async def demo_status():
    """Whether the one-click demo sign-in is on. 404 when it is off, so nothing hints at it."""
    if not demo_enabled():
        raise HTTPException(status_code=404, detail="Not found")
    return {"demo": True}


@router.post("/demo-login", response_model=TokenResponse, dependencies=[Depends(rate_limit("demo-login", 60, 60))])
async def demo_login_route(db: AsyncSession = Depends(get_db)):
    return await demo_login(db)


# Password guessing is limited per account (5 a minute from one address), so people sharing a Wi-Fi network never
# block each other; a looser limit per address stops one machine trying many accounts.
@router.post("/login", response_model=TokenResponse, dependencies=[Depends(rate_limit("login", 60, 60))])
async def login(data: LoginRequest, request: Request, db: AsyncSession = Depends(get_db)):
    hit("login-account", f"{client_ip(request)}|{str(data.email).lower()}", 5, 60)
    return await login_user(data, db)
