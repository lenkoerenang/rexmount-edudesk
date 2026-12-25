from django.conf import settings

from .models import SchoolProfile, Term


def school_profile(request):
    if not request.user.is_authenticated:
        return {"school": SchoolProfile.get(), "currency": settings.CURRENCY}
    return {
        "school": SchoolProfile.get(),
        "current_term": Term.current(),
        "currency": settings.CURRENCY,
    }
