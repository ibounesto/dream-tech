from django.db import transaction
from django.db.models import F, Q
from django.utils import timezone

from .models import DeliveryZone, Order, OrderLine, OrderStatusEvent, Product, Promotion
from .notifications import notify_order


class StockChanged(Exception):
    pass


def cart_rows(cart):
    products = Product.objects.filter(pk__in=cart, active=True).select_related("category")
    return [
        {"product": product, "quantity": cart[str(product.pk)], "total": product.price * cart[str(product.pk)]}
        for product in products
    ]


def active_promotions():
    return Promotion.objects.filter(active=True).filter(Q(ends_at__isnull=True) | Q(ends_at__gt=timezone.now()))


def place_order(*, key, user, cart, expected, details, delivery_fee, zone_id=None, promotion=None):
    with transaction.atomic():
        if zone_id is not None:
            zone = DeliveryZone.objects.select_for_update().filter(pk=zone_id, active=True, fee=delivery_fee).first()
            if zone is None or zone.name != details["city"]:
                raise StockChanged
        elif DeliveryZone.objects.exists():
            raise StockChanged
        if promotion is not None:
            if not active_promotions().select_for_update().filter(
                pk=promotion.pk, code=promotion.code, percent=promotion.percent,
            ).exists():
                raise StockChanged
        order = Order.objects.create(
            checkout_key=key, user=user if user.is_authenticated else None,
            subtotal=0, delivery_fee=delivery_fee, **details,
        )
        subtotal = 0
        for product_id, quantity in sorted(cart.items(), key=lambda entry: int(entry[0])):
            quoted_price = expected.get(product_id)
            product = Product.objects.select_for_update().filter(
                pk=product_id, active=True, price=quoted_price, stock__gte=quantity,
            ).first()
            if product is None:
                raise StockChanged
            Product.objects.filter(pk=product.pk).update(stock=F("stock") - quantity)
            OrderLine.objects.create(
                order=order, product=product, name=product.name,
                quantity=quantity, unit_price=product.price,
            )
            subtotal += product.price * quantity
        order.subtotal = subtotal
        if promotion is not None:
            order.discount = subtotal * promotion.percent // 100
            order.promo_code = promotion.code
        order.save(update_fields=["subtotal", "discount", "promo_code"])
        notify_order(order, "Commande reçue")
        return order


ORDER_TRANSITIONS = {
    Order.Status.PREPARING: (Order.Status.PENDING,),
    Order.Status.SHIPPED: (Order.Status.PREPARING,),
    Order.Status.DELIVERED: (Order.Status.SHIPPED,),
    Order.Status.CANCELED: (Order.Status.PENDING, Order.Status.PREPARING),
}


@transaction.atomic
def advance_order(order_id, target, actor):
    previous = ORDER_TRANSITIONS.get(target)
    if not previous:
        return False
    order = Order.objects.select_for_update().filter(pk=order_id, status__in=previous).first()
    if order is None:
        return False
    original_status = order.status
    order.status = target
    order.save(update_fields=["status"])
    if target == Order.Status.CANCELED:
        for line in order.lines.order_by("product_id"):
            Product.objects.filter(pk=line.product_id).update(stock=F("stock") + line.quantity)
    OrderStatusEvent.objects.create(
        order=order, previous_status=original_status, status=target, actor=actor,
    )
    if target in (Order.Status.SHIPPED, Order.Status.DELIVERED, Order.Status.CANCELED):
        notify_order(order, order.get_status_display())
    return True
