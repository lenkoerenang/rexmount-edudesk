"""Fill the database with a demo primary school, for showing the system.

    python manage.py seed_demo

Creates users `admin`, `bursar` and `teacher` (password: demo12345). Never run this on a
real school's database.
"""
import random
from datetime import date, timedelta
from decimal import Decimal

from django.contrib.auth.models import Group, User
from django.core.management import call_command
from django.core.management.base import BaseCommand
from django.utils import timezone

from fees.models import FeeItem, Payment
from school.models import AcademicYear, ClassRoom, Grade, SchoolProfile, Student, Term

FIRST = ["Lerato", "Thabo", "Palesa", "Teboho", "Mpho", "Lineo", "Tumelo", "Rethabile", "Neo", "Karabo",
         "Limpho", "Tsepo", "Nthabiseng", "Bokang", "Refiloe", "Kamohelo", "Lintle", "Tlotliso", "Mosa", "Relebohile"]
LAST = ["Mokoena", "Lebona", "Molapo", "Mohapi", "Ramakatsa", "Sekhonyana", "Letsie", "Mofokeng", "Thamae",
        "Nkhahle", "Phafane", "Makhetha", "Tau", "Moshoeshoe", "Khoabane", "Lephoto"]
TUITION = {1: 1100, 2: 1100, 3: 1200, 4: 1200, 5: 1300, 6: 1300, 7: 1450}


class Command(BaseCommand):
    help = "Create demo data: a primary school with learners, fees and payments."

    def handle(self, *args, **options):
        random.seed(7)
        today = timezone.localdate()
        SchoolProfile.objects.update_or_create(
            pk=1,
            defaults={"name": "Lithabaneng English Medium Primary (Demo)", "motto": "Learn. Grow. Lead.",
                      "address": "Maseru, Lesotho", "phone": "+266 2200 0000"},
        )
        year, _ = AcademicYear.objects.update_or_create(
            name=str(today.year),
            defaults={"start_date": date(today.year, 1, 15), "end_date": date(today.year, 12, 5), "is_current": True},
        )
        spans = [(date(today.year, 1, 15), date(today.year, 4, 10)),
                 (date(today.year, 4, 28), date(today.year, 8, 1)),
                 (date(today.year, 8, 18), date(today.year, 12, 5))]
        terms = []
        for n, (start, end) in enumerate(spans, start=1):
            t, _ = Term.objects.update_or_create(year=year, number=n, defaults={"start_date": start, "end_date": end})
            terms.append(t)
        current = next((t for t in terms if t.start_date <= today <= t.end_date), terms[-1])
        current.is_current = True
        current.save()

        for g in range(1, 8):
            grade, _ = Grade.objects.get_or_create(name=f"Grade {g}", defaults={"order": g})
            streams = ["A", "B"] if g <= 3 else [""]
            for st in streams:
                ClassRoom.objects.get_or_create(grade=grade, stream=st)
            for t in terms:
                FeeItem.objects.update_or_create(grade=grade, term=t, description="Tuition",
                                                 defaults={"amount": Decimal(TUITION[g])})
                FeeItem.objects.update_or_create(grade=grade, term=t, description="School fund",
                                                 defaults={"amount": Decimal("150")})

        admin, created = User.objects.get_or_create(username="admin", defaults={"is_staff": True, "is_superuser": True})
        if created:
            admin.set_password("demo12345"); admin.save()
        call_command("setup_roles", stdout=self.stdout)
        bursar, created = User.objects.get_or_create(username="bursar", defaults={"first_name": "Mme", "last_name": "Bursar"})
        if created:
            bursar.set_password("demo12345"); bursar.save()
        bursar.groups.add(Group.objects.get(name="Bursar"))

        if Student.objects.exists():
            self.stdout.write("Learners already exist; skipping learners and payments.")
            self.seed_academics(today, current)
            return
        n = 0
        for classroom in ClassRoom.objects.select_related("grade"):
            for _ in range(random.randint(7, 10)):
                n += 1
                last = random.choice(LAST)
                s = Student.objects.create(
                    student_number=f"{today.year}-{n:03d}", first_name=random.choice(FIRST), last_name=last,
                    gender=random.choice("FM"), classroom=classroom,
                    guardian_name=f"{random.choice(['Mme', 'Ntate'])} {last}",
                    guardian_phone=f"+266 {random.choice(['58', '62', '63', '57'])}{random.randint(100000, 999999)}",
                )
                fee = TUITION[classroom.grade.order] + 150
                for t in terms:
                    if t.start_date > today:
                        continue
                    share = random.choice([1, 1, 1, 0.5, 0.75, 0]) if t == current else random.choice([1, 1, 1, 0.8])
                    amount = Decimal(round(fee * share))
                    if amount <= 0:
                        continue
                    method = random.choice([Payment.CASH, Payment.MPESA, Payment.MPESA, Payment.ECOCASH, Payment.BANK])
                    ref = "" if method == Payment.CASH else f"{random.choice('ABCDEFGHJK')}{random.randint(10**7, 10**8 - 1)}"
                    paid_on = min(t.start_date + timedelta(days=random.randint(0, 25)), today)
                    Payment.objects.create(student=s, term=t, amount=amount, paid_on=paid_on, method=method,
                                           reference=ref, recorded_by=bursar)
        self.seed_academics(today, current)
        self.stdout.write(self.style.SUCCESS(f"Demo school ready: {n} learners. Log in as admin, bursar or teacher / demo12345"))

    def seed_academics(self, today, term):
        from academics.models import Assessment, Homework, Mark, Subject, TeachingAssignment
        from academics.services import notify_parents_of_homework

        subjects = {}
        for name, code in [("English", "ENG"), ("Mathematics", "MAT"), ("Sesotho", "SES"),
                           ("Science", "SCI"), ("Social Studies", "SOC")]:
            subjects[name], _ = Subject.objects.get_or_create(name=name, defaults={"code": code})
        teacher, created = User.objects.get_or_create(
            username="teacher", defaults={"first_name": "Mme Palesa", "last_name": "Thamae"})
        if created:
            teacher.set_password("demo12345"); teacher.save()
        teacher.groups.add(Group.objects.get(name="Teacher"))
        classes = list(ClassRoom.objects.filter(grade__order__in=[4, 5]).select_related("grade"))
        for c in classes:
            for subj in ("Mathematics", "Science"):
                TeachingAssignment.objects.get_or_create(teacher=teacher, classroom=c, subject=subjects[subj])
        # Demo parent emails use example.com, a domain reserved for examples: nothing real is emailed.
        for s in Student.objects.filter(guardian_email=""):
            s.guardian_email = f"parent.{s.student_number.lower()}@example.com"
            s.save(update_fields=["guardian_email"])
        if Assessment.objects.exists():
            return
        for c in classes:
            learners = list(c.students.filter(is_active=True))
            ability = {s.pk: random.uniform(0.45, 0.95) for s in learners}
            for subj, tests in (("Mathematics", [("Maths test 1", 50), ("Maths test 2", 50)]),
                                ("Science", [("Science quiz", 20)])):
                for i, (title, out_of) in enumerate(tests):
                    a = Assessment.objects.create(classroom=c, subject=subjects[subj], term=term, title=title,
                                                  max_mark=out_of, date=min(term.start_date + timedelta(days=14 + 21 * i), today),
                                                  created_by=teacher)
                    for s in learners:
                        score = max(0, min(out_of, round(out_of * random.gauss(ability[s.pk], 0.08))))
                        Mark.objects.create(assessment=a, student=s, score=Decimal(score))
            hw = Homework.objects.create(classroom=c, subject=subjects["Mathematics"], title="Fractions worksheet, questions 1 to 10",
                                         instructions="Show all working. Bring the worksheet on the due date.",
                                         due_date=today + timedelta(days=3), created_by=teacher)
            notify_parents_of_homework(hw)
