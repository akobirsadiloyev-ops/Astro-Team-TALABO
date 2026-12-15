from django.db import models


class Student(models.Model):
    # IdentityProvider beradigan ID: demo'da "demo-dilnoza", keyin OneID.
    external_id = models.CharField("tashqi ID", max_length=64, unique=True, null=True, blank=True)
    full_name = models.CharField("ism", max_length=120)
    region = models.CharField("viloyat", max_length=80, blank=True)
    graduation_year = models.PositiveSmallIntegerField("bitirgan yili", null=True, blank=True)
    is_demo = models.BooleanField("demo", default=False, db_index=True)
    created_at = models.DateTimeField("yaratilgan", auto_now_add=True)

    class Meta:
        verbose_name = "talaba"
        verbose_name_plural = "talabalar"
        ordering = ["full_name"]

    def __str__(self):
        return self.full_name


class Employer(models.Model):
    name = models.CharField("korxona", max_length=160)
    stir = models.CharField("STIR", max_length=9, unique=True)
    region = models.CharField("viloyat", max_length=80, blank=True)
    is_demo = models.BooleanField("demo", default=False, db_index=True)
    created_at = models.DateTimeField("yaratilgan", auto_now_add=True)

    class Meta:
        verbose_name = "ish beruvchi"
        verbose_name_plural = "ish beruvchilar"
        ordering = ["name"]

    def __str__(self):
        return f"{self.name} ({self.stir})"


class Proctor(models.Model):
    external_id = models.CharField("tashqi ID", max_length=64, unique=True, null=True, blank=True)
    full_name = models.CharField("ism", max_length=120)
    university = models.CharField("OTM", max_length=160)

    class Meta:
        verbose_name = "OTM nazoratchisi"
        verbose_name_plural = "OTM nazoratchilari"
        ordering = ["full_name"]

    def __str__(self):
        return f"{self.full_name}, {self.university}"
