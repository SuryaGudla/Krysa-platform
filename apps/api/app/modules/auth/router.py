from fastapi import APIRouter, Depends, HTTPException, status, Request
from fastapi.responses import RedirectResponse
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import get_db
from app.core.security import create_access_token, decode_token
from app.core.config import settings
from app.modules.auth.schemas import (
    RegisterRequest, LoginRequest, TokenResponse, UserResponse,
    RefreshRequest, UpdateProfileRequest, ChangePasswordRequest,
    OAuthCallbackRequest,
)
from app.modules.auth.service import AuthService

router = APIRouter()
security = HTTPBearer(auto_error=False)


# ─── Dependencies ──────────────────────────────────────────────────────────────

async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: AsyncSession = Depends(get_db),
):
    if not credentials:
        raise HTTPException(status_code=401, detail="Not authenticated")
    payload = decode_token(credentials.credentials)
    if not payload or payload.get("type") != "access":
        raise HTTPException(status_code=401, detail="Invalid or expired token")
    user = await AuthService.get_user_by_id(db, payload["sub"])
    if not user or not user.is_active:
        raise HTTPException(status_code=401, detail="User not found or inactive")
    return user


def require_roles(*roles: str):
    async def checker(credentials: HTTPAuthorizationCredentials = Depends(security), db: AsyncSession = Depends(get_db)):
        user = await get_current_user(credentials, db)
        user_roles = await AuthService.get_user_roles(db, user.id)
        if not any(r in user_roles for r in roles):
            raise HTTPException(status_code=403, detail=f"Requires role: {', '.join(roles)}")
        return user
    return checker


# ─── Auth Endpoints ────────────────────────────────────────────────────────────

@router.post("/register", response_model=UserResponse)
async def register(data: RegisterRequest, db: AsyncSession = Depends(get_db)):
    """Register a new user with email/password."""
    try:
        user = await AuthService.create_user(db, data.email, data.password, data.full_name)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    roles = await AuthService.get_user_roles(db, user.id)
    return UserResponse(
        id=user.id, email=user.email, full_name=user.full_name,
        avatar_url=user.avatar_url, is_active=user.is_active,
        is_verified=user.is_verified, roles=roles,
        created_at=user.created_at.isoformat(),
    )


@router.post("/login", response_model=TokenResponse)
async def login(data: LoginRequest, db: AsyncSession = Depends(get_db)):
    """Login with email/password. Returns access + refresh tokens."""
    user = await AuthService.authenticate(db, data.email, data.password)
    if not user:
        raise HTTPException(status_code=401, detail="Invalid email or password")

    roles = await AuthService.get_user_roles(db, user.id)
    access_token = create_access_token({"sub": user.id, "email": user.email, "roles": roles})
    refresh = await AuthService.create_refresh_token(db, user.id)

    return TokenResponse(access_token=access_token, refresh_token=refresh.token)


@router.post("/logout")
async def logout(data: RefreshRequest, db: AsyncSession = Depends(get_db)):
    """Logout by revoking the refresh token."""
    await AuthService.revoke_refresh_token(db, data.refresh_token)
    return {"message": "Logged out successfully"}


@router.post("/refresh", response_model=TokenResponse)
async def refresh_token(data: RefreshRequest, db: AsyncSession = Depends(get_db)):
    """Get new access token using a valid refresh token."""
    rt = await AuthService.validate_refresh_token(db, data.refresh_token)
    if not rt:
        raise HTTPException(status_code=401, detail="Invalid or expired refresh token")

    user = await AuthService.get_user_by_id(db, rt.user_id)
    if not user or not user.is_active:
        raise HTTPException(status_code=401, detail="User inactive")

    # Revoke old, issue new
    await AuthService.revoke_refresh_token(db, data.refresh_token)
    roles = await AuthService.get_user_roles(db, user.id)
    new_access = create_access_token({"sub": user.id, "email": user.email, "roles": roles})
    new_refresh = await AuthService.create_refresh_token(db, user.id)

    return TokenResponse(access_token=new_access, refresh_token=new_refresh.token)


@router.get("/me", response_model=UserResponse)
async def get_me(user=Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    """Get current authenticated user's profile."""
    roles = await AuthService.get_user_roles(db, user.id)
    return UserResponse(
        id=user.id, email=user.email, full_name=user.full_name,
        avatar_url=user.avatar_url, is_active=user.is_active,
        is_verified=user.is_verified, roles=roles,
        created_at=user.created_at.isoformat(),
    )


@router.put("/me", response_model=UserResponse)
async def update_profile(data: UpdateProfileRequest, user=Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    """Update current user's profile."""
    updated = await AuthService.update_profile(db, user.id, data.full_name, data.avatar_url)
    roles = await AuthService.get_user_roles(db, updated.id)
    return UserResponse(
        id=updated.id, email=updated.email, full_name=updated.full_name,
        avatar_url=updated.avatar_url, is_active=updated.is_active,
        is_verified=updated.is_verified, roles=roles,
        created_at=updated.created_at.isoformat(),
    )


@router.post("/change-password")
async def change_password(data: ChangePasswordRequest, user=Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    """Change password for authenticated user."""
    success = await AuthService.change_password(db, user.id, data.old_password, data.new_password)
    if not success:
        raise HTTPException(status_code=400, detail="Current password is incorrect")
    await AuthService.revoke_all_user_tokens(db, user.id)
    return {"message": "Password changed. Please login again."}


# ─── OAuth Endpoints ───────────────────────────────────────────────────────────

@router.get("/oauth/google")
async def google_oauth_redirect():
    """Redirect to Google OAuth consent screen."""
    if not settings.google_client_id:
        raise HTTPException(status_code=503, detail="Google OAuth not configured")
    url = (
        f"https://accounts.google.com/o/oauth2/v2/auth"
        f"?client_id={settings.google_client_id}"
        f"&redirect_uri={settings.oauth_redirect_url}"
        f"&response_type=code"
        f"&scope=openid%20email%20profile"
        f"&state=google"
    )
    return {"redirect_url": url}


@router.get("/oauth/github")
async def github_oauth_redirect():
    """Redirect to GitHub OAuth consent screen."""
    if not settings.github_client_id:
        raise HTTPException(status_code=503, detail="GitHub OAuth not configured")
    url = (
        f"https://github.com/login/oauth/authorize"
        f"?client_id={settings.github_client_id}"
        f"&redirect_uri={settings.oauth_redirect_url}"
        f"&scope=user:email"
        f"&state=github"
    )
    return {"redirect_url": url}


@router.post("/oauth/callback", response_model=TokenResponse)
async def oauth_callback(data: OAuthCallbackRequest, db: AsyncSession = Depends(get_db)):
    """Handle OAuth callback. Exchange code for user info and issue tokens."""
    try:
        if data.provider == "google":
            user_info = await AuthService.google_oauth_callback(data.code)
            user = await AuthService.create_oauth_user(
                db, email=user_info["email"],
                full_name=user_info.get("name"),
                avatar_url=user_info.get("picture"),
                provider="google",
            )
        elif data.provider == "github":
            user_info = await AuthService.github_oauth_callback(data.code)
            user = await AuthService.create_oauth_user(
                db, email=user_info["email"],
                full_name=user_info.get("name") or user_info.get("login"),
                avatar_url=user_info.get("avatar_url"),
                provider="github",
            )
        else:
            raise HTTPException(status_code=400, detail="Unsupported OAuth provider")
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    roles = await AuthService.get_user_roles(db, user.id)
    access_token = create_access_token({"sub": user.id, "email": user.email, "roles": roles})
    refresh = await AuthService.create_refresh_token(db, user.id)

    return TokenResponse(access_token=access_token, refresh_token=refresh.token)
