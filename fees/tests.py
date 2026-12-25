from datetime import date, timedelta
from decimal import Decimal
from io import BytesIO

from django.contrib.auth.models import Group, User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from school.importer import import_students
from school.models import AcademicYear, ClassRoom, Grade, Student, Term

from .models import FeeItem, Payment
from .services import balances_for, student_statement


class FeesTestBase(TestCase):
    def setUp(self):
        today = timezone.localdate()
        self.year = AcademicYear.objects.create(
            name="Y", start_date=today - timedelta(days=200), end_date=today + timedelta(days=100), is_current=True
        )
        self.t1 = Term.objects.create(year=self.year, number=1, start_date=today - timedelta(days=200),
                                      end_date=today - timedelta(days=120))
        self.t2 = Term.objects.create(year=self.year, number=2, start_date=today - timedelta(days=10),
                                      end_date=today + timedelta(days=50), is_current=True)
        self.t3 = Term.objects.create(year=self.year, number=3, start_date=today + timedelta(days=60),
                                      end_date=today + timedelta(days=100))
        self.g1 = Grade.objects.create(name="Grade 1", order=1)
        self.c1 = ClassRoom.objects.create(grade=self.g1, stream="A")
        for t in (self.t1, self.t2, self.t3):
            FeeItem.objects.create(grade=self.g1, term=t, description="Tuition", amount=Decimal("1000"))
            FeeItem.objects.create(grade=self.g1, term=t, description="School fund", amount=Decimal("150"))
        self.s = Student.objects.create(student_number="001", first_name="Lerato", last_name="Mokoena", classroom=self.c1)


class BalanceTests(FeesTestBase):
    def test_future_terms_are_not_charged(self):
        st = student_statement(self.s, self.year)
        self.assertEqual([l.term for l in st.lines], [self.t1, self.t2])
        self.assertEqual(st.charged, Decimal("2300"))

    def test_payments_reduce_balance_per_term(self):
        Payment.objects.create(student=self.s, term=self.t1, amount=Decimal("1150"))
        Payment.objects.create(student=self.s, term=self.t2, amount=Decimal("500"))
        st = student_statement(self.s, self.year)
        self.assertEqual(st.lines[0].balance, Decimal("0"))
        self.assertEqual(st.lines[1].balance, Decimal("650"))
        self.assertEqual(st.balance, Decimal("650"))
        self.assertEqual(balances_for([self.s], self.year)[self.s.pk], (Decimal("2300"), Decimal("1650"), Decimal("650")))

    def test_overpayment_shows_as_credit(self):
        Payment.objects.create(student=self.s, term=self.t2, amount=Decimal("3000"))
        self.assertEqual(student_statement(self.s, self.year).balance, Decimal("-700"))

    def test_receipt_numbers_are_unique_and_sequential(self):
        a = Payment.objects.create(student=self.s, term=self.t2, amount=Decimal("10"), paid_on=date(2027, 2, 1))
        b = Payment.objects.create(student=self.s, term=self.t2, amount=Decimal("10"), paid_on=date(2027, 2, 1))
        self.assertEqual(a.receipt_number, f"RCP-2027-{a.pk:05d}")
        self.assertNotEqual(a.receipt_number, b.receipt_number)


class ImportTests(FeesTestBase):
    def test_csv_import_creates_and_updates(self):
        data = (
            "student_number,first_name,last_name,class,gender,guardian_phone\n"
            "001,Lerato,Mokoena-Updated,Grade 1A,F,+266 5800 0001\n"
            "002,Thabo,Lebona,Grade 2B,m,\n"
            "003,,Molapo,Grade 2B,,\n"
        ).encode()
        created, updated, errors = import_students(SimpleUploadedFile("list.csv", data))
        self.assertEqual((created, updated), (1, 1))
        self.assertEqual(len(errors), 1)
        self.assertEqual(Student.objects.get(student_number="001").last_name, "Mokoena-Updated")
        thabo = Student.objects.get(student_number="002")
        self.assertEqual((str(thabo.classroom), thabo.gender), ("Grade 2B", "M"))

    def test_xlsx_import(self):
        from openpyxl import Workbook

        wb = Workbook()
        ws = wb.active
        ws.append(["Student_Number", "First_Name", "Last_Name", "Class"])
        ws.append(["010", "Palesa", "Molapo", "Grade 7"])
        buf = BytesIO()
        wb.save(buf)
        created, updated, errors = import_students(SimpleUploadedFile("list.xlsx", buf.getvalue()))
        self.assertEqual((created, updated, errors), (1, 0, []))
        self.assertEqual(str(Student.objects.get(student_number="010").classroom), "Grade 7")

    def test_missing_columns_reported(self):
        created, updated, errors = import_students(SimpleUploadedFile("x.csv", b"name,class\nA,Grade 1\n"))
        self.assertEqual((created, updated), (0, 0))
        self.assertIn("Missing column", errors[0])


class ViewTests(FeesTestBase):
    def setUp(self):
        super().setUp()
        call_command("setup_roles", verbosity=0)
        self.bursar = User.objects.create_user("bursar", password="pw-12345")
        self.bursar.groups.add(Group.objects.get(name="Bursar"))
        self.viewer = User.objects.create_user("viewer", password="pw-12345")

    def test_login_required(self):
        self.assertRedirects(self.client.get(reverse("dashboard")), "/login/?next=/")

    def test_pages_load_for_bursar(self):
        self.client.login(username="bursar", password="pw-12345")
        Payment.objects.create(student=self.s, term=self.t2, amount=Decimal("100"))
        for name, kwargs in [("dashboard", {}), ("student_list", {}), ("student_detail", {"pk": self.s.pk}),
                             ("payment_list", {}), ("arrears", {}), ("payment_create", {})]:
            r = self.client.get(reverse(name, kwargs=kwargs))
            self.assertEqual(r.status_code, 200, name)

    def test_record_payment_and_receipt(self):
        self.client.login(username="bursar", password="pw-12345")
        r = self.client.post(reverse("payment_create_for", args=[self.s.pk]), {
            "student": self.s.pk, "term": self.t2.pk, "amount": "500.00", "paid_on": timezone.localdate().isoformat(),
            "method": "mpesa", "reference": "QWE123",
        })
        p = Payment.objects.get()
        self.assertRedirects(r, reverse("receipt", args=[p.pk]))
        self.assertEqual(p.recorded_by, self.bursar)
        page = self.client.get(reverse("receipt", args=[p.pk])).content.decode()
        self.assertIn(p.receipt_number, page)
        self.assertIn("M500.00", page)
        self.assertIn("M1,800.00", page)  # 2,300 charged - 500 paid

    def test_mobile_money_needs_reference(self):
        self.client.login(username="bursar", password="pw-12345")
        r = self.client.post(reverse("payment_create"), {
            "student": self.s.pk, "term": self.t2.pk, "amount": "500", "paid_on": timezone.localdate().isoformat(),
            "method": "ecocash", "reference": "",
        })
        self.assertEqual(r.status_code, 200)
        self.assertFalse(Payment.objects.exists())

    def test_user_without_role_cannot_record_payment(self):
        self.client.login(username="viewer", password="pw-12345")
        self.assertEqual(self.client.get(reverse("payment_create")).status_code, 403)

    def test_arrears_csv(self):
        self.client.login(username="bursar", password="pw-12345")
        r = self.client.get(reverse("arrears") + "?export=csv")
        self.assertEqual(r["Content-Type"], "text/csv")
        self.assertIn("2300.00", r.content.decode())
