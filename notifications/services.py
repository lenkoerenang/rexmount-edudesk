from django.core.mail import send_mail
from django.db import transaction

from .models import Notification


def queue_email(recipient, subject, body):
    """Queue one email. Returns the Notification, or None if there is no address."""
    if not recipient:
        return None
    return Notification.objects.create(recipient=recipient, subject=subject[:200], body=body)


def send_pending(limit=100):
    """Send queued emails. Returns (sent, failed). Safe to run again and again."""
    sent = failed = 0
    ids = list(
        Notification.objects.filter(status=Notification.PENDING).order_by("created_at").values_list("pk", flat=True)[:limit]
    )
    for pk in ids:
        with transaction.atomic():
            n = Notification.objects.select_for_update().filter(pk=pk, status=Notification.PENDING).first()
            if n is None:
                continue
            try:
                send_mail(n.subject, n.body, None, [n.recipient], fail_silently=False)
            except Exception as exc:  # any email error: record it and try again later
                n.mark_failed_attempt(exc)
                failed += 1
            else:
                n.mark_sent()
                sent += 1
    return sent, failed
