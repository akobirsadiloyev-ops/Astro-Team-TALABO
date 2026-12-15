from django.db import migrations, models

# is_active: talaba uchun test ochiqmi. Testi yo'q ko'nikmalar vakansiya talabi va demo natijada ishlatiladi.
SKILLS = [
    ("excel", "Excel", "cefr", True),
    ("electric", "Elektrik", "grade", True),
    ("english", "Ingliz tili", "cefr", False),
    ("computer", "Kompyuter", "cefr", False),
    ("1c", "1C", "cefr", False),
]


def create_skills(apps, schema_editor):
    Skill = apps.get_model("skills", "Skill")
    for code, name, scale, is_active in SKILLS:
        Skill.objects.update_or_create(code=code, defaults={"name": name, "scale": scale, "is_active": is_active})


class Migration(migrations.Migration):
    dependencies = [
        ("skills", "0001_initial"),
    ]

    operations = [
        migrations.AlterField(
            model_name="skill",
            name="is_active",
            field=models.BooleanField(default=True, verbose_name="test ochiq"),
        ),
        migrations.RunPython(create_skills, migrations.RunPython.noop),
    ]
