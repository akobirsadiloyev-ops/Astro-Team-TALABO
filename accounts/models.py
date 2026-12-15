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


class Credential(models.Model):
    """Haqiqiy foydalanuvchining login va paroli. Parol faqat Django xeshi ko'rinishida saqlanadi.

    Demo kirish (IdentityProvider, CompanyRegistry) bunga tegmaydi. OneID ulanganda talaba
    shu yozuvsiz, Student.external_id orqali kiradi.
    """

    ROLE_STUDENT = "student"
    ROLE_EMPLOYER = "employer"
    ROLE_CHOICES = [(ROLE_STUDENT, "talaba"), (ROLE_EMPLOYER, "ish beruvchi")]

    role = models.CharField("rol", max_length=10, choices=ROLE_CHOICES)
    # Talaba: taxallus, kichik harfda. Ish beruvchi: 9 xonali STIR.
    login = models.CharField("login", max_length=254)
    # Talaba: PIN, ish beruvchi: parol. Ikkalasi ham faqat Django xeshi ko'rinishida.
    password = models.CharField("parol xeshi", max_length=128)
    student = models.OneToOneField(Student, verbose_name="talaba", on_delete=models.CASCADE, null=True, blank=True, related_name="credential")
    employer = models.OneToOneField(Employer, verbose_name="ish beruvchi", on_delete=models.CASCADE, null=True, blank=True, related_name="credential")
    created_at = models.DateTimeField("yaratilgan", auto_now_add=True)
    last_login_at = models.DateTimeField("oxirgi kirish", null=True, blank=True)

    class Meta:
        verbose_name = "login va parol"
        verbose_name_plural = "loginlar"
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["role", "login"], name="unique_role_login"),
            models.CheckConstraint(
                condition=(
                    models.Q(role="student", student__isnull=False, employer__isnull=True)
                    | models.Q(role="employer", employer__isnull=False, student__isnull=True)
                ),
                name="credential_has_one_owner",
            ),
        ]

    def __str__(self):
        return f"{self.get_role_display()}: {self.login}"

    @property
    def owner(self):
        return self.student if self.role == self.ROLE_STUDENT else self.employer


class FailedLogin(models.Model):
    """Noto'g'ri parol urinishi: brute-force himoyasi uchun qisqa oynada sanaladi.

    Login ochiq saqlanmaydi, faqat uning SHA-256 xeshi. Eski yozuvlar o'zi o'chiriladi.
    """

    role = models.CharField("rol", max_length=10)
    login_hash = models.CharField("login xeshi", max_length=64, db_index=True)
    ip = models.GenericIPAddressField("IP", null=True, blank=True, db_index=True)
    created_at = models.DateTimeField("qachon", auto_now_add=True, db_index=True)

    class Meta:
        verbose_name = "noto'g'ri kirish urinishi"
        verbose_name_plural = "noto'g'ri kirish urinishlari"
