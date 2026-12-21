from django.core.management.base import BaseCommand
from django.utils import timezone

from boutique.models import Article


class Command(BaseCommand):
    help = "Ajoute deux articles de démonstration sans modifier les articles déjà présents."

    def handle(self, *args, **options):
        articles = [
            (
                "choisir-ordinateur-portable",
                "Comment choisir son ordinateur portable ?",
                "Trois critères à comparer selon ton usage : la mémoire, le stockage et l’autonomie.",
                "Pour un usage bureautique, fais la liste des applications que tu ouvres en même temps. "
                "Si tu fais de la retouche photo ou du montage, consulte les exigences des logiciels "
                "que tu comptes utiliser avant de choisir la mémoire et le processeur.\n\n"
                "Choisis la capacité de stockage selon la taille de tes fichiers et la place prise par "
                "tes applications. Si tu te déplaces souvent, compare aussi le poids, la taille de "
                "l’écran et l’autonomie constatée pour un usage proche du tien.",
            ),
            (
                "organiser-sauvegardes-photos",
                "Organiser la sauvegarde de ses photos",
                "Une méthode simple pour retrouver tes images et vérifier que tes copies sont lisibles.",
                "Classe tes photos par date et par projet. Utilise des noms de dossiers reconnaissables, "
                "comme « 2026-11-12 – Portraits studio ».\n\n"
                "Copie régulièrement tes dossiers sur un support distinct. Ouvre quelques fichiers "
                "depuis la copie pour vérifier qu’ils sont lisibles et, de temps en temps, "
                "essaie de restaurer un dossier entier.",
            ),
        ]
        for slug, title, excerpt, body in articles:
            Article.objects.get_or_create(slug=slug, defaults={
                "title": title, "excerpt": excerpt, "body": body, "published_at": timezone.now(),
            })
        self.stdout.write(self.style.SUCCESS("Articles de démonstration disponibles."))
