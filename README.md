# Pol-eat-heck : Base de données (`4a-isi-projet-db`)

Modélisation des données, schémas SQLite/SQLModel, logique d'accès aux données et scripts d'administration de l'application **Pol-eat-heck**, une application web de menus permanents à la semaine avec système de réservation (projet 4A ISI, Polytech Dijon).

Le paiement n'est pas géré par l'application : il se fait directement lors de la récupération de la commande.

## Équipe et dépôts liés

- **Collaborateurs :** `@Tolram89`, `@Natkbz`, `@dcr29`
- **Back-end (FastAPI) :** [4a-isi-projet-back](https://github.com/Natkbz/4a-isi-projet-back)
- **Front-end (HTML/CSS/JS) :** [4a-isi-projet-front](https://github.com/dcr29/4a-isi-projet-front)

Ce dépôt correspond à la partie **base de données** du projet. Il est intégré au back-end sous forme de **submodule Git**.

## Contenu du dépôt

| Fichier | Rôle |
| --- | --- |
| `models.py` | Modèles SQLModel : tables, contraintes et relations |
| `database.py` | Moteur SQLite, création des tables, session de base de données |
| `crud.py` | Fonctions d'accès aux données et règles métier (commandes, stocks, menus...) |
| `seed.py` | Remplissage de la base avec des données de test |
| `create_admin.py` | Création d'un compte administrateur en ligne de commande |
| `requirements.txt` | Dépendances Python |
| `docs/` | Documentation de conception ([diagramme de la base](docs/diagramme_db.md)) |

## Conception

Le diagramme complet de la base (diagramme de classes Mermaid) est disponible dans [`docs/diagramme_db.md`](docs/diagramme_db.md).

La base contient dix tables :

| Table | Description |
| --- | --- |
| `User` | Utilisateurs (nom d'utilisateur unique, mot de passe haché, rôle, état bloqué ou non) |
| `Category` | Catégories de produits |
| `Product` | Produits à la carte (prix, stock, disponibilité) |
| `Menu` | Menus (prix propre, période de validité, disponibilité) |
| `MenuProduct` | Table d'association : produits composant un menu, avec quantité |
| `Order` | Commandes d'un utilisateur (date de retrait, statut) |
| `OrderProduct` | Lignes de commande portant sur des produits |
| `OrderMenu` | Lignes de commande portant sur des menus |
| `OrderMenuProduct` | Copie de la composition d'un menu au moment de la commande (produits et quantités) |
| `ClosureDay` | Jours de fermeture définis par les administrateurs |

### Règles métier

- **Rôles (`UserRole`) :** `STANDARD` (valeur `standard`) ou `ADMIN` (valeur `admin`).
- **Statuts de commande (`OrderStatus`) :** `PENDING` (`pending`), `COMPLETED` (`completed`), `CANCELLED` (`cancelled`), `NO_SHOW` (`no_show`).
- **Disponibilité d'un menu :**
  - permanent si `end_date` vaut `NULL` ;
  - limité à un seul jour si `start_date == end_date` ;
  - valide sur une période donnée dans les autres cas.
- **Suppression logique (soft delete) :** les produits et menus supprimés sont marqués `is_deleted = true` (et `is_available = false`) afin de conserver l'intégrité de l'historique des commandes.
- **Composition figée :** à la commande d'un menu, sa composition est copiée dans `OrderMenuProduct`. Le menu peut ensuite être modifié sans fausser la restitution du stock en cas d'annulation.
- **Prix figé :** `OrderProduct.unit_price` et `OrderMenu.unit_price` enregistrent le prix au moment de la commande (prix du produit pour une ligne produit, prix du menu pour une ligne menu). Une modification ultérieure du catalogue n'altère donc pas les commandes passées.

### Règles appliquées par `crud.py`

Ces règles ne sont pas garanties par le schéma SQL : elles sont vérifiées par les fonctions de `crud.py`.

- **Création d'une commande :** elle est refusée si l'utilisateur est bloqué, si la date de retrait est passée ou tombe un jour de fermeture, si un produit ou un menu est supprimé ou indisponible, si un menu n'est pas valide à la date de retrait, ou si le stock est insuffisant.
- **Stock :** il est décrémenté à la création de la commande (en comptant les produits des menus commandés) et restitué si la commande passe à `CANCELLED` (d'après la composition figée des menus, pas leur composition actuelle). La disponibilité d'un menu se déduit du stock de ses produits et n'est pas stockée.
- **Statuts :** seule une commande `PENDING` peut changer de statut.
- **Menus :** un menu contient au moins un produit, et `end_date` ne peut pas précéder `start_date`.
- **Unicité :** les noms de produits sont vérifiés par le code (et non par une contrainte SQL).

### Choix techniques

- Base **SQLite**, stockée dans le fichier `poleatheck.sqlite` à côté de `database.py` (créé au premier lancement).
- Accès via **SQLModel** (SQLAlchemy).
- Les clés étrangères sont activées à chaque connexion (`PRAGMA foreign_keys=ON`), car SQLite ne les applique pas par défaut.
- `check_same_thread=False` est nécessaire pour utiliser la base depuis FastAPI, qui traite les requêtes dans plusieurs threads.

## Installation

Ce dépôt n'est pas destiné à être installé seul : il est utilisé comme submodule du dépôt [4a-isi-projet-back](https://github.com/Tolram89/4a-isi-projet-back). L'installation de l'environnement (venv, dépendances, lancement de l'API) est décrite dans le README du back-end.

Pour récupérer le back-end avec ce submodule :

```bash
git clone --recurse-submodules https://github.com/Tolram89/4a-isi-projet-back.git
```

Si le back-end est déjà cloné sans le submodule :

```bash
git submodule update --init --recursive
```

> Après une modification de ce dépôt, le back-end doit enregistrer le nouveau commit du submodule pour en bénéficier.

## Utilisation des scripts

Les scripts se lancent depuis la **racine du dépôt back-end**, où ce dépôt se trouve dans le dossier `db/`, avec l'environnement virtuel du back-end activé. Le fichier `poleatheck.sqlite` est alors créé dans `db/`.

Remplir la base avec des données de test (comptes, catégories, produits, menus, jour de fermeture, commande exemple) :

```bash
python db/seed.py
```

Créer un compte administrateur (uniquement en ligne de commande, conformément au cahier des charges) :

```bash
python db/create_admin.py --username <nom_utilisateur>
```

Sans l'option `--username`, le nom est demandé au clavier. Le mot de passe est saisi de façon masquée, puis une seconde fois pour confirmation.

> Les comptes administrateurs ne peuvent pas être créés depuis l'application web.

## Sécurité

- Les mots de passe ne sont **jamais** stockés en clair : seul `password_hash` est enregistré (hachage avec `pwdlib`).
- `seed.py` crée des comptes avec des mots de passe connus (`admin`, `toto`, `bad_student`). Il est réservé au **développement et aux démonstrations** : ne jamais l'exécuter sur une base de production.
- Le fichier `poleatheck.sqlite` ne doit pas être versionné (voir `.gitignore`).