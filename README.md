# DREAM TECH Boutique

Projet e-commerce en Django 5.2 et Python 3.10 ou supérieur. Interface en français, prix en francs guinéens (GNF), mise en page adaptée au téléphone, à la tablette et à l’ordinateur. Le nom et les produits fournis servent de démonstration.

## Démarrer sous Windows

Décompresse le ZIP et ouvre PowerShell dans le dossier qui contient `manage.py`.

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py demo_shop
.\.venv\Scripts\python.exe manage.py demo_blog
.\.venv\Scripts\python.exe manage.py createsuperuser
.\.venv\Scripts\python.exe manage.py runserver
```

Sous Linux ou macOS, crée l’environnement avec `python3 -m venv .venv` puis remplace `.\.venv\Scripts\python.exe` par `.venv/bin/python`.

- **Boutique** — http://127.0.0.1:8000/
- **Blog** — http://127.0.0.1:8000/blog/
- **Espace client** — http://127.0.0.1:8000/compte/
- **Administration** — http://127.0.0.1:8000/admin/
- **Tests** — `python manage.py test` avec l’environnement virtuel actif.

`demo_shop` est facultatif. Cette commande ajoute six fiches et leurs illustrations de démonstration. Elle conserve les fiches déjà présentes. `demo_blog` ajoute deux articles facultatifs.

## Acheter et gérer les commandes

1. Depuis la boutique, ouvre un produit, ajoute-le au panier et indique l’adresse de livraison. Le client peut commander en invité ou avec un compte.
2. Avant validation, le client voit le total et les frais de livraison. Le paiement s’effectue à la livraison. Une zone et un code promotionnel éventuel sont appliqués au récapitulatif avant confirmation.
3. Dans **Administration → Commandes**, ouvre la référence pour consulter les articles, les montants, l’adresse et l’historique. Choisis une action en haut de la fiche et confirme. Le statut évolue de Reçue à En préparation, Expédiée puis Livrée. Les actions groupées restent disponibles dans la liste.
4. L’annulation est possible depuis Reçue ou En préparation. Elle restitue automatiquement les quantités au stock. Chaque changement est daté et associé au membre du personnel qui l’a effectué. Le client voit la date et le statut sur sa page de suivi.
5. Depuis **Produits** et **Catégories**, gère les fiches, photos, prix, stocks et visibilités. Pour retirer un article déjà vendu du catalogue, décoche **Visible**.

L’historique du compte affiche les commandes passées une fois connecté. Un achat invité se suit dans le navigateur utilisé pour la commande, pendant la durée de la session. Les commandes et le stock sont enregistrés ensemble. Les prix facturés restent dans les lignes de commande après modification du catalogue.

## Gérer les produits dans l’administration

Ouvre **Administration → Produits**. Utilise la recherche par nom, adresse de fiche ou description, ainsi que les filtres de catégorie, de visibilité et de disponibilité.

- **Ajouter produit** crée une fiche avec photo, catégorie, description, prix en GNF et stock.
- **Consulter** affiche la fiche administrative. Le nom du produit ouvre le formulaire de modification si tu as les droits nécessaires.
- **Supprimer** ouvre une page de confirmation. Si le produit figure dans une commande, Django protège l’historique et bloque la suppression. Utilise **Masquer dans la boutique** pour retirer sa fiche publique.
- Les actions **Masquer dans la boutique** et **Afficher dans la boutique** s’appliquent aux produits cochés. Les droits Django permettent de déléguer séparément la consultation, l’ajout, la modification et la suppression.

## Mettre à jour un projet déjà installé

Sauvegarde la base et les médias, puis copie les fichiers de la nouvelle version dans ton projet existant en conservant `db.sqlite3`, `media/` et ton environnement virtuel. Avec l’environnement virtuel actif, exécute `python -m pip install -r requirements.txt` puis `python manage.py migrate`. Les migrations installent les tables Django Allauth, les zones, les promotions et les retours. Les comptes Django existants gardent leurs identifiants et leurs commandes. Les commandes existantes gardent leur statut et les prochains changements seront enregistrés. Tu peux exécuter `python manage.py demo_blog` pour ajouter les articles d’exemple.

## Gérer le blog et les comptes

- Dans **Administration → Articles de blog**, rédige un article et ajoute une image si nécessaire. Une date vide correspond à un brouillon. Tu peux publier immédiatement avec l’action **Publier maintenant**, ou saisir une date future pour programmer la mise en ligne.
- Les clients créent leur compte depuis **Connexion → Créer un compte**. **Mon compte** leur permet de modifier leur profil, changer leur mot de passe et accéder à leurs commandes. L’identifiant de connexion est le nom d’utilisateur.
- Dans **Administration → Utilisateurs**, les administrateurs autorisés peuvent consulter les comptes ou désactiver un accès via le champ **Actif**.
- Pour tester un mot de passe oublié en local, demande un lien depuis l’écran de connexion. Le message s’affiche dans le terminal de Django. En production, configure `DJANGO_EMAIL_HOST` pour recevoir les liens et les notifications de commande.

## Configurer la boutique

- Modifie le nom dans `boutique/templates/boutique/base.html` et `boutique/admin.py`, et le visuel d’accueil dans `boutique/static/boutique/hero.webp`.
- Fixe `SHOP_DELIVERY_FEE` en GNF. La valeur de démonstration est `15000`, commune à toutes les commandes.
- Cette version utilise le paiement à la livraison. Le paiement Orange Money en ligne nécessite un accès marchand à l’API Orange et une intégration supplémentaire.

## Mettre en ligne

Utilise un hébergement prenant en charge Python et WSGI. Le point d’entrée est `config.wsgi:application`. Installe les dépendances dans l’environnement virtuel de l’hébergeur, configure les variables ci-dessous, puis lance `migrate`, `collectstatic --noinput` et `createsuperuser`.

| Variable | Réglage |
| --- | --- |
| `DJANGO_DEBUG` | `0` en production |
| `DJANGO_SECRET_KEY` | Clé longue et unique générée pour le serveur |
| `DJANGO_ALLOWED_HOSTS` | Liste de domaines autorisés, séparés par des virgules |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | Origines HTTPS supplémentaires, si nécessaires |
| `DJANGO_TRUST_HTTPS_PROXY` | `1` uniquement si un proxy de confiance fixe le protocole HTTPS |
| `DJANGO_EMAIL_HOST`, `DJANGO_EMAIL_PORT`, `DJANGO_EMAIL_USER`, `DJANGO_EMAIL_PASSWORD`, `DJANGO_FROM_EMAIL` | Serveur SMTP, identifiants et adresse expéditrice pour la réinitialisation du mot de passe. |
| `DJANGO_EMAIL_TLS`, `DJANGO_EMAIL_SSL` | TLS sur le port 587 par défaut. Pour SSL sur le port 465, règle TLS à `0` et SSL à `1`. |
| `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_HOST`, `POSTGRES_PORT` | Connexion PostgreSQL pour la production. Sans `POSTGRES_DB`, la boutique utilise SQLite. |

Configure l’hébergeur pour servir `/static/` depuis `staticfiles/` et `/media/` depuis `media/` sans exécuter les fichiers téléversés. Conserve les images et la base sur un stockage durable. Active HTTPS, configure les sauvegardes, puis remplace le contenu de démonstration et ajuste les frais de livraison avant d’ouvrir aux clients.


## Sécurité et hébergement

- Consulte `AUDIT.md` pour l’audit initial et l’état de la mise à jour.
- En production, lance `python manage.py check --deploy` avec tes variables réelles. Configure HTTPS, une clé secrète propre au déploiement, et des hôtes autorisés explicites.
- HSTS est actif en production. `DJANGO_HSTS_SECONDS` fixe sa durée. Les options `DJANGO_HSTS_INCLUDE_SUBDOMAINS=1` et `DJANGO_HSTS_PRELOAD=1` sont réservées aux domaines préparés pour ces politiques.
- La limite d’envoi est partagée en base et utilise l’adresse de connexion `REMOTE_ADDR`. Si un proxy masque cette adresse, configure l’adresse cliente côté serveur de confiance ou applique une limite par client au proxy. Exécute périodiquement `python manage.py clear_expired_quotas`.
- Limite la taille des requêtes d’upload au niveau du serveur (par exemple 6 Mo pour les formulaires qui reçoivent une image). Sers les médias sur une origine distincte si possible, avec des types MIME corrects, `X-Content-Type-Options: nosniff` et sans exécution de fichiers. Les anciens fichiers téléversés doivent être vérifiés séparément.


## Livraison, promotions et opérations de commande

- **Zones de livraison** permet de saisir les villes ou zones réellement desservies et leurs tarifs en GNF. Dès la création d’une zone, les clients doivent en choisir une. Désactiver toutes les zones suspend la validation de nouvelles commandes. Sans zones configurées, le forfait de démonstration ou `SHOP_DELIVERY_FEE` s’applique.
- **Promotions** permet de définir un code réutilisable, une remise en pourcentage et une date d’expiration facultative. La remise s’applique aux articles et un seul code est accepté par commande.
- Dans **Produits**, renseigne le même groupe de variantes sur les fiches liées et un libellé différent sur chacune, par exemple Noir et Blanc. Chaque fiche a son propre prix et son propre stock.
- Dans **Commandes → Suivi et encaissement**, saisis le numéro de suivi, confirme l’encaissement après livraison et enregistre les montants déjà remboursés. Le remboursement se réalise hors du site. Le client peut demander un retour sur une commande livrée. Traite la demande et rédige la réponse dans **Demandes de retour**.
- Le client peut télécharger le récapitulatif PDF depuis son suivi. Ce document récapitule la commande et les montants. Une facture fiscale suppose les données et les règles de facturation de l’entreprise.
- Dans **Pages commerciales**, crée et publie les contenus Contact, Conditions de vente, Confidentialité et Livraison et retours avec les informations validées de ton entreprise. Le pied de page contient le lien vers les pages publiées.
- Avec SMTP, le site envoie des e-mails de réception de commande, d’expédition, de livraison et d’annulation après l’enregistrement. En développement, ils s’affichent dans le terminal. Les erreurs d’envoi sont journalisées et la commande reste enregistrée. Il n’y a pas de renvoi automatique.

## Activer Google et Facebook avec Django Allauth

1. Configure un client OAuth Web dans [Google Cloud](https://console.cloud.google.com/) et une application avec Facebook Login dans [Meta for Developers](https://developers.facebook.com/).
2. Enregistre les URL exactes de rappel suivantes, avec ton domaine HTTPS. Les barres obliques finales font partie des URL.

| Fournisseur | URL de rappel | Variables d’environnement |
| --- | --- | --- |
| Google | `https://ton-domaine/comptes/google/login/callback/` | `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET` |
| Facebook | `https://ton-domaine/comptes/facebook/login/callback/` | `FACEBOOK_CLIENT_ID`, `FACEBOOK_CLIENT_SECRET` |

3. Renseigne les variables sur le serveur, installe les dépendances, lance `python manage.py migrate` et redémarre Django. Un fournisseur s’affiche dans l’inscription et la connexion quand ses deux variables sont renseignées. Garde les secrets hors du code.
4. Teste avec un compte autorisé par Google ou Meta, puis termine leurs étapes de publication et de validation avant d’ouvrir les accès au public.
5. Un client déjà inscrit se connecte avec son nom d’utilisateur et ouvre **Mon compte → Comptes Google et Facebook associés** pour lier un fournisseur. Une adresse e-mail identique ne lie pas automatiquement deux comptes.

Les tests locaux simulent la réponse des fournisseurs. Ils vérifient la création de compte, la reconnexion, le contrôle CSRF, le code d’état OAuth et l’absence d’association automatique par adresse. Les applications externes et les identifiants réels doivent être testés sur ton hébergement.

Documentation [Google pour Allauth](https://docs.allauth.org/en/latest/socialaccount/providers/google.html) et [Facebook pour Allauth](https://docs.allauth.org/en/latest/socialaccount/providers/facebook.html).

## Orange Money en ligne

Le mode disponible est le paiement à la livraison, avec suivi manuel de l’encaissement. Pour activer Orange Money Web Payment, demande les accès de test et la documentation correspondant à ton compte marchand auprès d’Orange. [Demander l’accès marchand](https://developer.orange.com/products/payment/apply-orange-money/).
