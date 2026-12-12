# Superviseur de services

Application web de supervision de services informatiques. Elle vérifie à intervalle régulier la disponibilité de services avec les protocoles **HTTP** et **TCP**, conserve l'historique des mesures et envoie une **alerte par email** à chaque changement d'état (panne ou retour en service).

> Projet réalisé dans le cadre d'un mémoire de licence.

<img width="900" alt="Tableau de bord de l'application" src="https://github.com/user-attachments/assets/20729376-f32f-4cd4-ab16-1d9835577a64" />

## Sommaire

- [Fonctionnalités](#fonctionnalités)
- [Technologies utilisées](#technologies-utilisées)
- [Architecture du projet](#architecture-du-projet)
- [Configuration](#configuration)
- [Installation](#installation)
- [Utilisation](#utilisation)
- [Fonctionnement de la supervision](#fonctionnement-de-la-supervision)
- [Limites actuelles](#limites-actuelles)

## Fonctionnalités

- **Supervision HTTP et TCP** : ajout, modification, mise en pause, reprise et suppression de services depuis l'interface.
- **Tableau de bord** : état courant de chaque service (disponible / en panne) et dernières mesures.
- **Historique et graphiques** : consultation des mesures par période (temps réel, heure, jour, semaine, mois) avec navigation précédent / suivant.
- **Alertes email** : un message est envoyé lorsqu'un service tombe en panne et lorsqu'il redevient actif.
- **Métriques collectées** à chaque vérification : temps de réponse ou de connexion, code de statut HTTP, utilisation CPU, mémoire et débit disque (lecture / écriture) du processus qui écoute sur le port supervisé.
- **Persistance** : services, historique et paramètres sont stockés dans une base SQLite ; les services actifs reprennent automatiquement au redémarrage de l'application.

## Technologies utilisées

| Domaine | Outils |
|---|---|
| Langage | Python 3.10+ |
| Serveur web | [Flask](https://flask.palletsprojects.com/) servi par [Waitress](https://docs.pylonsproject.org/projects/waitress/) |
| Base de données | SQLite (mode WAL) |
| Supervision | `requests` (HTTP), `socket` (TCP), `psutil` (ressources système) |
| Alertes | `smtplib` |
| Configuration | `python-dotenv` |
| Interface | HTML / CSS / JavaScript, [Chart.js](https://www.chartjs.org/) |

## Architecture du projet

```
.
├── app.py                      # Point d'entrée (Flask + Waitress)
├── database/
│   └── db_manager.py           # Accès SQLite : services, historique, paramètres
├── monitoring/
│   ├── services/
│   │   ├── base_service.py     # Classe abstraite : boucle de vérification dans un thread
│   │   ├── http_service.py     # Vérification HTTP
│   │   ├── tcp_service.py      # Vérification TCP
│   │   └── service_manager.py  # Gestionnaire de supervision de service. Création, démarrage et arrêt des services supervisés
│   └── utils/
│       ├── alerting.py         # Construction et envoi des alertes email
│       └── service_utils.py    # Délais, intervalle, mesure des ressources
├── routes/
│   ├── api.py                  # API JSON (/api/...)
│   ├── view.py                 # Pages HTML
│   └── utils.py                # Fonctions partagées par les routes
├── templates/                  # Pages Jinja2 (tableau de bord, services, historique, paramètres)
└── static/                     # CSS, JavaScript, images
```

Chaque service supervisé est exécuté dans son propre thread (`BaseService`). Les protocoles sont des sous-classes qui n'implémentent que la méthode `protocol_check()`, ce qui permet d'ajouter un nouveau protocole sans modifier le reste du code.

## Configuration

La configuration se fait dans un fichier **`.env`** placé à la racine du projet (au même niveau que `app.py`). Il n'est pas versionné : il contient des informations secrètes.

```env
# Adresse et port d'écoute de l'interface web
HOST=127.0.0.1
PORT=5000

# Compte Gmail utilisé pour ENVOYER les alertes
SMTP_USER=votre.adresse@gmail.com
SMTP_PASSWORD=mot_de_passe_d_application
```

| Variable | Rôle | Valeur par défaut |
|---|---|---|
| `HOST` | Adresse d'écoute de l'application | `127.0.0.1` |
| `PORT` | Port d'écoute de l'application | `5000` |
| `SMTP_USER` | Adresse email expéditrice des alertes | *(vide)* |
| `SMTP_PASSWORD` | Mot de passe d'application associé | *(vide)* |

### Compte expéditeur Gmail

Seules les adresses **Google (Gmail)** sont prises en charge comme expéditeur pour le moment (`smtp.gmail.com`, port 587). Google n'accepte pas le mot de passe habituel du compte pour ce type d'usage : il faut créer un **mot de passe d'application**.

1. Activer la validation en deux étapes sur le compte Google.
2. Créer un mot de passe d'application depuis les paramètres de sécurité du compte (<https://myaccount.google.com/apppasswords>).
3. Copier les 16 caractères obtenus dans `SMTP_PASSWORD`.

### Adresse destinataire

L'adresse qui **reçoit** les alertes ne se configure pas dans le `.env` mais dans l'application, sur la page **Paramètres**.

> Si `SMTP_USER` ou `SMTP_PASSWORD` est absent, l'application démarre normalement mais les alertes email sont désactivées (un message est affiché dans la console).

# Installation

**Installeur Windows**

Un installeur prêt à l'emploi est disponible, sans avoir besoin d'installer Python :

1. Télécharger l'installeur depuis la page [Releases](https://github.com/Mihaja07/Superviseur-de-services/releases/latest).
2. Lancer l'installeur et suivre les étapes.
3. Modifier le fichier `.env` dans le dossier d'installation (voir [Configuration](#configuration)).
4. Lancer l'application, puis ouvrir l'adresse affichée dans la console (par défaut http://127.0.0.1:5000).

> **Avertissement Windows SmartScreen / antivirus** : l'exécutable est construit avec PyInstaller et n'est pas signé par un certificat de signature de code payant. Windows peut afficher « Windows a protégé votre PC ». Cliquez sur « Informations complémentaires » puis « Exécuter quand même ». Il s'agit d'un faux positif courant pour ce type d'application. Le code source complet est dans ce dépôt, et vous pouvez aussi le lancer directement avec Python.

**Installation (développeur)**

**Prérequis** : Python 3.10 ou supérieur et `git`.

```bash
# 1. Récupérer le projet
git clone https://github.com/Mihaja07/Superviseur-de-services
cd Superviseur-de-services

# 2. Créer un environnement virtuel (recommandé)
python -m venv venv
venv\Scripts\activate

# 3. Installer les dépendances
pip install -r requirements.txt
```

## Utilisation

```bash
python app.py
```

L'adresse d'accès est affichée dans la console, par défaut <http://127.0.0.1:5000>. La base de données `database.db` est créée automatiquement au premier lancement.

Parcours typique :

1. **Paramètres** : renseigner l'adresse email qui recevra les alertes.
2. **Services** : ajouter un service en indiquant un nom, un protocole (`http` ou `tcp`), un hôte et un port.
3. **Tableau de bord** : suivre l'état des services en direct.
4. **Historique** : analyser l'évolution des mesures sur la période souhaitée.

## Fonctionnement de la supervision

- **Fréquence** : une vérification toutes les 10 secondes par service.
- **HTTP** : requête `GET http://<hôte>:<port>/`. Le service est considéré comme disponible si une réponse est reçue ; le code de statut et le temps de réponse sont enregistrés.
- **TCP** : tentative d'ouverture d'une connexion sur `<hôte>:<port>` ; le temps de connexion est enregistré.
- **Alertes** : un email est envoyé uniquement lors d'un **changement d'état** (disponible → en panne, ou en panne → disponible). La première mesure après le démarrage ne déclenche pas d'alerte.
- **Unicité** : deux services ne peuvent pas utiliser le même port.

## Limites actuelles

- Expéditeur d'alertes limité aux comptes **Gmail**.
- L'hôte d'un service doit être une **adresse IP** (ou `localhost`) ; les noms de domaine ne sont pas encore acceptés.
- Les vérifications HTTP utilisent `http://` (pas de HTTPS) et ciblent la racine `/`.
- Les mesures CPU, mémoire et disque sont lues à partir du processus qui écoute sur le port : elles supposent que le service supervisé s'exécute **sur la même machine** que l'application.
- Pas d'authentification sur l'interface : à utiliser sur un réseau de confiance ou derrière un proxy.

## Pistes d'amélioration

- Prise en charge d'autres fournisseurs SMTP (paramètres de serveur dans le `.env`).
- Support HTTPS et des noms de domaine.
- Authentification des utilisateurs.
- Nouveaux protocoles (ICMP, DNS, etc.).

## Auteur

Projet de mémoire de licence — *RANDRIAMANDROSOMANANA Mihaja Helisoa, Université de l'Itasy, année universitaire 2025-2026*.
