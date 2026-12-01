# Diagramme de la base de données : Pol-eat-heck

Schéma de la base SQLite, tel que défini dans `models.py`.

## Diagramme de classes

```mermaid
classDiagram
    class User {
        +int id PK
        +string username UK
        +string password_hash
        +UserRole role
        +bool is_blocked
        +datetime created_at
    }

    class Category {
        +int id PK
        +string name UK
    }

    class Product {
        +int id PK
        +string name
        +string description NULL
        +float price
        +int stock
        +bool is_available
        +bool is_deleted
        +int category_id FK NULL
    }

    class Menu {
        +int id PK
        +string name
        +string description NULL
        +float price
        +date start_date
        +date end_date NULL
        +bool is_available
        +bool is_deleted
    }

    class MenuProduct {
        +int menu_id PK FK
        +int product_id PK FK
        +int quantity
    }

    class Order {
        +int id PK
        +int user_id FK
        +datetime created_at
        +date pickup_date
        +OrderStatus status
    }

    class OrderProduct {
        +int id PK
        +int order_id FK
        +int product_id FK
        +int quantity
        +float unit_price
    }

    class OrderMenu {
        +int id PK
        +int order_id FK
        +int menu_id FK
        +int quantity
        +float unit_price
    }

    class OrderMenuProduct {
        +int order_menu_id PK FK
        +int product_id PK FK
        +int quantity
    }

    class ClosureDay {
        +int id PK
        +date closure_date UK
        +string reason NULL
    }

    class UserRole {
        <<enumeration>>
        STANDARD
        ADMIN
    }

    class OrderStatus {
        <<enumeration>>
        PENDING
        COMPLETED
        CANCELLED
        NO_SHOW
    }

    User "1" --> "0..*" Order : passe
    Category "1" --> "0..*" Product : classe
    Order "1" *-- "0..*" OrderProduct : contient
    OrderProduct "0..*" --> "1" Product : référence
    Order "1" *-- "0..*" OrderMenu : contient
    OrderMenu "0..*" --> "1" Menu : référence
    OrderMenu "1" *-- "0..*" OrderMenuProduct : copie la composition
    OrderMenuProduct "0..*" --> "1" Product : référence
    Menu "1" *-- "1..*" MenuProduct : se compose de
    MenuProduct "0..*" --> "1" Product : inclut
    User ..> UserRole : role
    Order ..> OrderStatus : status
```

`NULL` signale un champ facultatif. `ClosureDay` n'a aucune relation : elle est consultée par date lors de la création d'une commande.

## Contraintes du schéma

| Table | Contrainte |
| --- | --- |
| `User` | `username` unique et indexé ; `role` vaut `standard` par défaut ; `is_blocked` vaut `false` par défaut |
| `Category` | `name` unique et indexé |
| `Product` | `price >= 0`, `stock >= 0` ; `category_id` facultatif |
| `Menu` | `price >= 0` ; `start_date` vaut la date du jour par défaut ; `end_date` facultative |
| `MenuProduct` | clé primaire composite (`menu_id`, `product_id`) ; `quantity >= 1` |
| `Order` | `status` vaut `pending` par défaut |
| `OrderProduct`, `OrderMenu` | `quantity >= 1`, `unit_price >= 0` |
| `OrderMenuProduct` | clé primaire composite (`order_menu_id`, `product_id`) ; `quantity >= 1` |
| `ClosureDay` | `closure_date` unique et indexée |

Les clés étrangères sont appliquées par SQLite grâce à `PRAGMA foreign_keys=ON`, activé à chaque connexion dans `database.py`.

## Choix de conception

- **`unit_price` dans les lignes de commande :** le prix est copié au moment de la commande. Les prix du catalogue peuvent changer, mais le montant d'une commande passée doit rester celui qui a été annoncé à l'utilisateur. Un menu a son propre prix (`Menu.price`), distinct de la somme de ses produits.
- **`MenuProduct` :** table d'association portant une quantité (par exemple 2 boissons dans un menu), ce qui justifie une table dédiée et non une simple relation plusieurs-à-plusieurs.
- **`OrderProduct` / `OrderMenu` séparées :** une commande peut mélanger produits seuls et menus, chaque type référençant une table différente.
- **`OrderMenuProduct` (composition figée) :** à la commande d'un menu, la composition du menu (produits et quantité par menu) est copiée dans cette table. Un menu peut être modifié après coup (`update_menu`) : l'annulation d'une commande restitue le stock d'après cette copie, et non d'après la composition actuelle du menu. C'est le même principe que `unit_price`, appliqué à la composition.
- **Suppression logique (`is_deleted`) :** un produit ou un menu supprimé reste en base pour que l'historique des commandes continue de pointer vers lui.
- **Stock déduit :** le stock d'un menu n'est pas stocké, il se calcule à partir du stock de ses produits (`crud.get_menu_available_stock`).

## Cycle de vie d'une commande

```mermaid
stateDiagram-v2
    [*] --> PENDING : création (stock décrémenté)
    PENDING --> COMPLETED : retirée
    PENDING --> CANCELLED : annulée (stock restitué)
    PENDING --> NO_SHOW : non honorée
    COMPLETED --> [*]
    CANCELLED --> [*]
    NO_SHOW --> [*]
```

Seule une commande `PENDING` peut changer de statut.