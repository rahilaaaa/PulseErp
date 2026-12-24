from html import escape

from django.conf import settings
from django.core.mail import EmailMultiAlternatives


INVITATION_EXPIRY_DAYS = 7


def send_invitation_email(invitation, raw_token):
    """Send a styled HTML invitation email with a plain-text fallback."""

    frontend_url = settings.FRONTEND_URL.rstrip("/")
    invitation_url = (
        f"{frontend_url}/accept-invitation?token={raw_token}"
    )

    company_name = escape(invitation.company.name)
    safe_invitation_url = escape(invitation_url, quote=True)

    subject = f"Invitation to join {invitation.company.name}"

    # Plain-text fallback for email clients that do not support HTML.
    text_message = (
        f"You have been invited to join {invitation.company.name} on Pulse.\n\n"
        "To accept your invitation, select and copy the address shown below, then paste it into your browser. Do not use 'Copy link address':\n"
        f"{invitation_url}\n\n"
        f"This invitation expires in {INVITATION_EXPIRY_DAYS} days.\n\n"
        "If you were not expecting this invitation, you can ignore this email."
    )

    # HTML email with a clickable invitation button.
    html_message = f"""
    <!DOCTYPE html>
    <html lang="en">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>Pulse Invitation</title>
    </head>
    <body style="
        margin: 0;
        padding: 40px 16px;
        background-color: #f4f6fa;
        font-family: Arial, Helvetica, sans-serif;
        color: #202938;
    ">
        <table role="presentation" width="100%" cellspacing="0"
               cellpadding="0" border="0">
            <tr>
                <td align="center">
                    <table role="presentation" width="100%" cellspacing="0"
                           cellpadding="0" border="0"
                           style="
                               max-width: 560px;
                               background-color: #ffffff;
                               border: 1px solid #e5eaf1;
                               border-radius: 12px;
                           ">
                        <tr>
                            <td style="padding: 32px 36px;">

                                <h2 style="
                                    margin: 0 0 32px;
                                    font-size: 25px;
                                    color: #2563eb;
                                ">
                                    Pulse
                                </h2>

                                <h1 style="
                                    margin: 0 0 16px;
                                    font-size: 25px;
                                    line-height: 1.4;
                                    color: #172033;
                                ">
                                    You're invited to join {company_name}!
                                </h1>

                                <p style="
                                    margin: 0 0 16px;
                                    font-size: 15px;
                                    line-height: 1.7;
                                    color: #526075;
                                ">
                                    Hello,
                                </p>

                                <p style="
                                    margin: 0 0 28px;
                                    font-size: 15px;
                                    line-height: 1.7;
                                    color: #526075;
                                ">
                                    You've been invited to join
                                    <strong>{company_name}</strong>
                                    on Pulse. Accept your invitation
                                    to get started with your team.
                                </p>

                                <p style="
                                    margin: 0 0 10px;
                                    font-size: 15px;
                                    font-weight: bold;
                                    color: #172033;
                                ">
                                    Select and copy the visible address below, then paste it into your browser. Do not use “Copy link address.”
                                </p>

                                <p style="
                                    margin: 0 0 24px;
                                    padding: 14px;
                                    background-color: #eef4ff;
                                    border-radius: 8px;
                                    color: #2563eb;
                                    font-size: 13px;
                                    line-height: 1.6;
                                    word-break: break-all;
                                    user-select: all;
                                ">
                                    {safe_invitation_url}
                                </p>

                                <p style="
                                    margin: 0 0 24px;
                                    font-size: 13px;
                                    color: #64748b;
                                    line-height: 1.6;
                                ">
                                    This invitation expires in
                                    {INVITATION_EXPIRY_DAYS} days.
                                </p>

                                <p style="
                                    margin: 0;
                                    font-size: 12px;
                                    color: #94a3b8;
                                    line-height: 1.6;
                                ">
                                    If you weren't expecting this invitation,
                                    you can safely ignore this email.
                                </p>

                            </td>
                        </tr>
                    </table>

                    <p style="
                        margin-top: 20px;
                        font-size: 12px;
                        color: #94a3b8;
                    ">
                        Sent by Pulse
                    </p>

                </td>
            </tr>
        </table>
    </body>
    </html>
    """

    email = EmailMultiAlternatives(
        subject=subject,
        body=text_message,
        from_email=settings.DEFAULT_FROM_EMAIL,
        to=[invitation.email],
    )

    email.attach_alternative(html_message, "text/html")
    email.send(fail_silently=False)
