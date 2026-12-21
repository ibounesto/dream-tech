import uuid

from django import forms
from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import IntegrityError
from django.db.models import Q
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST

from .forms import CheckoutForm, ProfileForm, QuantityForm, ReturnForm
from .models import Article, Category, DeliveryZone, Order, Product, ReturnRequest, ShopPage
from .services import StockChanged, active_promotions, cart_rows, place_order
from .receipts import order_pdf


def catalog(request):
    categories = Category.objects.filter(product__active=True).distinct()
    products = Product.objects.filter(active=True).select_related("category")
    search = request.GET.get("q", "").strip()[:120]
    category = request.GET.get("categorie", "")
    sort = request.GET.get("tri", "")
    if search:
        products = products.filter(Q(name__icontains=search) | Q(description__icontains=search))
    if category:
        products = products.filter(category__slug=category)
    if sort in ("prix", "-prix"):
        products = products.order_by("price" if sort == "prix" else "-price", "pk")
    page = Paginator(products, 12).get_page(request.GET.get("page"))
    query = request.GET.copy()
    query.pop("page", None)
    return render(request, "boutique/catalog.html", {
        "categories": categories, "page": page, "search": search, "category": category,
        "sort": sort, "query": query.urlencode(), "show_hero": not (search or category or sort or page.number > 1),
    })


def product_detail(request, slug):
    product = get_object_or_404(Product.objects.select_related("category"), slug=slug, active=True)
    variants = Product.objects.none()
    if product.variant_group:
        variants = Product.objects.filter(active=True, variant_group=product.variant_group).order_by("variant_label", "pk")
    return render(request, "boutique/product.html", {"product": product, "variants": variants})


def cart_page(request):
    cart = request.session.get("cart", {})
    rows = cart_rows(cart)
    available_ids = {str(row["product"].pk) for row in rows}
    if available_ids != set(cart):
        save_cart(request, {key: qty for key, qty in cart.items() if key in available_ids})
        messages.info(request, "Les articles retirés du catalogue ont été supprimés du panier.")
    return render(request, "boutique/cart.html", {"rows": rows, "subtotal": sum(row["total"] for row in rows)})


def save_cart(request, cart):
    request.session["cart"] = cart
    request.session.pop("checkout_quote", None)


@require_POST
def cart_change(request, product_id):
    cart = request.session.get("cart", {}).copy()
    key = str(product_id)
    action = request.POST.get("action")
    if action == "remove":
        cart.pop(key, None)
        save_cart(request, cart)
        return redirect("cart")
    if action not in ("add", "update"):
        raise Http404
    product = get_object_or_404(Product, pk=product_id, active=True)
    form = QuantityForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Choisis une quantité entre 1 et 99.")
        return redirect("cart")
    quantity = form.cleaned_data["quantity"]
    if action == "add":
        quantity += cart.get(key, 0)
    if quantity > min(product.stock, 99):
        messages.error(request, f"Quantité indisponible pour {product.name}. Stock actuel : {product.stock}.")
        return redirect("cart")
    cart[key] = quantity
    save_cart(request, cart)
    messages.success(request, "Panier mis à jour.")
    return redirect("cart")


@never_cache
def checkout(request):
    cart = request.session.get("cart", {})
    quote = request.session.get("checkout_quote")
    if request.method == "POST":
        submitted_key = request.POST.get("key", "")
        if submitted_key and submitted_key == request.session.get("last_checkout_key"):
            return redirect("order_detail", reference=request.session["last_order"])
    if not cart:
        return redirect("cart")

    rows = cart_rows(cart)
    prices = {str(row["product"].pk): row["product"].price for row in rows}
    if len(rows) != len(cart) or any(row["quantity"] > row["product"].stock for row in rows):
        messages.error(request, "Le stock a changé. Mets ton panier à jour pour continuer.")
        return redirect("cart")
    zones = DeliveryZone.objects.filter(active=True)
    zones_configured = DeliveryZone.objects.exists()
    selected_zone = request.GET.get("zone", "")
    zone = zones.filter(pk=int(selected_zone)).first() if selected_zone.isascii() and selected_zone.isdecimal() and len(selected_zone) <= 18 else None
    promo_code = request.GET.get("promo", "").strip().lower()[:32]
    promotion = active_promotions().filter(code=promo_code).first() if promo_code else None
    delivery_fee = zone.fee if zone else settings.DELIVERY_FEE
    subtotal = sum(row["total"] for row in rows)
    discount = subtotal * promotion.percent // 100 if promotion else 0
    can_confirm = (zone is not None or not zones_configured) and (promotion is not None or not promo_code)
    current_quote = {
        "cart": cart, "prices": prices, "delivery_fee": delivery_fee,
        "zone": zone.pk if zone else None, "promo": promotion.code if promotion else "", "discount": discount,
    }
    if not quote or any(quote.get(k) != v for k, v in current_quote.items()):
        quote = {**current_quote, "key": str(uuid.uuid4())}
        request.session["checkout_quote"] = quote

    initial = {"key": quote["key"]}
    if request.user.is_authenticated:
        initial.update(email=request.user.email, name=request.user.get_full_name())
    if zone:
        initial["city"] = zone.name
    form = CheckoutForm(request.POST if request.method == "POST" else None, initial=initial)
    if zone:
        form.fields["city"].disabled = True
        form.fields["city"].widget = forms.HiddenInput()
    if request.method == "POST" and can_confirm and form.is_valid():
        details = form.cleaned_data.copy()
        key = details.pop("key")
        if str(key) != quote["key"]:
            messages.info(request, "Le panier a changé. Vérifie le récapitulatif avant de confirmer.")
            return redirect(request.get_full_path())
        try:
            order = place_order(
                key=key, user=request.user, cart=cart, expected=prices,
                details=details, delivery_fee=delivery_fee, zone_id=zone.pk if zone else None, promotion=promotion,
            )
        except StockChanged:
            messages.error(request, "Les prix ou le stock ont changé. Vérifie ton panier.")
            return redirect("cart")
        except IntegrityError:
            order = Order.objects.filter(checkout_key=key).first()
            if order is None:
                raise
        save_cart(request, {})
        request.session["last_checkout_key"] = str(key)
        request.session["last_order"] = str(order.reference)
        guest_orders = request.session.get("guest_orders", [])
        if order.user_id is None and str(order.reference) not in guest_orders:
            request.session["guest_orders"] = [*guest_orders, str(order.reference)]
        messages.success(request, "Commande reçue. Merci pour ton achat !")
        return redirect("order_detail", reference=order.reference)

    return render(request, "boutique/checkout.html", {
        "form": form, "rows": rows, "subtotal": subtotal,
        "fee": delivery_fee, "total": subtotal + delivery_fee - discount, "discount": discount,
        "zones": zones, "zone": zone, "zones_configured": zones_configured,
        "promo_code": promo_code, "promotion": promotion, "can_confirm": can_confirm,
    })


@login_required
@never_cache
def orders(request):
    return render(request, "boutique/orders.html", {"orders": Order.objects.filter(user=request.user)})


def accessible_order(request, reference):
    order = get_object_or_404(Order.objects.prefetch_related("lines"), reference=reference)
    owns_order = request.user.is_authenticated and order.user_id == request.user.pk
    guest_access = order.user_id is None and str(reference) in request.session.get("guest_orders", [])
    if not (owns_order or guest_access):
        raise Http404
    return order


@never_cache
def order_detail(request, reference):
    order = accessible_order(request, reference)
    return render(request, "boutique/order.html", {"order": order, "status_events": order.status_events.all()})


@never_cache
def download_order(request, reference):
    order = accessible_order(request, reference)
    return FileResponse(order_pdf(order), as_attachment=True, filename=f"commande-{order.reference}.pdf")


@require_POST
def request_return(request, reference):
    order = accessible_order(request, reference)
    if order.status != Order.Status.DELIVERED:
        raise Http404
    form = ReturnForm(request.POST)
    if form.is_valid():
        _, created = ReturnRequest.objects.get_or_create(
            order=order, defaults={"reason": form.cleaned_data["reason"]},
        )
        if created:
            messages.success(request, "Ta demande de retour a été enregistrée.")
    else:
        messages.error(request, "Indique un motif de retour de 1 à 1 000 caractères.")
    return redirect("order_detail", reference=reference)


def shop_information(request):
    return render(request, "boutique/information.html", {"pages": ShopPage.objects.filter(published=True)})


def shop_page(request, kind):
    page = get_object_or_404(ShopPage, kind=kind, published=True)
    return render(request, "boutique/information.html", {"page": page})


@login_required
@never_cache
def profile(request):
    form = ProfileForm(request.POST if request.method == "POST" else None, instance=request.user)
    if request.method == "POST" and form.is_valid():
        user = form.save(commit=False)
        fields = set(form.changed_data) & {"first_name", "last_name"}
        user.save(update_fields=fields)
        messages.success(request, "Ton profil a été mis à jour.")
        return redirect("profile")
    return render(request, "registration/profile.html", {"form": form, "email_enabled": settings.PASSWORD_RESET_ENABLED})


def blog(request):
    search = request.GET.get("q", "").strip()[:120]
    articles = Article.objects.published()
    if search:
        articles = articles.filter(Q(title__icontains=search) | Q(excerpt__icontains=search))
    page = Paginator(articles, 9).get_page(request.GET.get("page"))
    return render(request, "boutique/blog.html", {"page": page, "search": search})


def article_detail(request, slug):
    article = get_object_or_404(Article.objects.published(), slug=slug)
    return render(request, "boutique/article.html", {"article": article})
