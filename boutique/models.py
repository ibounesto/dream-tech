import uuid

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone


class Category(models.Model):
    name = models.CharField("nom", max_length=80)
    slug = models.SlugField(unique=True)

    class Meta:
        ordering = ["name"]
        verbose_name = "catégorie"

    def __str__(self):
        return self.name


class Product(models.Model):
    category = models.ForeignKey(Category, on_delete=models.PROTECT, verbose_name="catégorie")
    name = models.CharField("nom", max_length=140)
    slug = models.SlugField(unique=True)
    description = models.TextField("description")
    price = models.PositiveIntegerField("prix en GNF", validators=[MinValueValidator(1)])
    stock = models.PositiveIntegerField("stock")
    image = models.ImageField("photo", upload_to="produits/%Y/%m/", blank=True)
    active = models.BooleanField("visible", default=True)
    featured = models.BooleanField("mis en avant", default=False)
    variant_group = models.CharField("groupe de variantes", max_length=80, blank=True, db_index=True)
    variant_label = models.CharField("nom de variante", max_length=80, blank=True)

    class Meta:
        ordering = ["-featured", "-pk"]
        verbose_name = "produit"

    def __str__(self):
        return self.name


class Order(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Reçue"
        PREPARING = "preparing", "En préparation"
        SHIPPED = "shipped", "Expédiée"
        DELIVERED = "delivered", "Livrée"
        CANCELED = "canceled", "Annulée"

    reference = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    checkout_key = models.UUIDField(unique=True, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    name = models.CharField("nom complet", max_length=120)
    email = models.EmailField("e-mail")
    phone = models.CharField("téléphone", max_length=25)
    city = models.CharField("ville ou commune", max_length=80)
    address = models.TextField("quartier et adresse", max_length=300)
    subtotal = models.PositiveBigIntegerField("sous-total")
    delivery_fee = models.PositiveIntegerField("livraison")
    discount = models.PositiveBigIntegerField("remise", default=0)
    promo_code = models.CharField("code promotionnel", max_length=32, blank=True)
    paid_at = models.DateTimeField("encaissement le", null=True, blank=True)
    refunded_amount = models.PositiveBigIntegerField("remboursé en GNF", default=0)
    tracking_number = models.CharField("numéro de suivi", max_length=100, blank=True)
    status = models.CharField("statut", max_length=12, choices=Status, default=Status.PENDING)
    created_at = models.DateTimeField("date", auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "commande"

    @property
    def total(self):
        return self.subtotal + self.delivery_fee - self.discount

    def __str__(self):
        return str(self.reference)


class OrderLine(models.Model):
    order = models.ForeignKey(Order, related_name="lines", on_delete=models.CASCADE)
    product = models.ForeignKey(Product, on_delete=models.PROTECT)
    name = models.CharField("produit", max_length=140)
    quantity = models.PositiveIntegerField("quantité")
    unit_price = models.PositiveIntegerField("prix unitaire")

    class Meta:
        verbose_name = "ligne de commande"

    @property
    def total(self):
        return self.quantity * self.unit_price


class ArticleQuerySet(models.QuerySet):
    def published(self):
        return self.filter(published_at__lte=timezone.now())


class Article(models.Model):
    title = models.CharField("titre", max_length=180)
    slug = models.SlugField("adresse de l’article", max_length=180, unique=True)
    excerpt = models.CharField("résumé", max_length=280)
    body = models.TextField("contenu")
    cover = models.ImageField("illustration", upload_to="blog/%Y/%m/", blank=True)
    published_at = models.DateTimeField("date de publication", blank=True, null=True, db_index=True,
                                        help_text="Laisse vide pour conserver un brouillon.")

    objects = ArticleQuerySet.as_manager()

    class Meta:
        ordering = ["-published_at", "-pk"]
        verbose_name = "article de blog"

    def __str__(self):
        return self.title


class OrderStatusEvent(models.Model):
    order = models.ForeignKey(Order, related_name="status_events", on_delete=models.CASCADE)
    previous_status = models.CharField(max_length=12, choices=Order.Status)
    status = models.CharField(max_length=12, choices=Order.Status)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "pk"]
        verbose_name = "changement de statut"


class RequestQuota(models.Model):
    key = models.CharField(max_length=64, primary_key=True)
    count = models.PositiveIntegerField(default=0)
    expires_at = models.DateTimeField(db_index=True)


class DeliveryZone(models.Model):
    name = models.CharField("zone / ville", max_length=80, unique=True)
    fee = models.PositiveIntegerField("livraison en GNF")
    active = models.BooleanField("desservie", default=True)

    class Meta:
        ordering = ["name"]
        verbose_name = "zone de livraison"
        verbose_name_plural = "zones de livraison"

    def __str__(self):
        return self.name


class Promotion(models.Model):
    code = models.SlugField("code", max_length=32, unique=True)
    percent = models.PositiveSmallIntegerField("remise en %", validators=[MinValueValidator(1), MaxValueValidator(100)])
    active = models.BooleanField("active", default=True)
    ends_at = models.DateTimeField("expiration", null=True, blank=True)

    def __str__(self):
        return self.code


class ShopPage(models.Model):
    class Kind(models.TextChoices):
        CONTACT = "contact", "Contact"
        TERMS = "conditions", "Conditions de vente"
        PRIVACY = "confidentialite", "Confidentialité"
        RETURNS = "retours", "Livraison et retours"

    kind = models.CharField("page", max_length=20, choices=Kind, unique=True)
    body = models.TextField("contenu")
    published = models.BooleanField("publiée", default=False)

    class Meta:
        verbose_name = "page commerciale"

    def __str__(self):
        return self.get_kind_display()


class ReturnRequest(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Reçue"
        ACCEPTED = "accepted", "Acceptée"
        REJECTED = "rejected", "Refusée"
        CLOSED = "closed", "Traitée"

    order = models.OneToOneField(Order, related_name="return_request", on_delete=models.PROTECT)
    reason = models.TextField("motif", max_length=1000)
    status = models.CharField("statut", max_length=10, choices=Status, default=Status.PENDING)
    response = models.TextField("réponse au client", blank=True, max_length=1000)
    created_at = models.DateTimeField("date", auto_now_add=True)

    class Meta:
        verbose_name = "demande de retour"
        verbose_name_plural = "demandes de retour"
