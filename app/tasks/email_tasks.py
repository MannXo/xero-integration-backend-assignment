import requests
from celery import shared_task
from app.config import settings
from loguru import logger


@shared_task(name="send_invitation_email")
def send_invitation_email(email: str, token: str):
    # if not settings.mailgun_api_key or not settings.mailgun_domain:
    #     logger.debug(f"[MOCK EMAIL] To: {email}, Token: {token}")
    #     return

    invite_url = f"https://xero-auth.lucibook.co.uk/invite/accept?token={token}"
    logger.debug(f"Sending invite url to {email}: {invite_url}")
    subject = "You're invited to join XeroSync"
    text = f"""
    Hello,

    You've been invited to join Xero Integration app.

    Click the link below to set up your account:
    {invite_url}

    This link can be used only once.

    Regards,
    Xero Integration Team
    """

    # try:
    #     response = requests.post(
    #         f"https://api.mailgun.net/v3/{settings.mailgun_domain}/messages",
    #         auth=("api", settings.mailgun_api_key),
    #         data={
    #             # "from": f"XeroSync <noreply@{MAILGUN_DOMAIN}>",
    #             "from": "Mailgun Sandbox <postmaster@sandboxc6dbe386cccf41d6a160a64251387436.mailgun.org>",
    #             "to": [email],
    #             "subject": subject,
    #             "text": text.strip(),
    #         },
    #         timeout=10,
    #     )
    #     response.raise_for_status()
    # except Exception as e:
    #     print(f"Failed to send email to {email}: {e}")
