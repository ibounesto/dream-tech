from django.core.management.base import BaseCommand
from django.utils import timezone

from boutique.models import RequestQuota


class Command(BaseCommand):
    help = "Supprime les compteurs de sécurité expirés."

    def handle(self, *args, **options):
        count, _ = RequestQuota.objects.filter(expires_at__lte=timezone.now()).delete()
        self.stdout.write(f"{count} compteur(s) expiré(s) supprimé(s).")
