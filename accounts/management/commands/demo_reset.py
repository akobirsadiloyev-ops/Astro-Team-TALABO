from django.core.management.base import BaseCommand

from accounts.demo import reset_demo


class Command(BaseCommand):
    help = "Demo ma'lumotni (is_demo) boshlang'ich holatga qaytaradi. Haqiqiy foydalanuvchilarga tegmaydi."

    def handle(self, *args, **options):
        for warning in reset_demo():
            self.stderr.write(self.style.WARNING(warning))
        self.stdout.write(self.style.SUCCESS("Demo qayta tiklandi."))
