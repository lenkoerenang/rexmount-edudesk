"""Background worker that sends queued emails.

    python manage.py send_notifications          # send what is waiting, then stop
    python manage.py send_notifications --loop   # keep running, check every 30 seconds

Run the --loop version as its own process next to the web server. If it stops or
email fails, the rest of EduDesk keeps working; emails simply wait in the queue.
"""
import time

from django.core.management.base import BaseCommand

from notifications.services import send_pending


class Command(BaseCommand):
    help = "Send queued email notifications."

    def add_arguments(self, parser):
        parser.add_argument("--loop", action="store_true", help="Keep running and check the queue regularly.")
        parser.add_argument("--interval", type=int, default=30, help="Seconds between checks when looping.")

    def handle(self, *args, **options):
        while True:
            sent, failed = send_pending()
            if sent or failed or not options["loop"]:
                self.stdout.write(f"Sent {sent}, failed {failed}.")
            if not options["loop"]:
                break
            time.sleep(options["interval"])
