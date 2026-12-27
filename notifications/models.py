from django.db import models
from django.utils import timezone


class Notification(models.Model):
    """An email waiting to be sent.

    Pages only *queue* notifications; the separate `send_notifications` worker sends
    them. If the email server is down, teachers can still save assignments and the
    emails go out once it is back.
    """

    PENDING = "pending"
    SENT = "sent"
    FAILED = "failed"
    STATUS_CHOICES = [(PENDING, "Pending"), (SENT, "Sent"), (FAILED, "Failed")]
    MAX_ATTEMPTS = 5

    recipient = models.EmailField()
    subject = models.CharField(max_length=200)
    body = models.TextField()
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default=PENDING, db_index=True)
    attempts = models.PositiveSmallIntegerField(default=0)
    last_error = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    sent_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.recipient}: {self.subject} ({self.status})"

    def mark_sent(self):
        self.status = self.SENT
        self.sent_at = timezone.now()
        self.last_error = ""
        self.save(update_fields=["status", "sent_at", "last_error"])

    def mark_failed_attempt(self, error):
        self.attempts += 1
        self.last_error = str(error)[:255]
        if self.attempts >= self.MAX_ATTEMPTS:
            self.status = self.FAILED
        self.save(update_fields=["attempts", "last_error", "status"])
