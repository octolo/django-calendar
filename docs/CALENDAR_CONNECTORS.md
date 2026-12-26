# Django Calendar — Connecteurs et agrégation des événements

## 1. Objectif

Fournir une API unifiée à la bibliothèque TypeScript existante, permettant à chaque utilisateur de consulter ses calendriers Django, Google, Outlook et tout autre fournisseur compatible. Le cœur Django ne doit pas dépendre directement des SDK des fournisseurs.

Ce document complète `CALENDAR_CONNECTIONS.md`, consacré à OAuth et à la protection des tokens. Les contrats et routes ci-dessous sont des propositions à adapter à la bibliothèque existante.

## 2. Concepts

| Concept | Responsabilité |
|---|---|
| Connector | Implémentation technique d'un fournisseur |
| CalendarConnection | Compte externe autorisé par un utilisateur |
| Calendar | Calendrier accessible depuis une connexion |
| Event | Événement normalisé, associé à sa source |
| CalendarService | Orchestration et agrégation des sources |

Un utilisateur peut connecter deux comptes Google et un compte Outlook : trois connexions, deux types de connecteurs, et potentiellement plusieurs calendriers par connexion. Les calendriers locaux utilisent un connecteur interne, sans OAuth.

## 3. Architecture

```mermaid
flowchart TD
    UI[Librairie TypeScript] --> API[API Django Calendar]
    API --> S[CalendarService]
    S --> R[Registre des connecteurs]
    R --> D[DjangoConnector]
    R --> G[GoogleConnector]
    R --> O[OutlookConnector]
    R --> C[Connecteur personnalisé]
    D --> DB[(Base locale)]
    G --> GA[Google Calendar API]
    O --> MA[Microsoft Graph]
    C --> CA[API externe]
```

Les connecteurs convertissent les données de leur fournisseur vers le contrat commun. Le service fusionne les résultats ; le frontend ne manipule jamais les tokens OAuth.

## 4. Contrat des connecteurs

```python
from abc import ABC, abstractmethod
from datetime import datetime

class BaseCalendarConnector(ABC):
    @abstractmethod
    def list_calendars(self):
        """Retourne les calendriers accessibles et leurs capacités."""

    @abstractmethod
    def list_events(self, calendar_id: str, start: datetime, end: datetime):
        """Retourne les événements normalisés chevauchant [start, end)."""

    def create_event(self, calendar_id, event):
        raise NotImplementedError

    def update_event(self, calendar_id, event_id, changes):
        raise NotImplementedError

    def delete_event(self, calendar_id, event_id):
        raise NotImplementedError
```

Chaque instance externe est construite à partir d'une connexion autorisée. Les connecteurs en lecture seule peuvent ne pas implémenter les mutations. Les capacités doivent être annoncées explicitement (lecture, création, modification, suppression, récurrence), en tenant compte des permissions OAuth et des droits du calendrier.

Le connecteur doit gérer la pagination, les erreurs fournisseur, les délais réseau et la conversion des dates. Le renouvellement des tokens peut être délégué à un service OAuth partagé.

## 5. Registre extensible

```python
class ConnectorRegistry:
    def __init__(self):
        self._connectors = {}

    def register(self, name, connector_class):
        if name in self._connectors:
            raise ValueError(f"Connector already registered: {name}")
        self._connectors[name] = connector_class

    def get(self, name):
        return self._connectors[name]

calendar_registry = ConnectorRegistry()
```

Les applications Django tierces peuvent enregistrer leurs connecteurs au démarrage (par exemple dans `AppConfig.ready()`, avec une stratégie d'enregistrement idempotente adaptée). Le registre est contrôlé par le développeur, jamais par des noms de classes arbitraires fournis par un utilisateur.

```python
calendar_registry.register("google", GoogleConnector)
calendar_registry.register("outlook", OutlookConnector)
```

Organisation possible :

```text
django_calendar/
    connectors/
        base.py
        registry.py
        local.py
    services/
        aggregation.py
        connections.py
    models.py
    api/
        views.py
        serializers.py
```

Les connecteurs Google et Outlook peuvent être des packages optionnels séparés.

## 6. Récupération des événements

Le frontend transmet uniquement la période visible et, éventuellement, les identifiants des calendriers sélectionnés.

```http
GET /api/calendar/events/?start=2027-01-01T00:00:00Z&end=2027-02-01T00:00:00Z
```

```mermaid
sequenceDiagram
    participant UI as TypeScript
    participant API as Django
    participant G as Google
    participant O as Outlook
    UI->>API: GET events (start, end)
    API->>API: Authentifier et charger les connexions autorisées
    par Google
        API->>G: Événements de la période
        G-->>API: Résultats paginés
    and Outlook
        API->>O: Événements de la période
        O-->>API: Résultats paginés
    and Calendriers internes
        API->>API: Requête ORM filtrée par droits
    end
    API->>API: Normaliser, fusionner, trier
    API-->>UI: Événements et état des sources
```

### Exemple de service (pseudo-code Python)

```python
class CalendarService:
    def list_events(self, user, start, end):
        events = []
        errors = []
        sources = build_authorized_sources(user)
        for source in sources:
            try:
                connector = source.build_connector()
                events.extend(connector.list_events(
                    source.calendar_id, start, end
                ))
            except ConnectorError as exc:
                errors.append({
                    "source_id": source.id,
                    "code": exc.public_code,
                })
        return {"events": events, "errors": errors}
```

`build_authorized_sources`, `ConnectorError` et les objets source sont à implémenter. Le code illustre le contrat, pas une implémentation prête pour la production. En production, utiliser une concurrence bornée pour les appels réseau, des timeouts et une limite de période. Ne pas partager un client OAuth mutable entre tâches concurrentes sans protection. Trier avec des dates normalisées et une politique explicite pour les événements sur la journée entière.

## 7. Particularités des fournisseurs

- Google : découvrir les calendriers via `calendarList.list`, puis appeler `events.list` pour chaque calendrier sélectionné avec `timeMin`, `timeMax`, `singleEvents=true` et pagination.
- Outlook : découvrir les calendriers via Microsoft Graph, puis utiliser `calendarView` sur chaque calendrier pour la période demandée et suivre `@odata.nextLink`.
- Django : interroger les événements locaux avec les permissions applicatives et un filtre de chevauchement de période (`start < end_requested` et `end > start_requested`).

Les événements récurrents doivent être développés sur la période visible, avec prise en compte des exceptions et annulations. Vérifier les contrats et limites des API des fournisseurs lors de l'implémentation.

## 8. Format normalisé

```json
{
  "id": "opaque-stable-event-id",
  "external_id": "abc123",
  "connection_id": "42",
  "calendar_id": "primary",
  "provider": "google",
  "title": "Réunion équipe",
  "start": "2027-01-05T10:00:00+01:00",
  "end": "2027-01-05T11:00:00+01:00",
  "all_day": false,
  "timezone": "Europe/Paris",
  "color": "#4285F4",
  "editable": true
}
```

- Identifiant global stable et sans collision, dérivé de la source, du calendrier et de l'identifiant fournisseur (et de l'occurrence si nécessaire).
- Dates horaires ISO 8601 avec décalage explicite ; événements sur la journée entière représentés par des dates `YYYY-MM-DD` et une fin exclusive.
- Ne pas confondre deux événements de fournisseurs différents simplement parce qu'ils ont le même titre et la même heure.
- Les droits annoncés au frontend sont informatifs : le serveur doit les revérifier à chaque mutation.
- Adapter les noms de champs au contrat TypeScript existant plutôt que créer inutilement un second format.

## 9. API REST proposée

| Méthode | Route | Rôle |
|---|---|---|
| GET | `/api/calendar/connections/` | Connexions personnelles |
| GET | `/api/calendar/calendars/` | Calendriers accessibles |
| GET | `/api/calendar/events/` | Agrégation sur une période |
| POST | `/api/calendar/events/` | Création dans un calendrier cible |
| PATCH | `/api/calendar/events/{id}/` | Modification via le connecteur source |
| DELETE | `/api/calendar/events/{id}/` | Suppression via le connecteur source |

Une création doit préciser le calendrier cible. Une mutation doit résoudre l'identifiant dans le périmètre de l'utilisateur authentifié, puis appeler le connecteur correspondant. Aucun identifiant transmis par le client ne constitue une preuve d'autorisation.

### Résultats partiels

```json
{
  "events": [],
  "sources": [
    {"id": "google-42", "status": "ok"},
    {"id": "outlook-17", "status": "reauthorization_required"}
  ],
  "partial": true
}
```

Une panne Outlook ne doit pas masquer les événements Google ou Django. L'interface signale les sources indisponibles, sans exposer de réponse fournisseur brute ni de secret. Une réponse vide réussie est distincte d'une source en erreur.

## 10. Stockage, performances et confidentialité

| Donnée | Politique par défaut |
|---|---|
| Connexions et tokens | Persistants, tokens chiffrés |
| Sélection et couleurs des calendriers | Persistantes, privées |
| Événements Django | Persistants selon les droits locaux |
| Événements externes | Récupération à la demande |
| Cache externe | Facultatif, désactivé par défaut |

Si un cache est activé : TTL court, clé isolée par utilisateur, connexion, calendrier et période ; invalidation lors des mutations et déconnexions ; contrôle d'accès et protection des données du cache. Les réponses privées ne doivent pas être mises en cache par un proxy partagé (`Cache-Control: private, no-store` par défaut).

Limiter les appels concurrents, gérer les quotas et `Retry-After`, utiliser des reprises bornées pour les lectures transitoirement en échec. Ne pas rejouer aveuglément une création après un timeout. Protéger le renouvellement concurrent des tokens.

Les administrateurs métier ne disposent pas d'un accès aux événements privés. Ne pas journaliser leurs titres, descriptions, participants ou tokens. Le chiffrement serveur ne protège pas contre un administrateur contrôlant entièrement le serveur : ce n'est pas du chiffrement de bout en bout.

## 11. Intégration TypeScript

La bibliothèque reçoit les calendriers et événements normalisés via sa configuration API existante. Elle affiche les couleurs et les sources, permet de sélectionner les calendriers visibles, recharge la période lors de la navigation et signale les sources en erreur. Elle n'a pas besoin de connaître les API Google ou Microsoft ni de posséder leurs tokens.

## 12. Checklist de validation

- [ ] Deux comptes du même fournisseur et plusieurs fournisseurs simultanés.
- [ ] Plusieurs calendriers par connexion et sélection individuelle.
- [ ] Isolation stricte entre utilisateurs, y compris pour les mutations et le cache.
- [ ] Pagination complète et période visible correctement filtrée.
- [ ] Récurrences, exceptions, fuseaux horaires, changement d'heure et journées entières.
- [ ] Identifiants stables, sans collisions entre sources.
- [ ] Token expiré, renouvellement concurrent et autorisation révoquée.
- [ ] Panne partielle, timeout et quotas fournisseur.
- [ ] Calendrier en lecture seule et permissions insuffisantes.
- [ ] Absence de tokens et de contenu privé dans les logs et Django Admin.
- [ ] Déconnexion et invalidation des données temporaires.
- [ ] Enregistrement d'un connecteur tiers sans modifier le cœur Django.

## 13. Décisions retenues

Agrégation côté serveur, connecteurs interchangeables, événements externes non persistés par défaut, lecture à la demande et résultats partiels. La synchronisation persistante, les webhooks et les notifications en arrière-plan restent des extensions optionnelles, non nécessaires au premier MVP.
