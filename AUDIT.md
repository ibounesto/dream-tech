# Audit de DREAM TECH Boutique

Vérification du code et des parcours Django en local, le 12 novembre 2026.

## Mise à jour après l’audit initial

Django Allauth, les zones de livraison, les notifications de commande, les variantes, les promotions, le suivi, le récapitulatif PDF, le suivi manuel des encaissements et remboursements, les demandes de retour et les pages commerciales ont été ajoutés. Les contenus commerciaux et les paramètres SMTP et OAuth restent à configurer. Le paiement Orange Money et la facture fiscale restent à intégrer.

## État avant la mise à jour

### Fonctions disponibles

Catalogue avec catégories, recherche et filtres, panier, commande en invité ou avec un compte, paiement à la livraison, suivi et historique, gestion du stock, administration des produits et des commandes, blog et comptes clients. La récupération du mot de passe est prévue et nécessite un service SMTP en production.

## Fonctions manquantes

| Priorité | Fonction | Limite actuelle |
| --- | --- | --- |
| Avant l’ouverture selon l’organisation de la boutique | Confirmation et suivi par e-mail | Le client reçoit sa confirmation sur le site. Aucun e-mail de commande ou d’expédition n’est envoyé. |
| Avant l’ouverture selon les zones desservies | Zones de livraison et tarifs | Un forfait global s’applique. Le site ne vérifie pas si une adresse est desservie. |
| Avant l’ouverture au public | Informations commerciales | Les pages de contact, les conditions de vente, la politique de confidentialité et les modalités de retour sont à rédiger avec les informations réelles de l’entreprise. |
| Dès que le volume augmente | Encaissement, factures et retours | Aucun rapprochement des paiements à la livraison, facture PDF, remboursement, ni parcours de retour après expédition. |
| Si tu veux encaisser en ligne | Orange Money et autres paiements | Aucun paiement en ligne ni confirmation automatisée du prestataire. |
| Selon le catalogue et les campagnes | Variantes, promotions et suivi de colis | Un stock par fiche, aucun code promo, et suivi par statut interne sans numéro de transporteur. |

## Corrections de sécurité

- Limites par route et par adresse de connexion pour la connexion client et admin, l’inscription, la récupération de mot de passe et la validation des commandes. Fenêtre de dix minutes, avec réponse HTTP 429 quand le quota est atteint. Les en-têtes clients de transfert d’adresse ne sont pas utilisés.
- Administration des utilisateurs et groupes réservée aux superutilisateurs. Les droits sur le catalogue et les commandes restent séparés.
- Les images ajoutées via l’administration sont contrôlées puis réencodées en WebP. Le fichier reçu est limité à 5 Mo et à 16 mégapixels. Les images déjà enregistrées ne sont pas modifiées.
- Minimum de 12 caractères lors de la définition d’un nouveau mot de passe via les formulaires Django concernés. Les mots de passe existants restent valides. Les liens de récupération expirent après une heure.
- HSTS en production et réponses sensibles du compte et des commandes marquées pour empêcher leur mise en cache.

## Vérifications et limites

- Les 18 tests Django passent. Ils couvrent notamment le contrôle d’accès aux commandes, les permissions d’administration, la protection CSRF sur les changements de statut, le stock, le prix côté serveur, la récupération du mot de passe, les quotas et le réencodage des images.
- Le contrôle Django de déploiement passe avec une configuration HTTPS d’essai et les deux options HSTS avancées activées. Sans ces options, Django signale deux avertissements attendus sur la couverture des sous-domaines et le préchargement. Active-les seulement si l’ensemble du domaine est prêt.
- L’analyse des versions installées pour les tests (Django 5.2.19, Pillow 13.0.0, psycopg et psycopg-binary 3.3.8, ainsi que leurs dépendances installées) n’a signalé aucune vulnérabilité connue dans la base consultée à la date du contrôle. Les versions installées chez l’hébergeur peuvent différer.
- L’audit n’inclut pas de test d’intrusion, de test de charge, de vérification de l’affichage sur appareil réel, de serveur SMTP réel ou d’exécution sur PostgreSQL. Aucun hébergement de production n’a été audité.

## Avant de publier

Applique les migrations. Vérifie HTTPS, la gestion des adresses client derrière le proxy, les médias, les sauvegardes et la restauration de la base. Active l’authentification à deux facteurs pour les administrateurs au niveau de la solution d’identité ou de l’hébergement choisi. Pour les attaques distribuées, complète les quotas du projet par une limite au niveau du serveur ou du proxy. Voir les réglages dans le README.

Sources officielles

- [Sécurité dans Django](https://docs.djangoproject.com/en/5.2/topics/security/)
- [Liste de vérification du déploiement Django](https://docs.djangoproject.com/en/5.2/howto/deployment/checklist/)
- [Publication de sécurité Django 5.2.19](https://www.djangoproject.com/weblog/2026/nov/03/security-releases/)
