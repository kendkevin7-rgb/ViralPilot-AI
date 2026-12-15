from fastapi import APIRouter, Request

from app.api.deps import CurrentUser, DbSession
from app.schemas.common import Message
from app.schemas.user import UserPublic, UserUpdate
from app.services import auth_service
from app.services.audit import record_audit

router = APIRouter(prefix="/users", tags=["Users"])


@router.patch("/me", response_model=UserPublic)
def update_me(payload: UserUpdate, db: DbSession, user: CurrentUser) -> UserPublic:
    changes = payload.model_dump(exclude_unset=True)
    for field_name, value in changes.items():
        setattr(user, field_name, value)
    if changes:
        record_audit(
            db,
            action="user.profile_updated",
            actor_user_id=user.id,
            resource_type="user",
            resource_id=user.id,
            details={"fields": sorted(changes.keys())},
        )
    db.commit()
    db.refresh(user)
    return UserPublic.model_validate(user)


@router.post("/me/resend-verification", response_model=Message)
def resend_verification(request: Request, db: DbSession, user: CurrentUser) -> Message:
    auth_service.resend_verification_email(db, user)
    return Message(message="Verification email sent. Check your inbox.")
