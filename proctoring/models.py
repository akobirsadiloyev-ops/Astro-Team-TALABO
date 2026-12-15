from django.core.exceptions import PermissionDenied
from django.db import models


class ProctorSession(models.Model):
    proctor = models.ForeignKey("accounts.Proctor", verbose_name="nazoratchi", on_delete=models.PROTECT, related_name="sessions")
    room = models.CharField("xona", max_length=80)
    # 6 xonali kod shu sirdan har 60 soniyada hisoblanadi (3-bosqich).
    secret = models.CharField("sir", max_length=64)
    ip = models.GenericIPAddressField("public IP")
    opened_at = models.DateTimeField("ochilgan", auto_now_add=True)
    closed_at = models.DateTimeField("yopilgan", null=True, blank=True)

    class Meta:
        verbose_name = "OTM seansi"
        verbose_name_plural = "OTM seanslari"
        ordering = ["-opened_at"]

    def __str__(self):
        return f"{self.room} · {self.proctor.full_name} · {self.opened_at:%d.%m.%Y %H:%M}"


class AuditLog(models.Model):
    """Jurnal: kim, qachon, nima qildi. Faqat qo'shiladi, o'zgartirilmaydi va o'chirilmaydi."""

    actor = models.CharField("kim", max_length=160)
    action = models.CharField("amal", max_length=80)
    object = models.CharField("obyekt", max_length=200, blank=True)
    created_at = models.DateTimeField("qachon", auto_now_add=True, db_index=True)

    class Meta:
        verbose_name = "jurnal yozuvi"
        verbose_name_plural = "jurnal"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.created_at:%d.%m.%Y %H:%M:%S} · {self.actor} · {self.action}"

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise PermissionDenied("Jurnal yozuvini o'zgartirib bo'lmaydi")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise PermissionDenied("Jurnal yozuvini o'chirib bo'lmaydi")

    @classmethod
    def record(cls, actor, action, obj=""):
        return cls.objects.create(actor=str(actor)[:160], action=action[:80], object=str(obj)[:200])
