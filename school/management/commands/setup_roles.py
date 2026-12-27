from django.contrib.auth.models import Group, Permission
from django.core.management.base import BaseCommand

ROLES = {
    "Bursar": [
        "view_student", "view_classroom", "view_grade", "view_term", "view_academicyear",
        "view_feeitem", "add_payment", "view_payment",
    ],
    "School admin": [
        "view_student", "add_student", "change_student",
        "view_classroom", "add_classroom", "change_classroom",
        "view_grade", "add_grade", "change_grade",
        "view_term", "add_term", "change_term",
        "view_academicyear", "add_academicyear", "change_academicyear",
        "view_feeitem", "add_feeitem", "change_feeitem", "delete_feeitem",
        "add_payment", "view_payment", "view_schoolprofile", "change_schoolprofile",
        "view_subject", "add_subject", "change_subject",
        "view_teachingassignment", "add_teachingassignment", "change_teachingassignment", "delete_teachingassignment",
        "view_all_classes", "view_assessment", "add_assessment", "change_assessment",
        "view_mark", "add_mark", "change_mark", "view_homework", "add_homework", "view_notification",
    ],
    "Teacher": [
        "view_student", "view_classroom", "view_grade", "view_term", "view_subject",
        "view_assessment", "add_assessment", "change_assessment",
        "view_mark", "add_mark", "change_mark", "view_homework", "add_homework",
    ],
}


class Command(BaseCommand):
    help = "Create the Bursar, Teacher and School admin groups with their permissions."

    def handle(self, *args, **options):
        for name, codenames in ROLES.items():
            group, _ = Group.objects.get_or_create(name=name)
            perms = Permission.objects.filter(codename__in=codenames, content_type__app_label__in=["school", "fees", "academics", "notifications"])
            group.permissions.set(perms)
            if options["verbosity"]:
                self.stdout.write(self.style.SUCCESS(f"{name}: {perms.count()} permissions"))
