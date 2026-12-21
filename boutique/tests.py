from django.contrib.auth.models import User
from django.test import Client, TestCase
from django.urls import reverse

from .models import Category, Order, Product


class PurchaseFixture:
    def setUp(self):
        category = Category.objects.create(name="Accessoires", slug="accessoires")
        self.product = Product.objects.create(
            category=category, name="Souris", slug="souris", price=125000,
            stock=3, description="Une souris compacte.",
        )
        self.change_url = reverse("cart_change", args=[self.product.pk])
        self.checkout_url = reverse("checkout")

    def start_checkout(self):
        self.client.post(self.change_url, {"action": "add", "quantity": 2})
        checkout = self.client.get(self.checkout_url)
        return {
            "key": checkout.context["form"]["key"].value(),
            "name": "Client test", "email": "test@example.com", "phone": "+224622000000",
            "city": "Kankan", "address": "Quartier test",
        }


class PurchaseTests(PurchaseFixture, TestCase):
    def test_guest_checkout_replay_and_privacy(self):
        data = self.start_checkout()
        response = self.client.post(self.checkout_url, data)
        order = Order.objects.get()
        target = reverse("order_detail", args=[order.reference])
        self.assertRedirects(response, target)
        self.assertEqual(order.subtotal, 250000)
        self.assertEqual(order.total, 265000)
        self.assertEqual(order.lines.get().quantity, 2)
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock, 1)
        self.assertRedirects(self.client.post(self.checkout_url, data), target)
        self.assertEqual(Order.objects.count(), 1)
        self.assertEqual(Client().get(target).status_code, 404)

    def test_price_change_requires_confirmation_again(self):
        data = self.start_checkout()
        Product.objects.filter(pk=self.product.pk).update(price=140000)
        self.assertRedirects(self.client.post(self.checkout_url, data), self.checkout_url)
        self.assertFalse(Order.objects.exists())
        fresh = self.client.get(self.checkout_url)
        data["key"] = fresh.context["form"]["key"].value()
        self.client.post(self.checkout_url, data)
        self.assertEqual(Order.objects.get().subtotal, 280000)

    def test_reject_insufficient_stock(self):
        data = self.start_checkout()
        Product.objects.filter(pk=self.product.pk).update(stock=1)
        self.assertRedirects(self.client.post(self.checkout_url, data), reverse("cart"))
        self.assertFalse(Order.objects.exists())

    def test_registered_customer_and_admin_cancel(self):
        user = User.objects.create_user("customer", password="test-pass-a46")
        self.client.force_login(user)
        self.client.post(self.checkout_url, self.start_checkout())
        order = Order.objects.get(user=user)
        self.assertContains(self.client.get(reverse("orders")), str(order.reference))
        staff = User.objects.create_superuser("staff", password="test-pass-z34")
        self.client.force_login(staff)
        url = reverse("admin:boutique_order_changelist")
        post = {"action": "status_canceled", "_selected_action": order.pk, "index": "0"}
        for _ in range(2):
            self.assertEqual(self.client.post(url, post).status_code, 302)
        order.refresh_from_db()
        self.product.refresh_from_db()
        self.assertEqual(order.status, Order.Status.CANCELED)
        self.assertEqual(self.product.stock, 3)

    def test_filter_and_post_only_cart(self):
        self.assertContains(self.client.get("/?q=souris&categorie=accessoires&tri=prix"), "Souris")
        self.assertNotContains(self.client.get("/?q=ordinateur"), "Souris")
        self.assertEqual(self.client.get(self.change_url).status_code, 405)


class BlogTests(TestCase):
    def setUp(self):
        from datetime import timedelta

        from django.utils import timezone

        from .models import Article

        now = timezone.now()
        self.published = Article.objects.create(
            title="Guide du SSD", slug="guide-ssd", excerpt="Choisir son stockage",
            body="Conseils pratiques.", published_at=now,
        )
        self.draft = Article.objects.create(
            title="Article en brouillon", slug="brouillon", excerpt="Un résumé", body="Un texte",
        )
        self.future = Article.objects.create(
            title="Article futur", slug="futur", excerpt="Un résumé", body="Un texte",
            published_at=now + timedelta(days=1),
        )

    def test_only_published_articles_are_public(self):
        listing = self.client.get(reverse("blog"))
        self.assertContains(listing, self.published.title)
        for article in (self.draft, self.future):
            self.assertNotContains(listing, article.title)
            url = reverse("article_detail", args=[article.slug])
            self.assertEqual(self.client.get(url).status_code, 404)
        self.assertContains(self.client.get(reverse("article_detail", args=[self.published.slug])), "Conseils pratiques.")
        self.assertNotContains(self.client.get(reverse("blog"), {"q": "casque"}), self.published.title)

    def test_admin_can_publish_and_unpublish_draft(self):
        self.client.force_login(User.objects.create_superuser("blogadmin", password="staff-test"))
        admin_url = reverse("admin:boutique_article_changelist")
        article_url = reverse("article_detail", args=[self.draft.slug])
        for action, status in (("publish", 200), ("unpublish", 404)):
            response = self.client.post(admin_url, {
                "action": action, "_selected_action": self.draft.pk, "index": "0",
            })
            self.assertEqual(response.status_code, 302)
            self.assertEqual(self.client.get(article_url).status_code, status)


class AccountTests(TestCase):
    def test_registration_profile_and_password_change(self):
        self.assertRedirects(self.client.get(reverse("profile")), f'{reverse("account_login")}?next={reverse("profile")}')
        password = "Origine#MotDePasse.271"
        response = self.client.post(reverse("account_signup"), {
            "username": "client-demo", "email": "client@example.com",
            "password1": password, "password2": password,
        })
        self.assertRedirects(response, reverse("profile"))
        user = User.objects.get(username="client-demo")
        data = {"first_name": "Client", "last_name": "Test", "email": "client2@example.com"}
        self.assertRedirects(self.client.post(reverse("profile"), data), reverse("profile"))
        user.refresh_from_db()
        self.assertEqual(user.email, "client@example.com")
        self.assertEqual(user.first_name, data["first_name"])

        new_password = "Nouveau#MotDePasse.437"
        response = self.client.post(reverse("account_change_password"), {
            "oldpassword": password, "password1": new_password, "password2": new_password,
        })
        self.assertRedirects(response, reverse("account_change_password"))
        self.assertEqual(self.client.get(reverse("profile")).status_code, 200)
        user.refresh_from_db()
        self.assertTrue(user.check_password(new_password))

    def test_email_password_reset(self):
        from urllib.parse import urlsplit

        from django.core import mail

        user = User.objects.create_user("oubli", email="oubli@example.com", password="Initial#789")
        response = self.client.post(reverse("account_reset_password"), {"email": user.email})
        self.assertRedirects(response, reverse("account_reset_password_done"))
        self.assertEqual(len(mail.outbox), 1)
        link = next(line for line in mail.outbox[0].body.splitlines() if line.startswith("http"))
        reset_url = self.client.get(urlsplit(link).path).url
        password = "MotDePasse#ApresRecuperation.731"
        response = self.client.post(reset_url, {"password1": password, "password2": password})
        self.assertRedirects(response, reverse("account_reset_password_from_key_done"))
        user.refresh_from_db()
        self.assertTrue(user.check_password(password))


class ProductAdminTests(TestCase):
    def setUp(self):
        self.category = Category.objects.create(name="Audio", slug="audio")
        self.staff = User.objects.create_superuser("products-admin", password="Admin#Test.503")
        self.client.force_login(self.staff)
        self.list_url = reverse("admin:boutique_product_changelist")
        self.data = {
            "name": "Casque sans fil", "slug": "casque-sans-fil", "category": self.category.pk,
            "description": "Casque de démonstration", "price": 300000, "stock": 8, "active": "on",
            "_save": "Enregistrer",
        }

    def test_create_read_update_filter_and_delete(self):
        self.assertRedirects(self.client.post(reverse("admin:boutique_product_add"), self.data), self.list_url)
        product = Product.objects.get(slug=self.data["slug"])
        detail_url = reverse("admin:boutique_product_detail", args=[product.pk])
        self.assertContains(self.client.get(detail_url), self.data["description"])
        self.assertContains(self.client.get(self.list_url, {"q": "casque"}), detail_url)
        self.assertNotContains(self.client.get(self.list_url, {"disponibilite": "rupture"}), detail_url)

        edit_url = reverse("admin:boutique_product_change", args=[product.pk])
        self.assertRedirects(self.client.post(edit_url, {**self.data, "price": 325000, "stock": 0}), self.list_url)
        product.refresh_from_db()
        self.assertEqual(product.price, 325000)
        self.assertEqual(product.stock, 0)
        self.assertContains(self.client.get(self.list_url, {"disponibilite": "rupture"}), detail_url)

        delete_url = reverse("admin:boutique_product_delete", args=[product.pk])
        self.assertEqual(self.client.get(delete_url).status_code, 200)
        self.assertTrue(Product.objects.filter(pk=product.pk).exists())
        self.assertRedirects(self.client.post(delete_url, {"post": "yes"}), self.list_url)
        self.assertEqual(self.client.get(detail_url).status_code, 404)

    def test_read_only_staff_cannot_mutate(self):
        from django.contrib.auth.models import Permission

        staff = User.objects.create_user("catalog-reader", is_staff=True)
        staff.user_permissions.add(Permission.objects.get(codename="view_product", content_type__app_label="boutique"))
        product = Product.objects.create(**{
            key: self.data[key] for key in ("name", "slug", "description", "price", "stock")
        }, category=self.category)
        self.client.force_login(staff)
        detail = self.client.get(reverse("admin:boutique_product_detail", args=[product.pk]))
        self.assertContains(detail, product.description)
        for operation in ("change", "delete"):
            url = reverse(f"admin:boutique_product_{operation}", args=[product.pk])
            self.assertNotContains(detail, url)
            self.assertEqual(self.client.post(url, self.data).status_code, 403)
        self.assertEqual(self.client.post(reverse("admin:boutique_product_add"), self.data).status_code, 403)
        self.client.force_login(User.objects.create_user("client-seul"))
        detail_url = reverse("admin:boutique_product_detail", args=[product.pk])
        self.assertEqual(self.client.get(detail_url).status_code, 302)

    def test_order_history_protects_product_and_admin_can_hide_it(self):
        self.client.post(reverse("admin:boutique_product_add"), self.data)
        product = Product.objects.get(slug=self.data["slug"])
        client = Client()
        client.post(reverse("cart_change", args=[product.pk]), {"action": "add", "quantity": 1})
        checkout = reverse("checkout")
        quote = client.get(checkout).context["form"]["key"].value()
        client.post(checkout, {
            "key": quote, "name": "Client test", "email": "test@example.com",
            "phone": "+224622000000", "city": "Kankan", "address": "Quartier test",
        })
        line = Order.objects.get().lines.get()
        delete_url = reverse("admin:boutique_product_delete", args=[product.pk])
        self.assertEqual(self.client.post(delete_url, {"post": "yes"}).status_code, 200)
        self.assertTrue(Product.objects.filter(pk=product.pk).exists())

        public_url = reverse("product", args=[product.slug])
        for action, status in (("hide_products", 404), ("show_products", 200)):
            self.assertRedirects(self.client.post(self.list_url, {
                "action": action, "_selected_action": product.pk, "index": "0",
            }), self.list_url)
            self.assertEqual(client.get(public_url).status_code, status)
        line.refresh_from_db()
        self.assertEqual(line.product_id, product.pk)
        self.assertEqual(line.unit_price, self.data["price"])


class OrderManagementTests(PurchaseFixture, TestCase):
    def test_staff_fulfills_order_and_customer_sees_timeline(self):
        customer = self.client
        customer.post(self.checkout_url, self.start_checkout())
        order = Order.objects.get()
        staff = User.objects.create_superuser("fulfilment", password="Admin#Test.521")
        admin_client = Client()
        admin_client.force_login(staff)
        detail = reverse("admin:boutique_order_change", args=[order.pk])

        def transition(status):
            return reverse("admin:boutique_order_transition", args=[order.pk, status])

        self.assertContains(admin_client.get(detail), "Mettre en préparation")
        self.assertEqual(admin_client.post(detail).status_code, 405)
        self.assertEqual(admin_client.get(transition("delivered")).status_code, 404)
        self.assertRedirects(admin_client.post(transition("delivered")), detail)
        self.assertEqual(order.status_events.count(), 0)
        for status in ("preparing", "shipped", "delivered"):
            url = transition(status)
            self.assertContains(admin_client.get(url), "Confirmer")
            self.assertRedirects(admin_client.post(url), detail)
        self.assertEqual(
            list(order.status_events.values_list("previous_status", "status", "actor")),
            [("pending", "preparing", staff.pk), ("preparing", "shipped", staff.pk),
             ("shipped", "delivered", staff.pk)],
        )
        self.assertRedirects(admin_client.post(transition("canceled")), detail)
        self.assertEqual(order.status_events.count(), 3)
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock, 1)
        self.assertContains(admin_client.get(detail), staff.username)
        tracking = customer.get(reverse("order_detail", args=[order.reference]))
        self.assertContains(tracking, "Expédiée le")
        self.assertContains(tracking, "Livrée le")
        self.assertNotContains(tracking, staff.username)

    def test_cancel_once_with_permissions_and_confirmation(self):
        from django.contrib.auth.models import Permission

        self.client.post(self.checkout_url, self.start_checkout())
        order = Order.objects.get()
        detail = reverse("admin:boutique_order_change", args=[order.pk])
        cancel = reverse("admin:boutique_order_transition", args=[order.pk, "canceled"])
        viewer = User.objects.create_user("order-viewer", is_staff=True)
        viewer.user_permissions.add(Permission.objects.get(codename="view_order", content_type__app_label="boutique"))
        self.client.force_login(viewer)
        self.assertNotContains(self.client.get(detail), cancel)
        self.assertEqual(self.client.post(cancel).status_code, 403)

        staff = User.objects.create_superuser("order-manager", password="Admin#Test.877")
        client = Client(enforce_csrf_checks=True)
        client.force_login(staff)
        self.assertContains(client.get(cancel), "réintégrées au stock")
        self.assertEqual(order.status_events.count(), 0)
        self.assertEqual(client.post(cancel).status_code, 403)
        token = client.cookies["csrftoken"].value
        for _ in range(2):
            self.assertRedirects(client.post(cancel, {"csrfmiddlewaretoken": token}), detail)
        self.assertEqual(order.status_events.get().status, "canceled")
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock, 3)


class SecurityTests(TestCase):
    def test_login_quota_uses_connection_address_and_resets(self):
        from datetime import timedelta
        from unittest.mock import patch

        from django.utils import timezone

        from .models import RequestQuota
        from .security import RequestQuotaMiddleware

        url = reverse("account_login")
        with patch.dict(RequestQuotaMiddleware.LIMITS, {"account_login": 2, "admin:login": 2}):
            for attempt in range(2):
                self.assertEqual(self.client.post(url, HTTP_X_FORWARDED_FOR=f"198.51.100.{attempt}").status_code, 200)
            response = self.client.post(url, HTTP_X_FORWARDED_FOR="198.51.100.10")
            self.assertEqual(response.status_code, 429)
            self.assertGreater(int(response.headers["Retry-After"]), 0)
            self.assertEqual(self.client.get(url).status_code, 200)
            self.assertEqual(self.client.post(url, REMOTE_ADDR="198.51.100.20").status_code, 200)
            admin_url = reverse("admin:login")
            for _ in range(2):
                self.assertEqual(self.client.post(admin_url).status_code, 200)
            self.assertEqual(self.client.post(admin_url).status_code, 429)
            RequestQuota.objects.update(expires_at=timezone.now() - timedelta(seconds=1))
            self.assertEqual(self.client.post(url).status_code, 200)

    def test_staff_cannot_grant_permissions_via_user_admin(self):
        from django.contrib.auth.models import Permission

        staff = User.objects.create_user("limited-staff", is_staff=True)
        staff.user_permissions.set(Permission.objects.filter(content_type__app_label="auth"))
        self.client.force_login(staff)
        for url in (reverse("admin:auth_user_change", args=[staff.pk]), reverse("admin:auth_group_add")):
            self.assertEqual(self.client.get(url).status_code, 403)
            self.assertEqual(self.client.post(url, {"is_superuser": "on"}).status_code, 403)
        staff.refresh_from_db()
        self.assertFalse(staff.is_superuser)

    def test_product_and_blog_uploads_strip_trailing_payload(self):
        from io import BytesIO
        from tempfile import TemporaryDirectory

        from django.core.files.uploadedfile import SimpleUploadedFile
        from PIL import Image

        from .models import Article

        staff = User.objects.create_superuser("photo-admin", password="Admin#Photo.877")
        self.client.force_login(staff)
        category = Category.objects.create(name="Audio", slug="audio")
        image_bytes = BytesIO()
        Image.new("RGB", (16, 16), "blue").save(image_bytes, "PNG")
        payload = b"<script>alert('payload')</script>"

        def upload():
            return SimpleUploadedFile("photo.png", image_bytes.getvalue() + payload, content_type="image/png")

        with TemporaryDirectory() as directory, self.settings(MEDIA_ROOT=directory):
            product_form = {"name": "Casque", "slug": "casque", "category": category.pk,
                            "description": "Un casque", "price": 100000, "stock": 1, "image": upload()}
            blog_form = {"title": "Guide", "slug": "guide", "excerpt": "Résumé", "body": "Contenu",
                         "cover": upload()}
            self.assertEqual(self.client.post(reverse("admin:boutique_product_add"), product_form).status_code, 302)
            self.assertEqual(self.client.post(reverse("admin:boutique_article_add"), blog_form).status_code, 302)
            for stored in (Product.objects.get().image, Article.objects.get().cover):
                self.assertTrue(stored.name.endswith(".webp"))
                with stored.open() as image_file:
                    content = image_file.read()
                self.assertNotIn(payload, content)
                self.assertEqual(Image.open(BytesIO(content)).format, "WEBP")

    def test_oversized_image_is_rejected(self):
        from django.core.exceptions import ValidationError
        from django.core.files.uploadedfile import SimpleUploadedFile

        from .security import SafeImageField

        upload = SimpleUploadedFile("photo.png", b"x" * (SafeImageField.MAX_BYTES + 1))
        with self.assertRaisesMessage(ValidationError, "5 Mo"):
            SafeImageField().clean(upload)


class ExpandedCommerceTests(PurchaseFixture, TestCase):
    def test_zone_promotion_notification_and_pdf(self):
        from django.core import mail

        from .models import DeliveryZone, Promotion

        zone = DeliveryZone.objects.create(name="Kankan", fee=9000)
        Promotion.objects.create(code="bienvenue", percent=10)
        data = {
            "name": "Client test", "email": "test@example.com", "phone": "+224622000000",
            "city": "Ville falsifiée", "address": "Quartier test",
        }
        self.client.post(self.change_url, {"action": "add", "quantity": 2})
        self.assertNotContains(self.client.get(self.checkout_url), "Confirmer la commande")
        invalid = f"{self.checkout_url}?zone={zone.pk}&promo=invalide"
        self.assertNotContains(self.client.get(invalid), "Confirmer la commande")
        url = f"{self.checkout_url}?zone={zone.pk}&promo=BIENVENUE"
        data["key"] = self.client.get(url).context["form"]["key"].value()
        with self.settings(ORDER_EMAILS_ENABLED=True), self.captureOnCommitCallbacks(execute=True):
            response = self.client.post(url, data)
        order = Order.objects.get()
        self.assertRedirects(response, reverse("order_detail", args=[order.reference]))
        self.assertEqual(order.city, "Kankan")
        self.assertEqual(order.delivery_fee, 9000)
        self.assertEqual(order.discount, 25000)
        self.assertEqual(order.total, 234000)
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn(str(order.reference), mail.outbox[0].body)
        pdf_url = reverse("order_pdf", args=[order.reference])
        self.assertEqual(Client().get(pdf_url).status_code, 404)
        pdf = self.client.get(pdf_url)
        self.assertEqual(pdf.headers["Content-Type"], "application/pdf")
        self.assertTrue(b"".join(pdf.streaming_content).startswith(b"%PDF-"))

    def test_paid_refund_tracking_and_return_permissions(self):
        from .models import ReturnRequest

        self.client.post(self.checkout_url, self.start_checkout())
        order = Order.objects.get()
        return_url = reverse("request_return", args=[order.reference])
        self.assertEqual(self.client.post(return_url, {"reason": "Retour test"}).status_code, 404)
        Order.objects.filter(pk=order.pk).update(status=Order.Status.DELIVERED)
        self.assertEqual(Client().post(return_url, {"reason": "Non autorisé"}).status_code, 404)
        for _ in range(2):
            self.assertEqual(self.client.post(return_url, {"reason": "Retour test"}).status_code, 302)
        self.assertEqual(ReturnRequest.objects.get().reason, "Retour test")

        admin_client = Client()
        admin_client.force_login(User.objects.create_superuser("operations", password="Operations#654"))
        url = reverse("admin:boutique_order_operations", args=[order.pk])
        self.assertContains(admin_client.get(url), "Suivi et encaissement")
        invalid = {"tracking_number": "SUIVI-01", "paid": "on", "refunded_amount": order.total + 1}
        self.assertContains(admin_client.post(url, invalid), "Le remboursement cumulé")
        valid = {**invalid, "refunded_amount": 10000}
        self.assertRedirects(admin_client.post(url, valid), reverse("admin:boutique_order_change", args=[order.pk]))
        order.refresh_from_db()
        self.assertIsNotNone(order.paid_at)
        self.assertEqual(order.refunded_amount, 10000)
        self.assertContains(self.client.get(reverse("order_detail", args=[order.reference])), "SUIVI-01")

    def test_public_variants_and_commercial_pages(self):
        from .models import ShopPage

        self.product.variant_group = "souris-pro"
        self.product.save()
        variant = Product.objects.create(
            category=self.product.category, name="Souris blanche", slug="souris-blanche",
            price=135000, stock=1, description="Une variante.", variant_group="souris-pro",
            variant_label="Blanche",
        )
        response = self.client.get(reverse("product", args=[self.product.slug]))
        self.assertContains(response, reverse("product", args=[variant.slug]))
        page = ShopPage.objects.create(kind="contact", body="Coordonnées de test")
        url = reverse("shop_page", args=[page.kind])
        self.assertEqual(self.client.get(url).status_code, 404)
        page.published = True
        page.save()
        self.assertContains(self.client.get(url), page.body)


class SocialLoginTests(TestCase):
    def test_provider_signup_login_and_no_email_auto_link(self):
        from unittest.mock import patch
        from urllib.parse import parse_qs, urlsplit

        from django.conf import settings

        from allauth.socialaccount.models import SocialAccount, SocialToken

        if not {"google", "facebook"} <= settings.SOCIALACCOUNT_PROVIDERS.keys():
            self.skipTest("Exécute ce test avec les deux paires d’identifiants OAuth fictifs.")
        from allauth.socialaccount.providers.facebook.views import FacebookOAuth2Adapter
        from allauth.socialaccount.providers.google.views import GoogleOAuth2Adapter
        from allauth.socialaccount.providers.oauth2.views import OAuth2Adapter

        for provider, adapter in (("google", GoogleOAuth2Adapter), ("facebook", FacebookOAuth2Adapter)):
            client = Client(enforce_csrf_checks=True)
            for page in ("account_login", "account_signup"):
                self.assertContains(client.get(reverse(page)), provider.capitalize())
            email = f"{provider}-test@example.com"

            def callback(address):
                url = reverse(f"{provider}_login")
                self.assertEqual(client.get(url).status_code, 200)
                self.assertEqual(client.post(url).status_code, 403)
                response = client.post(url, {"csrfmiddlewaretoken": client.cookies["csrftoken"].value})
                params = parse_qs(urlsplit(response.url).query)
                target = reverse(f"{provider}_callback")
                self.assertTrue(params["redirect_uri"][0].endswith(target))
                if provider == "google":
                    self.assertEqual(params["code_challenge_method"], ["S256"])

                def identity(instance, request, app, token, **kwargs):
                    return instance.get_provider().sociallogin_from_response(request, {
                        "id": address, "email": address, "email_verified": True, "first_name": "Client",
                    })

                with patch.object(OAuth2Adapter, "get_access_token_data", return_value={"access_token": "fake"}), \
                     patch.object(adapter, "complete_login", identity):
                    return client.get(target, {"state": params["state"][0], "code": "fake"})

            self.assertRedirects(callback(email), reverse("profile"))
            account = SocialAccount.objects.get(provider=provider, uid=email)
            self.assertEqual(client.session["_auth_user_id"], str(account.user_id))
            self.assertFalse(SocialToken.objects.exists())
            client.logout()
            self.assertRedirects(callback(email), reverse("profile"))
            self.assertEqual(client.session["_auth_user_id"], str(account.user_id))
            client.logout()
            duplicate_email = f"{provider}-deja@example.com"
            local = User.objects.create_user(f"{provider}-local", email=duplicate_email)
            self.assertEqual(callback(duplicate_email).status_code, 302)
            self.assertNotEqual(client.session.get("_auth_user_id"), str(local.pk))
            self.assertFalse(SocialAccount.objects.filter(user=local).exists())
