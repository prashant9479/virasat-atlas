from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import func, select
from fastapi import HTTPException, status

from app.core.config import settings
from app.models.user import User
from app.schemas.auth import RegisterRequest, LoginRequest, TokenResponse
from app.schemas.user import UserOut
from app.core.security import hash_password, verify_password, create_access_token, create_refresh_token
from app.utils.logger import get_logger

logger = get_logger(__name__)


async def register_user(data: RegisterRequest, db: AsyncSession) -> UserOut:
    email = str(data.email).strip().lower()        # one account per address, whatever capitals are typed
    result = await db.execute(select(User).where(func.lower(User.email) == email))
    if result.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="Email already registered")

    user = User(
        name=data.name,
        email=email,
        hashed_password=hash_password(data.password),
        phone=data.phone,
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)
    logger.info(f"user_registered email={data.email}")
    return UserOut.model_validate(user)


def demo_enabled() -> bool:
    return bool(settings.DEMO_MODE and settings.DEMO_RESEARCHER_PASSWORD.get_secret_value())


async def demo_login(db: AsyncSession) -> TokenResponse:
    """Sign in the demo researcher named in the environment, creating it (or fixing its password) on first use."""
    if not demo_enabled():
        raise HTTPException(status_code=404, detail="Not found")
    email = settings.DEMO_RESEARCHER_EMAIL
    password = settings.DEMO_RESEARCHER_PASSWORD.get_secret_value()
    user = (await db.execute(select(User).where(User.email == email))).scalar_one_or_none()
    if user is None:
        user = User(name="Demo Researcher", email=email, hashed_password=hash_password(password), role="researcher")
        db.add(user)
    else:
        if not verify_password(password, user.hashed_password):
            user.hashed_password = hash_password(password)
        if user.role not in ("researcher", "admin"):
            user.role = "researcher"
    await db.commit()
    await db.refresh(user)
    logger.info("demo_login")
    return TokenResponse(access_token=create_access_token(str(user.id), user.email),
                         refresh_token=create_refresh_token(str(user.id)))


async def login_user(data: LoginRequest, db: AsyncSession) -> TokenResponse:
    # Phones capitalise the first letter of an email: sign-in ignores capitals and stray spaces.
    result = await db.execute(select(User).where(func.lower(User.email) == str(data.email).strip().lower()))
    user = result.scalar_one_or_none()

    if not user or not verify_password(data.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Invalid credentials")

    access_token = create_access_token(str(user.id), user.email)
    refresh_token = create_refresh_token(str(user.id))
    logger.info(f"user_login email={data.email}")
    return TokenResponse(access_token=access_token, refresh_token=refresh_token)
