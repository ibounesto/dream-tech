from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path
from django.views.generic import RedirectView

from boutique import views

urlpatterns = [
    path("admin/", admin.site.urls),
    path("comptes/", include("allauth.urls")),
    path("compte/connexion/", RedirectView.as_view(pattern_name="account_login", query_string=True)),
    path("compte/inscription/", RedirectView.as_view(pattern_name="account_signup", query_string=True)),
    path("compte/", views.profile, name="profile"),
    path("blog/", views.blog, name="blog"),
    path("blog/<slug:slug>/", views.article_detail, name="article_detail"),
    path("compte/commandes/", views.orders, name="orders"),
    path("", views.catalog, name="catalog"),
    path("produits/<slug:slug>/", views.product_detail, name="product"),
    path("panier/", views.cart_page, name="cart"),
    path("panier/<int:product_id>/", views.cart_change, name="cart_change"),
    path("commander/", views.checkout, name="checkout"),
    path("infos/", views.shop_information, name="shop_information"),
    path("infos/<slug:kind>/", views.shop_page, name="shop_page"),
    path("commandes/<uuid:reference>/pdf/", views.download_order, name="order_pdf"),
    path("commandes/<uuid:reference>/retour/", views.request_return, name="request_return"),
    path("commandes/<uuid:reference>/", views.order_detail, name="order_detail"),
]
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
