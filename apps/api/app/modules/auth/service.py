from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update
from app.modules.auth.models import User, Role, RefreshToken, user_roles
from app.core.security import hash_password, verify_password, create_refresh_token
from app.core.config import settings
from datetime import datetime, timedelta
from typing import Optional
import uuid
import httpx


class AuthService:
    """Core authentication service handling users, tokens, OAuth, and roles."""

    # ─── User CRUD ─────────────────────────────────────────────────────────

    @staticmethod
    async def get_user_by_email(db: AsyncSession, email: str) -> Optional[User]:
        result = await db.execute(select(User).where(User.email == email.lower().strip()))
        return result.scalar_one_or_none()

    @staticmethod
    async def get_user_by_id(db: AsyncSession, user_id: str) -> Optional[User]:
        result = await db.execute(select(User).where(User.id == user_id))
        return result.scalar_one_or_none()

    @staticmethod
    async def create_user(db: AsyncSession, email: str, password: str, full_name: str = None) -> User:
        # Check if email already exists
        existing = await AuthService.get_user_by_email(db, email)
        if existing:
            raise ValueError("Email already registered")

        user = User(
            id=str(uuid.uuid4()),
            email=email.lower().strip(),
            hashed_password=hash_password(password),
            full_name=full_name,
        )
        db.add(user)
        await db.commit()
        await db.refresh(user)

        # Assign default role
        await AuthService.assign_role(db, user.id, "team_member")
        return user

    @staticmethod
    async def create_oauth_user(db: AsyncSession, email: str, full_name: str = None, avatar_url: str = None, provider: str = "google") -> User:
        """Create user from OAuth (no password required)."""
        existing = await AuthService.get_user_by_email(db, email)
        if existing:
            # Update profile with OAuth info if missing
            if not existing.full_name and full_name:
                existing.full_name = full_name
            if not existing.avatar_url and avatar_url:
                existing.avatar_url = avatar_url
            existing.is_verified = True
            await db.commit()
            return existing

        user = User(
            id=str(uuid.uuid4()),
            email=email.lower().strip(),
            hashed_password=hash_password(str(uuid.uuid4())),  # random password for OAuth users
            full_name=full_name,
            avatar_url=avatar_url,
            is_verified=True,
        )
        db.add(user)
        await db.commit()
        await db.refresh(user)
        await AuthService.assign_role(db, user.id, "team_member")
        return user

    @staticmethod
    async def authenticate(db: AsyncSession, email: str, password: str) -> Optional[User]:
        user = await AuthService.get_user_by_email(db, email)
        if not user or not verify_password(password, user.hashed_password):
            return None
        if not user.is_active:
            return None
        return user

    @staticmethod
    async def update_profile(db: AsyncSession, user_id: str, full_name: str = None, avatar_url: str = None) -> User:
        user = await AuthService.get_user_by_id(db, user_id)
        if not user:
            raise ValueError("User not found")
        if full_name is not None:
            user.full_name = full_name
        if avatar_url is not None:
            user.avatar_url = avatar_url
        user.updated_at = datetime.utcnow()
        await db.commit()
        await db.refresh(user)
        return user

    @staticmethod
    async def change_password(db: AsyncSession, user_id: str, old_password: str, new_password: str) -> bool:
        user = await AuthService.get_user_by_id(db, user_id)
        if not user or not verify_password(old_password, user.hashed_password):
            return False
        user.hashed_password = hash_password(new_password)
        user.updated_at = datetime.utcnow()
        await db.commit()
        return True

    # ─── Refresh Tokens ────────────────────────────────────────────────────

    @staticmethod
    async def create_refresh_token(db: AsyncSession, user_id: str) -> RefreshToken:
        token = RefreshToken(
            id=str(uuid.uuid4()),
            token=create_refresh_token(),
            user_id=user_id,
            expires_at=datetime.utcnow() + timedelta(days=settings.refresh_token_expire_days),
        )
        db.add(token)
        await db.commit()
        return token

    @staticmethod
    async def validate_refresh_token(db: AsyncSession, token_str: str) -> Optional[RefreshToken]:
        result = await db.execute(
            select(RefreshToken).where(
                RefreshToken.token == token_str,
                RefreshToken.revoked == False,
                RefreshToken.expires_at > datetime.utcnow(),
            )
        )
        return result.scalar_one_or_none()

    @staticmethod
    async def revoke_refresh_token(db: AsyncSession, token_str: str) -> None:
        result = await db.execute(select(RefreshToken).where(RefreshToken.token == token_str))
        rt = result.scalar_one_or_none()
        if rt:
            rt.revoked = True
            await db.commit()

    @staticmethod
    async def revoke_all_user_tokens(db: AsyncSession, user_id: str) -> None:
        await db.execute(
            update(RefreshToken).where(
                RefreshToken.user_id == user_id,
                RefreshToken.revoked == False,
            ).values(revoked=True)
        )
        await db.commit()

    # ─── Roles & Permissions (RBAC) ───────────────────────────────────────

    @staticmethod
    async def get_or_create_role(db: AsyncSession, name: str, description: str = "") -> Role:
        result = await db.execute(select(Role).where(Role.name == name))
        role = result.scalar_one_or_none()
        if not role:
            role = Role(id=str(uuid.uuid4()), name=name, description=description)
            db.add(role)
            await db.commit()
            await db.refresh(role)
        return role

    @staticmethod
    async def assign_role(db: AsyncSession, user_id: str, role_name: str) -> None:
        role = await AuthService.get_or_create_role(db, role_name)
        # Check if already assigned
        user = await AuthService.get_user_by_id(db, user_id)
        if user:
            await db.execute(
                user_roles.insert().values(user_id=user_id, role_id=role.id).prefix_with("OR IGNORE")
            )
            await db.commit()

    @staticmethod
    async def get_user_roles(db: AsyncSession, user_id: str) -> list[str]:
        result = await db.execute(
            select(Role.name).join(user_roles).where(user_roles.c.user_id == user_id)
        )
        return [row[0] for row in result.all()]

    # ─── OAuth ─────────────────────────────────────────────────────────────

    @staticmethod
    async def google_oauth_callback(code: str) -> dict:
        """Exchange Google OAuth code for user info."""
        # Exchange code for token
        async with httpx.AsyncClient() as client:
            token_res = await client.post(
                "https://oauth2.googleapis.com/token",
                data={
                    "code": code,
                    "client_id": settings.google_client_id,
                    "client_secret": settings.google_client_secret,
                    "redirect_uri": settings.oauth_redirect_url,
                    "grant_type": "authorization_code",
                },
            )
            if token_res.status_code != 200:
                raise ValueError(f"Google OAuth failed: {token_res.text}")
            tokens = token_res.json()

            # Get user info
            user_res = await client.get(
                "https://www.googleapis.com/oauth2/v2/userinfo",
                headers={"Authorization": f"Bearer {tokens['access_token']}"},
            )
            if user_res.status_code != 200:
                raise ValueError("Failed to get Google user info")
            return user_res.json()

    @staticmethod
    async def github_oauth_callback(code: str) -> dict:
        """Exchange GitHub OAuth code for user info."""
        async with httpx.AsyncClient() as client:
            token_res = await client.post(
                "https://github.com/login/oauth/access_token",
                headers={"Accept": "application/json"},
                data={
                    "code": code,
                    "client_id": settings.github_client_id,
                    "client_secret": settings.github_client_secret,
                },
            )
            if token_res.status_code != 200:
                raise ValueError("GitHub OAuth failed")
            tokens = token_res.json()

            user_res = await client.get(
                "https://api.github.com/user",
                headers={"Authorization": f"Bearer {tokens['access_token']}"},
            )
            user_data = user_res.json()

            # Get email (might be private)
            email_res = await client.get(
                "https://api.github.com/user/emails",
                headers={"Authorization": f"Bearer {tokens['access_token']}"},
            )
            emails = email_res.json()
            primary_email = next((e["email"] for e in emails if e["primary"]), user_data.get("email"))
            user_data["email"] = primary_email
            return user_data
