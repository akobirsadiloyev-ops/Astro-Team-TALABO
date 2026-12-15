"""Uch rol bitta brauzer sessiyasida alohida saqlanadi: student_id, employer_id, proctor_id.

Bir rol chiqsa, qolgan ikkitasi sessiyada qoladi. Shuning uchun session.flush() ishlatilmaydi.
"""

from functools import wraps

from django.shortcuts import redirect

from .models import Employer, Proctor, Student

ROLES = {
    "student": ("student_id", Student, "accounts:student_login"),
    "employer": ("employer_id", Employer, "accounts:employer_login"),
    "proctor": ("proctor_id", Proctor, "accounts:proctor_login"),
}


def login_role(request, role, obj):
    key = ROLES[role][0]
    request.session.cycle_key()
    request.session[key] = obj.pk


def logout_role(request, role):
    request.session.pop(ROLES[role][0], None)


def current(request, role):
    """Sessiyadagi shu rol egasi. Har so'rovda bir marta o'qiladi."""
    cache_attr = f"_current_{role}"
    if not hasattr(request, cache_attr):
        key, model, _ = ROLES[role]
        pk = request.session.get(key)
        obj = model.objects.filter(pk=pk).first() if pk else None
        if pk and obj is None:
            # Demo qayta boshlanganda yozuv o'chgan bo'lishi mumkin.
            request.session.pop(key, None)
        setattr(request, cache_attr, obj)
    return getattr(request, cache_attr)


def role_required(role):
    """Rol kirmagan bo'lsa, shu rolning kirish sahifasiga yuboradi va obyektni view'ga beradi."""

    def decorator(view):
        @wraps(view)
        def wrapper(request, *args, **kwargs):
            obj = current(request, role)
            if obj is None:
                return redirect(ROLES[role][2])
            return view(request, obj, *args, **kwargs)

        return wrapper

    return decorator
