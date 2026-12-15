from fastapi import APIRouter, Request, Response, status

from app.api.deps import CurrentUser, DbSession
from app.core.config import get_settings
from app.core.email import frontend_link
from app.core.rate_limit import limiter
from app.schemas.auth import (
    AuthResponse,
    ChangePasswordRequest,
    ForgotPasswordRequest,
    LoginRequest,
    LogoutRequest,
    MeResponse,
    RefreshRequest,
    RegisterRequest,
    ResetPasswordRequest,
    TokenPair,
    VerifyEmailRequest,
)
from app.schemas.common import Message
from app.schemas.user import UserPublic
from app.services import auth_service
from app.services.audit import client_ip, record_audit

router = APIRouter(prefix="/auth", tags=["Authentication"])
settings = get_settings()


def _auth_response(db, user, request: Request) -> AuthResponse:
    access_token, refresh_token, expires_in = auth_service.issue_token_pair(db, user, request)
    return AuthResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        expires_in=expires_in,
        user=UserPublic.model_validate(user),
        organizations=auth_service.membership_infos(db, user),
    )


@router.post(
    "/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED
)
@limiter.limit(settings.rate_limit_auth)
def register(
    request: Request, response: Response, payload: RegisterRequest, db: DbSession
) -> AuthResponse:
    user = auth_service.register_user(db, payload, request)
    return _auth_response(db, user, request)


@router.post("/login", response_model=AuthResponse)
@limiter.limit(settings.rate_limit_auth)
def login(
    request: Request, response: Response, payload: LoginRequest, db: DbSession
) -> AuthResponse:
    try:
        user = auth_service.authenticate(db, str(payload.email), payload.password)
    except Exception as exc:
        record_audit(
            db,
            action="auth.login_failed",
            details={"email": str(payload.email), "ip": client_ip(request)},
            request=request,
            commit=True,
        )
        raise exc
    record_audit(
        db,
        action="auth.login_succeeded",
        actor_user_id=user.id,
        resource_type="user",
        resource_id=user.id,
        request=request,
        commit=True,
    )
    return _auth_response(db, user, request)


@router.post("/refresh", response_model=TokenPair)
@limiter.limit(settings.rate_limit_auth)
def refresh(
    request: Request, response: Response, payload: RefreshRequest, db: DbSession
) -> TokenPair:
    _user, access_token, refresh_token, expires_in = auth_service.rotate_refresh_token(
        db, payload.refresh_token, request
    )
    return TokenPair(
        access_token=access_token,
        refresh_token=refresh_token,
        expires_in=expires_in,
    )


@router.post("/logout", response_model=Message)
def logout(payload: LogoutRequest, db: DbSession, user: CurrentUser) -> Message:
    auth_service.revoke_refresh_token(db, user, payload.refresh_token)
    return Message(message="Signed out successfully.")


@router.get("/me", response_model=MeResponse)
def me(user: CurrentUser, db: DbSession) -> MeResponse:
    return MeResponse(
        user=UserPublic.model_validate(user),
        organizations=auth_service.membership_infos(db, user),
    )


@router.post("/verify-email", response_model=Message)
@limiter.limit(settings.rate_limit_auth)
def verify_email(
    request: Request, response: Response, payload: VerifyEmailRequest, db: DbSession
) -> Message:
    auth_service.verify_email_token(db, payload.token)
    return Message(message="Email verified successfully.")


@router.post("/forgot-password", response_model=Message)
@limiter.limit(settings.rate_limit_auth)
def forgot_password(
    request: Request, response: Response, payload: ForgotPasswordRequest, db: DbSession
) -> Message:
    auth_service.request_password_reset(db, str(payload.email))
    return Message(
        message="If an account exists for that email, a password reset link has been sent."
    )


@router.post("/reset-password", response_model=Message)
@limiter.limit(settings.rate_limit_auth)
def reset_password_endpoint(
    request: Request, response: Response, payload: ResetPasswordRequest, db: DbSession
) -> Message:
    auth_service.reset_password(db, payload.token, payload.new_password)
    return Message(message="Password reset successfully. You can now sign in.")


@router.post("/change-password", response_model=Message)
def change_password(
    payload: ChangePasswordRequest, db: DbSession, user: CurrentUser
) -> Message:
    auth_service.change_password(db, user, payload.current_password, payload.new_password)
    return Message(message="Password changed successfully. Please sign in again.")


__all__ = ["router", "frontend_link"]
