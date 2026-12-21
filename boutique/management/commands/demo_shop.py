from pathlib import Path

from django.core.files import File
from django.core.management.base import BaseCommand
from django.db import transaction

from boutique.models import Category, Product


PRODUCTS = [
    ("ordinateur-portable-14", "Ordinateur portable 14″", "Ordinateurs", "ordinateurs", 4250000, 8,
     "Un ordinateur compact pour le travail, les études et la navigation. Configuration de démonstration : 16 Go de RAM, SSD 512 Go."),
    ("smartphone-128", "Smartphone 128 Go", "Téléphones", "telephones", 1890000, 11,
     "Un smartphone avec 128 Go de stockage pour les applications, les photos et les vidéos."),
    ("casque-bluetooth", "Casque Bluetooth Studio", "Audio", "audio", 345000, 20,
     "Casque circum-aural sans fil avec arceau réglable et microphone intégré."),
    ("ssd-portable-1to", "SSD portable 1 To", "Accessoires", "accessoires", 795000, 12,
     "Stockage externe compact pour sauvegarder et transférer tes fichiers."),
    ("souris-sans-fil", "Souris sans fil", "Accessoires", "accessoires", 125000, 25,
     "Souris compacte conçue pour un usage quotidien, au bureau ou en déplacement."),
    ("batterie-externe", "Batterie externe 20 000 mAh", "Accessoires", "accessoires", 275000, 0,
     "Batterie externe pour recharger un téléphone ou des écouteurs en déplacement."),
]


class Command(BaseCommand):
    help = "Ajoute six produits fictifs. Conserve les produits déjà présents."

    @transaction.atomic
    def handle(self, *args, **options):
        images = Path(__file__).resolve().parents[2] / "static" / "boutique" / "demo"
        for index, (slug, name, label, category_slug, price, stock, description) in enumerate(PRODUCTS):
            category, _ = Category.objects.get_or_create(slug=category_slug, defaults={"name": label})
            product, created = Product.objects.get_or_create(slug=slug, defaults={
                "category": category, "name": name, "description": description,
                "price": price, "stock": stock, "featured": index < 3,
            })
            path = images / f"{slug}.webp"
            if created and path.is_file():
                with path.open("rb") as photo:
                    product.image.save(path.name, File(photo))
        self.stdout.write(self.style.SUCCESS("Catalogue de démonstration disponible."))
