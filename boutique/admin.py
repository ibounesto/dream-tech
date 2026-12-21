from django import forms
from django.contrib import admin, messages
from django.contrib.auth.admin import GroupAdmin, UserAdmin
from django.contrib.auth.models import Group, User
from django.db import models, transaction
from django.core.exceptions import PermissionDenied
from django.http import Http404, HttpResponseNotAllowed
from django.shortcuts import redirect
from django.template.response import TemplateResponse
from django.urls import path, reverse
from django.utils.html import format_html
from django.utils import timezone

from allauth.account.admin import EmailAddressAdmin
from allauth.account.models import EmailAddress
from allauth.socialaccount.admin import SocialAccountAdmin
from allauth.socialaccount.models import SocialAccount, SocialApp, SocialToken

from .models import Article, Category, DeliveryZone, Order, OrderLine, Product, Promotion, ReturnRequest, ShopPage
from .security import SafeImageField
from .services import ORDER_TRANSITIONS, advance_order
from .templatetags.shop import gnf

admin.site.site_header = "DREAM TECH · Administration"
admin.site.site_title = "Administration DREAM TECH"
admin.site.index_title = "Gestion de la boutique"


class AccountPermissionsAdmin:
    # Editing users and groups can grant administrator privileges.
    def has_module_permission(self, request):
        return request.user.is_superuser

    def has_view_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_add_permission(self, request):
        return request.user.is_superuser

    def has_change_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser


admin.site.unregister(User)
admin.site.unregister(Group)


@admin.register(User)
class ShopUserAdmin(AccountPermissionsAdmin, UserAdmin):
    pass


@admin.register(Group)
class ShopGroupAdmin(AccountPermissionsAdmin, GroupAdmin):
    pass


for managed_model in (EmailAddress, SocialAccount, SocialApp, SocialToken):
    admin.site.unregister(managed_model)


@admin.register(EmailAddress)
class ShopEmailAddressAdmin(AccountPermissionsAdmin, EmailAddressAdmin):
    pass


@admin.register(SocialAccount)
class ShopSocialAccountAdmin(AccountPermissionsAdmin, SocialAccountAdmin):
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "slug")
    prepopulated_fields = {"slug": ("name",)}


class StockFilter(admin.SimpleListFilter):
    title = "disponibilité"
    parameter_name = "disponibilite"

    def lookups(self, request, model_admin):
        return (("disponible", "En stock"), ("rupture", "En rupture"))

    def queryset(self, request, queryset):
        if self.value() == "disponible":
            return queryset.filter(stock__gt=0)
        if self.value() == "rupture":
            return queryset.filter(stock=0)
        return queryset


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    formfield_overrides = {models.ImageField: {'form_class': SafeImageField}}
    list_display = ("thumbnail", "name", "category", "display_price", "stock",
                    "active", "featured", "open_detail")
    list_display_links = ("name",)
    list_filter = ("category", "active", StockFilter, "featured")
    list_select_related = ("category",)
    search_fields = ("name", "slug", "description")
    prepopulated_fields = {"slug": ("name",)}
    fieldsets = (
        ("Fiche produit", {"fields": ("name", "slug", "category", "description", "image", "variant_group", "variant_label")}),
        ("Prix et inventaire", {"fields": ("price", "stock")}),
        ("Visibilité dans la boutique", {"fields": ("active", "featured")}),
    )
    actions = ("hide_products", "show_products")

    def get_urls(self):
        urls = [
            path("<int:product_id>/fiche/", self.admin_site.admin_view(self.detail_view),
                 name="boutique_product_detail"),
        ]
        return urls + super().get_urls()

    def detail_view(self, request, product_id):
        if not self.has_view_or_change_permission(request):
            raise PermissionDenied
        product = self.get_object(request, str(product_id))
        if product is None:
            raise Http404
        if not self.has_view_or_change_permission(request, product):
            raise PermissionDenied
        return TemplateResponse(request, "admin/boutique/product/detail.html", {
            **self.admin_site.each_context(request),
            "title": product.name,
            "opts": self.model._meta,
            "product": product,
            "can_change": self.has_change_permission(request, product),
            "can_delete": self.has_delete_permission(request, product),
        })

    def save_model(self, request, obj, form, change):
        if not change:
            super().save_model(request, obj, form, change)
            return
        # Modifier la description ne doit pas écraser un stock changé par une commande.
        fields = form.changed_data
        if fields:
            obj.save(update_fields=fields)

    @admin.display(description="Photo")
    def thumbnail(self, product):
        if product.image:
            return format_html(
                '<img src="{}" alt="" width="48" height="40" loading="lazy" '
                'style="object-fit:cover;border-radius:4px">',
                product.image.url,
            )
        return None

    @admin.display(description="Prix", ordering="price")
    def display_price(self, product):
        return gnf(product.price)

    @admin.display(description="Fiche")
    def open_detail(self, product):
        url = reverse("admin:boutique_product_detail", args=[product.pk])
        return format_html('<a href="{}" aria-label="Consulter {}">Consulter</a>', url, product.name)

    @admin.action(description="Masquer dans la boutique", permissions=["change"])
    def hide_products(self, request, queryset):
        count = queryset.filter(active=True).update(active=False)
        self.message_user(request, f"{count} produit(s) masqué(s).")

    @admin.action(description="Afficher dans la boutique", permissions=["change"])
    def show_products(self, request, queryset):
        count = queryset.filter(active=False).update(active=True)
        self.message_user(request, f"{count} produit(s) affiché(s).")


class OrderLineInline(admin.TabularInline):
    model = OrderLine
    fields = ("product", "name", "quantity", "price_gnf", "line_total")
    readonly_fields = fields

    @admin.display(description="Prix unitaire")
    def price_gnf(self, line):
        return gnf(line.unit_price)

    @admin.display(description="Total")
    def line_total(self, line):
        return gnf(line.total)
    extra = 0
    can_delete = False

    def has_add_permission(self, request, obj=None):
        return False


S = Order.Status
ORDER_ACTION_LABELS = {
    S.PREPARING: "Mettre en préparation",
    S.SHIPPED: "Marquer comme expédiée",
    S.DELIVERED: "Marquer comme livrée",
    S.CANCELED: "Annuler et rétablir le stock",
}


def status_action(target, label):
    @admin.action(description=label, permissions=["change"])
    def change_status(modeladmin, request, queryset):
        count = sum(advance_order(pk, target, request.user) for pk in queryset.values_list("pk", flat=True))
        modeladmin.message_user(request, f"{count} commande(s) mise(s) à jour.")
    change_status.__name__ = f"status_{target}"
    return change_status


class OrderOperationsForm(forms.Form):
    tracking_number = forms.CharField(label="Numéro de suivi", max_length=100, required=False)
    paid = forms.BooleanField(label="Confirmer l’encaissement à la livraison", required=False)
    refunded_amount = forms.IntegerField(label="Total déjà remboursé en GNF", min_value=0)


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    change_form_template = "admin/boutique/order/change_form.html"
    list_display = ("reference", "name", "city", "total_gnf", "status", "created_at")
    list_filter = ("status", "created_at", "paid_at")
    date_hierarchy = "created_at"
    search_fields = ("reference", "name", "email", "phone", "city")
    fieldsets = (
        ("Commande", {"fields": ("reference", "status", "created_at", "user", "tracking_number")}),
        ("Client et livraison", {"fields": ("name", "email", "phone", "city", "address")}),
        ("Paiement à la livraison", {"fields": ("subtotal_gnf", "discount_gnf", "delivery_gnf", "total_gnf", "paid_at", "refund_gnf")}),
    )
    readonly_fields = ("reference", "user", "name", "email", "phone", "city", "address",
                       "subtotal_gnf", "discount_gnf", "delivery_gnf", "total_gnf", "status", "created_at",
                       "paid_at", "refund_gnf", "tracking_number")
    inlines = (OrderLineInline,)
    actions = tuple(status_action(target, label) for target, label in ORDER_ACTION_LABELS.items())

    @admin.display(description="Sous-total")
    def subtotal_gnf(self, order):
        return gnf(order.subtotal)

    @admin.display(description="Remise")
    def discount_gnf(self, order):
        return gnf(order.discount)

    @admin.display(description="Remboursé")
    def refund_gnf(self, order):
        return gnf(order.refunded_amount)

    @admin.display(description="Livraison")
    def delivery_gnf(self, order):
        return gnf(order.delivery_fee)

    @admin.display(description="Total")
    def total_gnf(self, order):
        return gnf(order.total)

    def get_urls(self):
        urls = [
            path("<int:order_id>/statut/<str:target>/", self.admin_site.admin_view(self.transition_view),
                 name="boutique_order_transition"),
            path("<int:order_id>/operations/", self.admin_site.admin_view(self.operations_view),
                 name="boutique_order_operations"),
        ]
        return urls + super().get_urls()

    def change_view(self, request, object_id, form_url="", extra_context=None):
        if request.method not in ("GET", "HEAD"):
            return HttpResponseNotAllowed(["GET", "HEAD"])
        return super().change_view(request, object_id, form_url, extra_context)

    def render_change_form(self, request, context, add=False, change=False, form_url="", obj=None):
        if obj is not None:
            context["can_manage_order"] = self.has_change_permission(request, obj)
            context["status_events"] = obj.status_events.select_related("actor")
            context["status_actions"] = [
                (target, ORDER_ACTION_LABELS[target])
                for target, previous in ORDER_TRANSITIONS.items()
                if obj.status in previous and self.has_change_permission(request, obj)
            ]
        return super().render_change_form(request, context, add, change, form_url, obj)

    def operations_view(self, request, order_id):
        if request.method not in ("GET", "POST"):
            return HttpResponseNotAllowed(["GET", "POST"])
        if not self.has_change_permission(request):
            raise PermissionDenied
        order = self.get_object(request, str(order_id))
        if order is None:
            raise Http404
        if not self.has_change_permission(request, order):
            raise PermissionDenied
        form = OrderOperationsForm(request.POST if request.method == "POST" else None, initial={
            "tracking_number": order.tracking_number,
            "refunded_amount": order.refunded_amount,
        })
        if request.method == "POST" and form.is_valid():
            with transaction.atomic():
                order = Order.objects.select_for_update().get(pk=order.pk)
                data = form.cleaned_data.copy()
                if data["paid"] and order.status != S.DELIVERED:
                    form.add_error("paid", "Confirme l’encaissement après la livraison.")
                if not order.refunded_amount <= data["refunded_amount"] <= order.total:
                    form.add_error("refunded_amount", "Le remboursement cumulé doit être compris entre le montant déjà enregistré et le total.")
                if data["refunded_amount"] and not (order.paid_at or data["paid"]):
                    form.add_error("refunded_amount", "La commande doit d’abord être encaissée.")
                if not form.errors:
                    order.tracking_number = data["tracking_number"]
                    order.refunded_amount = data["refunded_amount"]
                    if data["paid"] and order.paid_at is None:
                        order.paid_at = timezone.now()
                    order.save(update_fields=["tracking_number", "refunded_amount", "paid_at"])
                    self.log_change(request, order, "Suivi, encaissement ou remboursement mis à jour.")
                    self.message_user(request, "Opérations enregistrées.", messages.SUCCESS)
                    return redirect("admin:boutique_order_change", order.pk)
        return TemplateResponse(request, "admin/boutique/order/operations.html", {
            **self.admin_site.each_context(request), "title": "Suivi et encaissement",
            "order": order, "form": form,
        })

    def transition_view(self, request, order_id, target):
        if request.method not in ("GET", "POST"):
            return HttpResponseNotAllowed(["GET", "POST"])
        if not self.has_change_permission(request):
            raise PermissionDenied
        order = self.get_object(request, str(order_id))
        if order is None or target not in ORDER_TRANSITIONS:
            raise Http404
        if not self.has_change_permission(request, order):
            raise PermissionDenied
        if request.method == "POST":
            if advance_order(order.pk, target, request.user):
                self.message_user(request, f"Commande mise à jour : {S(target).label}.", messages.SUCCESS)
            else:
                self.message_user(request, "Ce changement de statut est indisponible.", messages.WARNING)
            return redirect("admin:boutique_order_change", order.pk)
        if order.status not in ORDER_TRANSITIONS[target]:
            raise Http404
        return TemplateResponse(request, "admin/boutique/order/transition.html", {
            **self.admin_site.each_context(request),
            "title": ORDER_ACTION_LABELS[target],
            "order": order,
            "target_label": S(target).label,
            "restocks": target == S.CANCELED,
        })

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Article)
class ArticleAdmin(admin.ModelAdmin):
    formfield_overrides = {models.ImageField: {'form_class': SafeImageField}}
    list_display = ("title", "publication_status", "published_at")
    list_filter = ("published_at",)
    search_fields = ("title", "excerpt", "body")
    prepopulated_fields = {"slug": ("title",)}
    actions = ("publish", "unpublish")

    @admin.display(description="Statut")
    def publication_status(self, article):
        if article.published_at is None:
            return "Brouillon"
        return "Publié" if article.published_at <= timezone.now() else "Programmé"

    @admin.action(description="Publier maintenant", permissions=["change"])
    def publish(self, request, queryset):
        now = timezone.now()
        count = queryset.exclude(published_at__lte=now).update(published_at=now)
        self.message_user(request, f"{count} article(s) publié(s).")

    @admin.action(description="Repasser en brouillon", permissions=["change"])
    def unpublish(self, request, queryset):
        count = queryset.filter(published_at__isnull=False).update(published_at=None)
        self.message_user(request, f"{count} article(s) remis en brouillon.")


@admin.register(DeliveryZone)
class DeliveryZoneAdmin(admin.ModelAdmin):
    list_display = ("name", "fee", "active")
    list_filter = ("active",)

    def has_delete_permission(self, request, obj=None):
        # Désactiver une zone conserve le mode de livraison par zone.
        return False


class PromotionForm(forms.ModelForm):
    def clean_code(self):
        return self.cleaned_data["code"].lower()


@admin.register(Promotion)
class PromotionAdmin(admin.ModelAdmin):
    form = PromotionForm
    list_display = ("code", "percent", "active", "ends_at")
    list_filter = ("active",)

@admin.register(ShopPage)
class ShopPageAdmin(admin.ModelAdmin):
    list_display = ("kind", "published")
    list_filter = ("published",)


@admin.register(ReturnRequest)
class ReturnRequestAdmin(admin.ModelAdmin):
    list_display = ("order", "status", "created_at")
    list_filter = ("status",)
    readonly_fields = ("order", "reason", "created_at")

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
