import logging
import smtplib
from dataclasses import dataclass, field
from email.message import EmailMessage
from urllib.parse import quote

from app.core.config import get_settings

logger = logging.getLogger("viralpilot.email")
settings = get_settings()


@dataclass
class OutgoingEmail:
    to: str
    subject: str
    text_body: str


@dataclass
class EmailOutbox:
    """In-memory record of sent emails. Used by the console backend and tests."""

    messages: list[OutgoingEmail] = field(default_factory=list)

    def clear(self) -> None:
        self.messages.clear()


outbox = EmailOutbox()


def _send_via_console(email: OutgoingEmail) -> None:
    outbox.messages.append(email)
    logger.info("=" * 72)
    logger.info("DEVELOPMENT EMAIL to=%s subject=%s", email.to, email.subject)
    logger.info(email.text_body)
    logger.info("=" * 72)


def _send_via_smtp(email: OutgoingEmail) -> None:
    message = EmailMessage()
    message["Subject"] = email.subject
    message["From"] = settings.email_from
    message["To"] = email.to
    message.set_content(email.text_body)

    with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=20) as smtp:
        if settings.smtp_use_tls:
            smtp.starttls()
        if settings.smtp_username:
            smtp.login(settings.smtp_username, settings.smtp_password)
        smtp.send_message(message)
    outbox.messages.append(email)


def send_email(email: OutgoingEmail) -> None:
    if settings.email_backend == "smtp":
        if not settings.smtp_host:
            raise RuntimeError("EMAIL_BACKEND=smtp but SMTP_HOST is not configured")
        _send_via_smtp(email)
    else:
        _send_via_console(email)


def frontend_link(path: str, token: str | None = None) -> str:
    url = f"{settings.frontend_base_url.rstrip('/')}{path}"
    if token:
        url = f"{url}?token={quote(token)}"
    return url


def send_verification_email(to: str, token: str, name: str) -> None:
    link = frontend_link("/verify-email", token)
    send_email(
        OutgoingEmail(
            to=to,
            subject="Verify your ViralPilot AI email",
            text_body=(
                f"Hi {name},\n\n"
                f"Confirm your email address to activate all ViralPilot AI features:\n\n"
                f"{link}\n\n"
                f"This link expires in {settings.email_verification_token_expire_hours} hours.\n"
                "If you did not create this account, you can ignore this email."
            ),
        )
    )


def send_password_reset_email(to: str, token: str, name: str) -> None:
    link = frontend_link("/reset-password", token)
    send_email(
        OutgoingEmail(
            to=to,
            subject="Reset your ViralPilot AI password",
            text_body=(
                f"Hi {name},\n\n"
                f"Use this link to set a new password:\n\n{link}\n\n"
                f"This link expires in {settings.password_reset_token_expire_minutes} minutes. "
                "If you did not request a reset, you can ignore this email."
            ),
        )
    )


def send_invitation_email(
    to: str, token: str, organization_name: str, inviter_name: str, role: str
) -> None:
    link = frontend_link("/invite", token)
    send_email(
        OutgoingEmail(
            to=to,
            subject=f"You are invited to {organization_name} on ViralPilot AI",
            text_body=(
                f"{inviter_name} invited you to join {organization_name} as {role}.\n\n"
                f"Accept the invitation:\n\n{link}\n\n"
                f"This invitation expires in {settings.invitation_expire_days} days. "
                "If you were not expecting this invitation, you can ignore this email."
            ),
        )
    )
