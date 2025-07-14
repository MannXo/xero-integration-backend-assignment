import smtplib
from email.message import EmailMessage

from celery import shared_task
from loguru import logger

from app.config import settings


@shared_task(name="send_invitation_email")
def send_invitation_email(email: str, token: str):
    invite_url = f"https://xero-auth.lucibook.co.uk/invite/accept?token={token}"
    logger.debug(f"Sending invite url to {email}: {invite_url}")

    subject = "You're invited to join XeroSync"
    sender_email = settings.smtp_username
    smtp_server = settings.smtp_host
    smtp_port = settings.smtp_port
    smtp_password = settings.smtp_password
    sender_name = "Luci Snap"

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = f"{sender_name} <{sender_email}>"
    msg["To"] = email

    text = f"""
    Hello,

    You've been invited to join Xero Integration app.

    Click the link below to set up your account:
    {invite_url}

    This link can be used only once.

    Regards,
    Xero Integration Team
    """

    html = f"""
    <html>
      <body>
        <h2 style="color:darkblue;">Xero Integration Invitation</h2>
        <p>You've been invited to join the Xero Integration app.</p>
        <p>Click below to set up your account:</p>
        <p><a href="{invite_url}" style="color: green; font-weight: bold;">Accept Invitation</a></p>
        <p>This link can be used only once.</p>
        <br>
        <p>— Xero Integration Team</p>
      </body>
    </html>
    """

    msg.set_content(text.strip())
    msg.add_alternative(html, subtype="html")

    # Send via SMTP
    try:
        with smtplib.SMTP(smtp_server, smtp_port) as smtp:
            smtp.starttls()
            smtp.login(sender_email, smtp_password)
            smtp.send_message(msg)
        logger.info(f"Invitation email sent to {email}")
    except Exception as e:
        logger.error(f"Failed to send invitation to {email}: {str(e)}")
        raise


@shared_task(name="send_verification_email")
def send_verification_email(email: str, token: str):
    verify_url = f"{settings.base_url}/api/v1/auth/verify?token={token}"
    subject = "Verify your Luci Snap account"
    html_content = f"""
    <html>
        <body>
            <h2>Luci Snap Verification</h2>
            <p>Click the link below to verify your email:</p>
            <a href="{verify_url}">{verify_url}</a>
            <p>This link will expire in 24 hours.</p>
        </body>
    </html>
    """
    try:
        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = "Luci Snap <lucisnap.co.uk@gmail.com>"
        msg["To"] = email
        msg.set_content(html_content, subtype="html")

        with smtplib.SMTP(settings.smtp_host, settings.smtp_port) as smtp:
            smtp.starttls()
            smtp.login(settings.smtp_username, settings.smtp_password)
            smtp.send_message(msg)
        logger.info(f"Verification email sent to {email}")
    except Exception as e:
        logger.error(f"Failed to send verification email to {email}: {str(e)}")
        raise
