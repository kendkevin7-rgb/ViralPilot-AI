
from pydantic import EmailStr, Field, field_validator

from app.models.enums import OrgRole
from app.schemas.common import APIModel

PASSWORD_HELP = "Password must be at least 10 characters and include a letter and a number."


def validate_password_strength(value: str) -> str:
    if len(value) < 10:
        raise ValueError(PASSWORD_HELP)
    if len(value) > 128:
        raise ValueError("Password must be at most 128 characters.")
    if not any(char.isalpha() for char in value) or not any(char.isdigit() for char in value):
        raise ValueError(PASSWORD_HELP)
    return value


class RegisterRequest(APIModel):
    full_name: str = Field(min_length=2, max_length=200)
    email: EmailStr
    password: str
    organization_name: str = Field(min_length=2, max_length=200)
    accept_terms: bool = Field(default=True)

    @field_validator("full_name", "organization_name")
    @classmethod
    def clean_names(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Must be at least 2 characters.")
        return cleaned

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return value.lower().strip()

    @field_validator("password")
    @classmethod
    def strong_password(cls, value: str) -> str:
        return validate_password_strength(value)

    @field_validator("accept_terms")
    @classmethod
    def terms_accepted(cls, value: bool) -> bool:
        if not value:
            raise ValueError("You must accept the terms of service.")
        return value


class LoginRequest(APIModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return value.lower().strip()


class TokenPair(APIModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int


class RefreshRequest(APIModel):
    refresh_token: str = Field(min_length=20, max_length=500)


class LogoutRequest(APIModel):
    refresh_token: str = Field(min_length=20, max_length=500)


class VerifyEmailRequest(APIModel):
    token: str = Field(min_length=20, max_length=500)


class ForgotPasswordRequest(APIModel):
    email: EmailStr

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return value.lower().strip()


class ResetPasswordRequest(APIModel):
    token: str = Field(min_length=20, max_length=500)
    new_password: str

    @field_validator("new_password")
    @classmethod
    def strong_password(cls, value: str) -> str:
        return validate_password_strength(value)


class ChangePasswordRequest(APIModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str

    @field_validator("new_password")
    @classmethod
    def strong_password(cls, value: str) -> str:
        return validate_password_strength(value)


class OrganizationMembershipInfo(APIModel):
    id: str
    name: str
    slug: str
    role: OrgRole
    plan: str


class AuthResponse(APIModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int
    user: "UserPublic"
    organizations: list[OrganizationMembershipInfo]


class RegisterResponse(AuthResponse):
    pass


class MeResponse(APIModel):
    user: "UserPublic"
    organizations: list[OrganizationMembershipInfo]


from app.schemas.user import UserPublic  # noqa: E402

AuthResponse.model_rebuild()
RegisterResponse.model_rebuild()
MeResponse.model_rebuild()
