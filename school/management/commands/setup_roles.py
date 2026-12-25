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
    ],
}


class Command(BaseCommand):
    help = "Create the Bursar and School admin groups with their permissions."

    def handle(self, *args, **options):
        for name, codenames in ROLES.items():
            group, _ = Group.objects.get_or_create(name=name)
            perms = Permission.objects.filter(codename__in=codenames, content_type__app_label__in=["school", "fees"])
            group.permissions.set(perms)
            self.stdout.write(self.style.SUCCESS(f"{name}: {perms.count()} permissions"))
