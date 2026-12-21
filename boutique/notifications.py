import logging

from django.conf import settings
from django.core.mail import send_mail
from django.db import transaction

from .templatetags.shop import gnf

logger = logging.getLogger(__name__)


def notify_order(order, title):
    if not settings.ORDER_EMAILS_ENABLED:
        return

    def send():
        try:
            send_mail(
                f"DREAM TECH — {title}",
                f"Commande {order.reference}\nStatut : {order.get_status_display()}\nTotal : {gnf(order.total)}.",
                None, [order.email],
            )
        except Exception:
            logger.warning("Impossible d’envoyer la notification de la commande %s.", order.reference)

    transaction.on_commit(send)
