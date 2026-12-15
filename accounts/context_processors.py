from django.conf import settings

from integrations.company import get_company_registry
from integrations.identity import get_identity_provider

from .session import current


def roles(request):
    return {
        "current_student": current(request, "student"),
        "current_employer": current(request, "employer"),
        "current_proctor": current(request, "proctor"),
        "demo_mode": get_identity_provider().is_demo or get_company_registry().is_demo,
        "contact_email": settings.CONTACT_EMAIL,
        "contact_telegram": settings.CONTACT_TELEGRAM,
        # Kalit .env da bo'lsa True. Kalit yo'q bo'lsa sahifa buni ochiq aytadi, soxta natija ko'rsatmaydi.
        "ai_enabled": bool(settings.ANTHROPIC_API_KEY),
    }
