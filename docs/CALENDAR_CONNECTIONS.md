# Django Calendar — Connexions aux calendriers externes

## 1. Objectif

Permettre à chaque utilisateur de connecter ses calendriers personnels (Google Calendar, Outlook, CalDAV ou API personnalisées) et de les consulter avec les calendriers internes de l'application, dans une interface TypeScript unifiée.

Le système doit rester indépendant du fournisseur, compatible avec le modèle utilisateur du projet Django hôte et simple à utiliser. Les connexions sont privées par défaut, sans partage implicite avec les administrateurs métier ou les autres utilisateurs.

## 2. Expérience utilisateur

1. L'utilisateur se connecte à l'application Django normalement.
2. Il sélectionne « Ajouter un calendrier », puis Google Calendar, par exemple.
3. Il autorise l'accès auprès du fournisseur via OAuth.
4. Django enregistre la connexion et chiffre les tokens reçus.
5. Les calendriers et événements autorisés apparaissent dans l'interface unifiée.
6. L'utilisateur peut désactiver ou déconnecter son compte à tout moment.

Aucun mot de passe supplémentaire, aucune manipulation de token et aucun coffre-fort à déverrouiller ne sont nécessaires.

## 3. Architecture proposée

```mermaid
flowchart TD
    UI[Bibliothèque TypeScript] --> API[API Django Calendar]
    API --> ACL[Contrôle d'accès utilisateur]
    ACL --> REG[Registre des connecteurs]
    REG --> INTERNAL[Calendriers internes]
    REG --> GOOGLE[Google Calendar]
    REG --> OUTLOOK[Microsoft Outlook]
    REG --> OTHER[Autres fournisseurs]
    GOOGLE --> VAULT[Stockage chiffré des tokens]
    OUTLOOK --> VAULT
    OTHER --> VAULT
    VAULT --> KEYS[Gestion des clés séparée]
```

Django assure l'authentification, les autorisations, la gestion des connexions et les échanges avec les fournisseurs. La bibliothèque TypeScript consomme une API normalisée sans recevoir les tokens externes.

Les événements externes sont récupérés à la demande et ne sont pas persistés par défaut. Une indisponibilité d'un fournisseur ne doit pas empêcher l'affichage des autres calendriers.

## 4. Modèle de données

Exemple indicatif, à adapter aux conventions du projet :

```python
import uuid
from django.conf import settings
from django.db import models


class CalendarConnection(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="calendar_connections",
    )
    provider = models.CharField(max_length=50)
    external_account_id = models.CharField(max_length=255)
    account_email = models.EmailField(blank=True)
    access_token = models.BinaryField(editable=False)
    refresh_token = models.BinaryField(null=True, editable=False)
    expires_at = models.DateTimeField(null=True)
    scopes = models.JSONField(default=list)
    key_version = models.CharField(max_length=50, editable=False)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["user", "provider", "external_account_id"],
                name="unique_calendar_connection_account",
            ),
        ]
```

`BinaryField` et `editable=False` ne constituent pas un mécanisme de sécurité. Le chiffrement doit être effectué explicitement par un service dédié avant toute écriture. L'identifiant externe doit provenir d'une identité vérifiée par le fournisseur, et non d'une valeur libre envoyée par le navigateur.

Les connexions multiples auprès d'un même fournisseur sont possibles. L'adresse e-mail est facultative et ne doit pas servir de preuve d'identité.

## 5. Flux OAuth

Utiliser Authorization Code côté serveur, avec PKCE lorsque le fournisseur le prend en charge.

- Générer un `state` aléatoire, à usage unique, à durée limitée, associé à la session, à l'utilisateur et au fournisseur.
- Utiliser des URL de redirection enregistrées et strictement contrôlées.
- Vérifier le `state` et l'identité de la session au retour OAuth avant tout enregistrement.
- Échanger le code contre les tokens côté serveur via HTTPS.
- Demander les scopes minimaux : lecture seule par défaut, écriture uniquement si nécessaire et explicitement autorisée.
- Chiffrer les tokens avant de les enregistrer.
- Ne jamais envoyer les tokens au frontend, ni les inclure dans les URL, logs ou messages d'erreur.

Pour Google, choisir les scopes Calendar adaptés aux opérations réellement proposées et demander l'accès hors ligne uniquement si nécessaire. Un refresh token n'est pas garanti à chaque autorisation : conserver le précédent lorsqu'une réponse de renouvellement valide n'en fournit pas.

## 6. Chiffrement et gestion des secrets

Les mots de passe Django sont hachés : ils ne peuvent pas servir directement à récupérer un token OAuth. Les tokens doivent être chiffrés de manière réversible et authentifiée.

- Utiliser une bibliothèque éprouvée, par exemple `cryptography` avec Fernet, ou un service KMS avec chiffrement par enveloppe.
- Ne pas réutiliser `SECRET_KEY` comme clé de chiffrement des tokens.
- Conserver les clés hors de la base de données et du dépôt Git, dans un gestionnaire de secrets ou KMS.
- Prévoir une version de clé, la rotation et la rechiffrement des données existantes.
- Restreindre les droits de déchiffrement au service qui appelle les fournisseurs.
- Protéger les sauvegardes et exclure les secrets des outils de monitoring.

Le chiffrement protège notamment contre une fuite de la base seule. Il ne garantit pas la confidentialité contre une personne contrôlant le serveur et capable d'utiliser le service de déchiffrement.

## 7. Isolation et confidentialité

Toutes les opérations doivent vérifier côté serveur que la connexion appartient à l'utilisateur authentifié. Ne jamais faire confiance à un identifiant utilisateur transmis par le client.

```python
from django.shortcuts import get_object_or_404

connection = get_object_or_404(
    CalendarConnection,
    pk=connection_id,
    user=request.user,
    is_active=True,
)
```

Appliquer ce contrôle à la lecture, à l'écriture, au renouvellement, à la suppression et aux tâches asynchrones. Un identifiant UUID ne remplace pas une autorisation.

Ne pas accorder de dérogation automatique aux comptes `is_staff` ou `is_superuser` sur les API de calendriers privés. Dans Django Admin, ne pas enregistrer le modèle de connexion par défaut, ou proposer uniquement une vue de métadonnées strictement limitée. Vérifier également les permissions du projet hôte, notamment les fonctions d'usurpation de session utilisateur.

| Acteur | Accès aux événements externes |
| --- | --- |
| Propriétaire de la connexion | Oui, selon les scopes autorisés |
| Autre utilisateur | Non |
| Administrateur métier | Non, si les contrôles sont correctement appliqués |
| Administrateur de la base seule | Non via les tokens chiffrés, sans accès aux clés |
| Administrateur contrôlant entièrement le serveur | Potentiellement oui |

Les titres, descriptions, participants et lieux ne doivent pas apparaître dans les journaux techniques. Si un cache est introduit, il doit être isolé par utilisateur et connexion, limité dans le temps et purgé lors de la déconnexion. Les réponses privées ne doivent pas être mises en cache par un proxy partagé.

**Garantie visée :** confidentialité par contrôle d'accès et chiffrement au repos, et non chiffrement de bout en bout. L'hébergeur disposant du contrôle complet du serveur reste dans le périmètre de confiance.

## 8. Connecteurs extensibles

Le cœur Django ne doit pas dépendre directement d'un fournisseur. Chaque connecteur implémente un contrat commun, par exemple :

```python
from typing import Protocol


class CalendarConnector(Protocol):
    def list_calendars(self, connection): ...
    def list_events(self, connection, start, end): ...
    def refresh_credentials(self, connection): ...
    def revoke(self, connection): ...
```

Les opérations d'écriture peuvent être exposées par une interface optionnelle. Les connecteurs sans OAuth peuvent utiliser un mécanisme d'authentification différent, avec les mêmes exigences de protection des secrets.

Un registre explicite permet au projet hôte d'activer les connecteurs installés. Les paramètres sensibles restent côté serveur. Les URL de fournisseurs personnalisés doivent être validées pour prévenir les requêtes vers des ressources internes (SSRF).

## 9. API pour la bibliothèque TypeScript

Contrat indicatif, à adapter à la configuration de la bibliothèque existante :

| Méthode | Route | Fonction |
| --- | --- | --- |
| GET | `/api/calendar/providers/` | Fournisseurs activés |
| GET | `/api/calendar/connections/` | Connexions personnelles, sans secrets |
| POST | `/api/calendar/connections/{provider}/authorize/` | Initialiser OAuth |
| GET | `/api/calendar/oauth/{provider}/callback/` | Retour OAuth |
| GET | `/api/calendar/calendars/` | Calendriers accessibles |
| GET | `/api/calendar/events/?start=...&end=...` | Événements normalisés |
| DELETE | `/api/calendar/connections/{id}/` | Déconnecter un compte |

Les opérations modifiant l'état doivent être protégées contre le CSRF lorsque l'authentification utilise des cookies de session. Les dates, plages de recherche et volumes de réponses doivent être validés et limités.

Les événements normalisés doivent conserver leur provenance (fournisseur, connexion, calendrier, identifiant externe), les fuseaux horaires et la distinction entre événements horaires et journées entières. Prévoir la pagination et les événements récurrents selon les capacités des fournisseurs. Ne pas supposer que les identifiants externes sont globalement uniques.

## 10. Cycle de vie des connexions

- Renouveler les tokens expirés côté serveur et enregistrer atomiquement les nouveaux tokens.
- Éviter les renouvellements concurrents d'une même connexion.
- En cas d'autorisation révoquée ou expirée définitivement, signaler qu'une reconnexion est nécessaire.
- À la déconnexion, désactiver immédiatement l'accès local, tenter la révocation auprès du fournisseur lorsqu'elle est disponible, supprimer les secrets et purger les caches associés. Signaler si la révocation distante n'a pas abouti.
- À la suppression du compte utilisateur, prévoir le nettoyage des connexions et des tâches associées ; une suppression en cascade ne révoque pas à elle seule les autorisations distantes.

La synchronisation en arrière-plan reste possible si les scopes et tokens le permettent, mais elle n'est pas requise pour le MVP.

## 11. Critères d'acceptation et tests

- [ ] Un utilisateur peut connecter Google via OAuth sans saisir de secret supplémentaire.
- [ ] Les événements internes et externes apparaissent dans une interface unique.
- [ ] Les tokens ne sont jamais stockés en clair ni exposés dans les réponses API.
- [ ] Un utilisateur A ne peut ni consulter ni modifier les connexions de B, même avec leurs identifiants.
- [ ] Un administrateur métier et un superutilisateur via les API ordinaires ne bénéficient d'aucun accès implicite aux connexions privées.
- [ ] Un callback OAuth falsifié, expiré ou rejoué est rejeté.
- [ ] Le renouvellement des tokens et la rotation des clés sont testés.
- [ ] La déconnexion supprime l'accès local et traite la révocation distante.
- [ ] Une panne d'un fournisseur ne bloque pas les autres.
- [ ] Aucun événement externe n'est persisté par défaut ni journalisé.
- [ ] Les permissions OAuth et la politique de confidentialité sont documentées.

## 12. Périmètre recommandé pour le MVP

Commencer avec Google Calendar en lecture seule, récupération à la demande, connexions multiples, chiffrement serveur et isolation stricte. Ajouter ensuite Outlook, les opérations d'écriture et les synchronisations asynchrones selon les besoins.

Cette proposition privilégie la simplicité utilisateur et l'extensibilité. Les noms de routes, le modèle et le contrat des connecteurs sont des propositions, non des interfaces déjà validées avec la bibliothèque TypeScript existante. Une revue de sécurité et des exigences propres à chaque fournisseur reste nécessaire avant la mise en production.
