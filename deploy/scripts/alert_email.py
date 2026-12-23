"""Notify a configured team mailbox of failed scheduled checks via authenticated TLS."""

import os
import smtplib
import ssl
from email.message import EmailMessage


def main() -> None:
    message = EmailMessage()
    message["Subject"] = "APL-SEC-UTP | Monitoring check failed"
    message["From"] = os.environ["SMTP_USER"]
    message["To"] = os.environ["ALERT_TO"]
    link = (
        f"https://github.com/{os.environ['GITHUB_REPOSITORY']}"
        f"/actions/runs/{os.environ['GITHUB_RUN_ID']}"
    )
    message.set_content(
        "The HTTPS/health/security-header check failed or a controlled alert was requested.\n"
        f"Review the GitHub Actions execution: {link}\n"
        "No credentials, customer data, cookies or security tokens are included.\n"
    )
    context = ssl.create_default_context(purpose=ssl.Purpose.SERVER_AUTH)
    context.verify_mode = ssl.CERT_REQUIRED
    context.check_hostname = True
    with smtplib.SMTP_SSL(
        os.environ["SMTP_HOST"],
        int(os.environ.get("SMTP_PORT", "465")),
        context=context,
        timeout=30,
    ) as smtp:
        smtp.login(os.environ["SMTP_USER"], os.environ["SMTP_PASSWORD"])
        smtp.send_message(message)
    print("Monitoring alert sent through authenticated TLS.")


if __name__ == "__main__":
    main()
