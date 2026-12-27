from datetime import timedelta
from decimal import Decimal

from django.contrib.auth.models import Group, User
from django.core import mail
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from notifications.models import Notification
from notifications.services import send_pending
from school.models import AcademicYear, ClassRoom, Grade, Student, Term

from .models import Assessment, Homework, Mark, Subject, TeachingAssignment
from .services import class_performance


class AcademicsTestBase(TestCase):
    def setUp(self):
        today = timezone.localdate()
        call_command("setup_roles", verbosity=0)
        year = AcademicYear.objects.create(name="Y", start_date=today - timedelta(days=30),
                                           end_date=today + timedelta(days=200), is_current=True)
        self.term = Term.objects.create(year=year, number=1, start_date=today - timedelta(days=30),
                                        end_date=today + timedelta(days=60), is_current=True)
        g4 = Grade.objects.create(name="Grade 4", order=4)
        g5 = Grade.objects.create(name="Grade 5", order=5)
        self.c4 = ClassRoom.objects.create(grade=g4, stream="")
        self.c5 = ClassRoom.objects.create(grade=g5, stream="")
        self.maths = Subject.objects.create(name="Mathematics")
        self.science = Subject.objects.create(name="Science")
        self.a = Student.objects.create(student_number="1", first_name="Lerato", last_name="M", classroom=self.c4,
                                        guardian_name="Mme M", guardian_email="mme.m@example.com")
        self.b = Student.objects.create(student_number="2", first_name="Thabo", last_name="L", classroom=self.c4)
        self.other = Student.objects.create(student_number="3", first_name="Neo", last_name="K", classroom=self.c5,
                                            guardian_email="k@example.com")
        self.teacher = User.objects.create_user("t", password="pw-12345", first_name="Mme", last_name="Teacher")
        self.teacher.groups.add(Group.objects.get(name="Teacher"))
        TeachingAssignment.objects.create(teacher=self.teacher, classroom=self.c4, subject=self.maths)
        self.client.login(username="t", password="pw-12345")


class AccessTests(AcademicsTestBase):
    def test_teacher_lands_on_my_classes_and_sees_only_own_class(self):
        r = self.client.get(reverse("dashboard"))
        self.assertRedirects(r, reverse("my_classes"))
        page = self.client.get(reverse("my_classes")).content.decode()
        self.assertIn("Grade 4", page)
        self.assertNotIn("Grade 5", page)

    def test_teacher_cannot_open_other_class_or_fee_pages(self):
        self.assertEqual(self.client.get(reverse("class_detail", args=[self.c5.pk])).status_code, 403)
        for name in ("student_list", "payment_list", "arrears"):
            self.assertEqual(self.client.get(reverse(name)).status_code, 403, name)

    def test_teacher_cannot_mark_subject_they_do_not_teach(self):
        a = Assessment.objects.create(classroom=self.c4, subject=self.science, term=self.term, title="Q", max_mark=10)
        self.assertEqual(self.client.get(reverse("marks_entry", args=[a.pk])).status_code, 403)

    def test_class_page_shows_learner_count(self):
        page = self.client.get(reverse("class_detail", args=[self.c4.pk])).content.decode()
        self.assertIn("2 learners", page)


class MarksTests(AcademicsTestBase):
    def test_create_assessment_then_enter_marks(self):
        r = self.client.post(reverse("assessment_create", args=[self.c4.pk]), {
            "subject": self.maths.pk, "term": self.term.pk, "title": "Test 1", "max_mark": "50",
            "date": timezone.localdate().isoformat()})
        a = Assessment.objects.get()
        self.assertRedirects(r, reverse("marks_entry", args=[a.pk]))
        r = self.client.post(reverse("marks_entry", args=[a.pk]), {f"score_{self.a.pk}": "40", f"score_{self.b.pk}": ""})
        self.assertRedirects(r, reverse("class_detail", args=[self.c4.pk]))
        self.assertEqual(Mark.objects.get(student=self.a).score, Decimal("40"))
        self.assertIsNone(Mark.objects.get(student=self.b).score)

    def test_mark_above_maximum_is_rejected(self):
        a = Assessment.objects.create(classroom=self.c4, subject=self.maths, term=self.term, title="T", max_mark=20)
        r = self.client.post(reverse("marks_entry", args=[a.pk]), {f"score_{self.a.pk}": "25"})
        self.assertEqual(r.status_code, 200)
        self.assertFalse(Mark.objects.exists())

    def test_performance_averages_percentages(self):
        a1 = Assessment.objects.create(classroom=self.c4, subject=self.maths, term=self.term, title="A", max_mark=50)
        a2 = Assessment.objects.create(classroom=self.c4, subject=self.maths, term=self.term, title="B", max_mark=20)
        Mark.objects.create(assessment=a1, student=self.a, score=40)  # 80%
        Mark.objects.create(assessment=a2, student=self.a, score=12)  # 60%
        perf = class_performance(self.c4, [self.maths], self.term)
        self.assertEqual(perf[self.a.pk]["overall"], Decimal("70.0"))
        self.assertNotIn(self.b.pk, perf)


class HomeworkTests(AcademicsTestBase):
    def post_homework(self, **extra):
        data = {"subject": self.maths.pk, "title": "Fractions", "instructions": "Q1-10",
                "due_date": (timezone.localdate() + timedelta(days=2)).isoformat()}
        data.update(extra)
        return self.client.post(reverse("homework_create", args=[self.c4.pk]), data)

    def test_assignment_queues_email_only_to_parents_with_email(self):
        r = self.post_homework()
        self.assertRedirects(r, reverse("class_detail", args=[self.c4.pk]))
        h = Homework.objects.get()
        self.assertEqual(h.parents_notified, 1)
        n = Notification.objects.get()
        self.assertEqual(n.recipient, "mme.m@example.com")
        self.assertIn("Lerato", n.body)
        self.assertEqual(len(mail.outbox), 0)  # queued, not sent yet

    def test_worker_sends_and_marks_sent(self):
        self.post_homework()
        sent, failed = send_pending()
        self.assertEqual((sent, failed), (1, 0))
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ["mme.m@example.com"])
        self.assertEqual(Notification.objects.get().status, Notification.SENT)

    def test_email_failure_keeps_it_queued_for_retry(self):
        self.post_homework()
        with self.settings(EMAIL_BACKEND="academics.tests.BrokenBackend"):
            self.assertEqual(send_pending(), (0, 1))
        n = Notification.objects.get()
        self.assertEqual((n.status, n.attempts), (Notification.PENDING, 1))
        self.assertEqual(send_pending(), (1, 0))

    def test_due_date_in_past_rejected(self):
        r = self.post_homework(due_date=(timezone.localdate() - timedelta(days=1)).isoformat())
        self.assertEqual(r.status_code, 200)
        self.assertFalse(Homework.objects.exists())


class BrokenBackend:
    def __init__(self, *args, **kwargs):
        pass

    def send_messages(self, messages):
        raise ConnectionError("SMTP server unreachable")
