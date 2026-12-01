from datetime import datetime, timedelta, timezone
from pwdlib import PasswordHash
from sqlmodel import Session

import crud
import models
from database import create_db_and_tables, engine

password_hasher = PasswordHash.recommended()


# ---------------------------------------------------------------------------
# Données de test
# ---------------------------------------------------------------------------

CATEGORIES = ["Burgers", "Accompagnements", "Boissons", "Desserts"]


# category=None -> produit sans catégorie (category_id facultatif)
PRODUCTS_SPEC = [
    # --- Produits "normaux" ---
    {"name": "Burger Classique", "price": 8.50, "stock": 30, "category": "Burgers",
     "description": "Steak haché, cheddar, salade, tomate, sauce maison"},
    {"name": "Burger Végétarien", "price": 8.00, "stock": 20, "category": "Burgers",
     "description": "Galette de légumes, cheddar, oignons confits"},
    {"name": "Frites Maison", "price": 3.00, "stock": 50, "category": "Accompagnements",
     "description": "Portion de frites fraîches"},
    {"name": "Cola 33cl", "price": 2.00, "stock": 40, "category": "Boissons",
     "description": "Canette fraîche 33cl"},
    {"name": "Eau Minérale 50cl", "price": 1.50, "stock": 60, "category": "Boissons",
     "description": "Bouteille d'eau plate 50cl"},
    {"name": "Cookie Chocolat", "price": 2.50, "stock": 25, "category": "Desserts",
     "description": "Cookie moelleux aux pépites de chocolat"},

    # --- Cas limites ---
    # Marqué indisponible par un admin (is_available=False)
    {"name": "Milkshake Vanille", "price": 4.00, "stock": 15, "category": "Desserts",
     "description": "Milkshake à la vanille", "is_available": False},
    # Disponible mais en rupture de stock (stock=0)
    {"name": "Tarte du Jour", "price": 3.50, "stock": 0, "category": "Desserts",
     "description": "Tarte maison du jour"},
    # Stock très faible : facile de provoquer un "Insufficient stock"
    {"name": "Burger Édition Limitée", "price": 12.00, "stock": 2, "category": "Burgers",
     "description": "Steak haché, cheddar vieilli, oignons caramélisés, sauce truffée"},
    # Sans catégorie et sans description
    {"name": "Sachet de Sauce", "price": 0.50, "stock": 100, "category": None},
    # Supprimé logiquement (is_deleted=True) : invisible dans la carte
    {"name": "Salade Composée", "price": 6.50, "stock": 10, "category": "Accompagnements",
     "description": "Salade verte, tomates, concombre, maïs, vinaigrette", "is_deleted": True},
]

# start / end : décalage en jours par rapport à aujourd'hui (end=None -> permanent)
MENUS_SPEC = [
    # --- Menus "normaux" ---
    {"name": "Menu Classique", "price": 11.50, "start": 0, "end": None,
     "description": "Burger Classique + Frites Maison + Cola 33cl",
     "items": [("Burger Classique", 1), ("Frites Maison", 1), ("Cola 33cl", 1)]},
    {"name": "Menu Veggie", "price": 11.00, "start": 0, "end": None,
     "description": "Burger Végétarien + Frites Maison + Eau Minérale 50cl",
     "items": [("Burger Végétarien", 1), ("Frites Maison", 1), ("Eau Minérale 50cl", 1)]},
    {"name": "Menu Étudiant Semaine", "price": 13.00, "start": 0, "end": 7,
     "description": "Burger Classique + Frites Maison + Cola 33cl + Cookie Chocolat",
     "items": [("Burger Classique", 1), ("Frites Maison", 1), ("Cola 33cl", 1), ("Cookie Chocolat", 1)]},

    # --- Cas limites ---
    # Quantités > 1 dans la composition (teste mp.quantity * quantité commandée)
    {"name": "Menu Duo", "price": 20.00, "start": 0, "end": None,
     "description": "2 Burgers Classiques + 2 Frites + 2 Colas",
     "items": [("Burger Classique", 2), ("Frites Maison", 2), ("Cola 33cl", 2)]},
    # Limité à un seul jour (start_date == end_date), ici demain
    {"name": "Menu du Jour", "price": 9.50, "start": 1, "end": 1,
     "description": "Burger Végétarien + Frites Maison",
     "items": [("Burger Végétarien", 1), ("Frites Maison", 1)]},
    # Pas encore valide (commence dans 30 jours)
    {"name": "Menu Futur", "price": 14.00, "start": 30, "end": None,
     "description": "Burger Édition Limitée + Frites Maison",
     "items": [("Burger Édition Limitée", 1), ("Frites Maison", 1)]},
    # Déjà expiré (terminé il y a 7 jours)
    {"name": "Menu Expiré", "price": 10.00, "start": -14, "end": -7,
     "description": "Burger Classique + Eau Minérale 50cl",
     "items": [("Burger Classique", 1), ("Eau Minérale 50cl", 1)]},
    # Désactivé par un admin (is_available=False)
    {"name": "Menu Indisponible", "price": 10.50, "start": 0, "end": None,
     "description": "Burger Végétarien + Cola 33cl", "is_available": False,
     "items": [("Burger Végétarien", 1), ("Cola 33cl", 1)]},
    # Supprimé logiquement (is_deleted=True)
    {"name": "Menu Supprimé", "price": 10.00, "start": 0, "end": None,
     "description": "Burger Classique + Cola 33cl", "is_deleted": True,
     "items": [("Burger Classique", 1), ("Cola 33cl", 1)]},
    # Contient un produit en rupture de stock -> stock du menu = 0
    {"name": "Menu Rupture", "price": 9.00, "start": 0, "end": None,
     "description": "Tarte du Jour + Cola 33cl",
     "items": [("Tarte du Jour", 1), ("Cola 33cl", 1)]},
    # Contient un produit indisponible -> menu inutilisable
    {"name": "Menu Produit Indisponible", "price": 9.00, "start": 0, "end": None,
     "description": "Milkshake Vanille + Frites Maison",
     "items": [("Milkshake Vanille", 1), ("Frites Maison", 1)]},
]

# (décalage en jours, motif) ; motif=None teste le champ facultatif "reason"
CLOSURES_SPEC = [
    (5, "Journée pédagogique"),
    (14, "Fermeture exceptionnelle"),
    (21, None),
]


# ---------------------------------------------------------------------------
# Fonctions de remplissage (chacune peut être relancée sans créer de doublons)
# ---------------------------------------------------------------------------

def seed_users(session: Session) -> dict[str, models.User]:
    users_spec = [
        ("admin", "admin123", models.UserRole.ADMIN),
        ("toto", "student123", models.UserRole.STANDARD),
        ("alice", "student123", models.UserRole.STANDARD),
        ("bad_student", "student123", models.UserRole.STANDARD),  # bloqué en fin de seed
    ]
    users: dict[str, models.User] = {}
    for username, password, role in users_spec:
        user = crud.get_user_by_username(session, username)
        if user is None:
            user = crud.create_user(
                session,
                username=username,
                password_hash=password_hasher.hash(password),
                role=role,
            )
        users[username] = user
    return users


def seed_categories(session: Session) -> dict[str, models.Category]:
    categories: dict[str, models.Category] = {}
    for name in CATEGORIES:
        cat = crud.get_category_by_name(session, name)
        if cat is None:
            cat = crud.create_category(session, name)
        categories[name] = cat
    return categories


def seed_products(session: Session, categories: dict[str, models.Category]) -> dict[str, models.Product]:
    products: dict[str, models.Product] = {}
    for spec in PRODUCTS_SPEC:
        prod = crud.get_product_by_name(session, spec["name"])
        if prod is None:
            cat_name = spec.get("category")
            prod = crud.create_product(
                session,
                name=spec["name"],
                price=spec["price"],
                stock=spec["stock"],
                description=spec.get("description"),
                category_id=categories[cat_name].id if cat_name else None,
                is_available=spec.get("is_available", True),
            )
            if spec.get("is_deleted", False):
                crud.delete_product(session, prod.id)
        products[spec["name"]] = prod
    return products


def seed_menus(session: Session, products: dict[str, models.Product], today) -> dict[str, models.Menu]:
    existing_menus = {m.name: m for m in crud.get_all_menus(session, include_deleted=True)}
    menus: dict[str, models.Menu] = {}
    for spec in MENUS_SPEC:
        name = spec["name"]
        if name in existing_menus:
            menus[name] = existing_menus[name]
            continue

        end_offset = spec["end"]
        menu = crud.create_menu(
            session,
            name=name,
            price=spec["price"],
            items=[(products[prod_name].id, qty) for prod_name, qty in spec["items"]],
            start_date=today + timedelta(days=spec["start"]),
            end_date=None if end_offset is None else today + timedelta(days=end_offset),
            description=spec["description"],
            is_available=spec.get("is_available", True),
        )
        if spec.get("is_deleted", False):
            crud.delete_menu(session, menu.id)
        menus[name] = menu
    return menus


def seed_closure_days(session: Session, today) -> None:
    for offset, reason in CLOSURES_SPEC:
        closure_date = today + timedelta(days=offset)
        if not crud.is_closure_day(session, closure_date):
            crud.create_closure_day(session, closure_date, reason=reason)


def seed_orders(
    session: Session,
    users: dict[str, models.User],
    products: dict[str, models.Product],
    menus: dict[str, models.Menu],
    today,
) -> None:
    tomorrow = today + timedelta(days=1)
    in_two_days = today + timedelta(days=2)

    # toto : une commande dans chaque état utile
    toto = users["toto"]
    if not crud.get_orders_by_user(session, toto.id):
        # PENDING : produit seul + menu
        crud.create_order(
            session,
            user_id=toto.id,
            pickup_date=tomorrow,
            product_items=[(products["Cookie Chocolat"].id, 1)],
            menu_items=[(menus["Menu Classique"].id, 1)],
        )

        # COMPLETED : plusieurs unités d'un produit + Menu Duo
        order = crud.create_order(
            session,
            user_id=toto.id,
            pickup_date=today,
            product_items=[(products["Burger Végétarien"].id, 2)],
            menu_items=[(menus["Menu Duo"].id, 1)],
        )
        crud.update_order_status(session, order.id, models.OrderStatus.COMPLETED)

        # CANCELLED : teste la restitution du stock (2 Menus Duo)
        order = crud.create_order(
            session,
            user_id=toto.id,
            pickup_date=in_two_days,
            menu_items=[(menus["Menu Duo"].id, 2)],
        )
        crud.update_order_status(session, order.id, models.OrderStatus.CANCELLED)

    # alice : une commande PENDING d'une autre utilisatrice
    alice = users["alice"]
    if not crud.get_orders_by_user(session, alice.id):
        crud.create_order(
            session,
            user_id=alice.id,
            pickup_date=tomorrow,
            product_items=[(products["Burger Classique"].id, 2)],
            menu_items=[(menus["Menu Veggie"].id, 1)],
        )

    # bad_student : commandes non honorées (NO_SHOW), puis compte bloqué.
    # Le blocage vient APRÈS les commandes, car create_order refuse un utilisateur bloqué.
    bad_student = users["bad_student"]
    if not crud.get_orders_by_user(session, bad_student.id):
        for pickup in (tomorrow, in_two_days):
            order = crud.create_order(
                session,
                user_id=bad_student.id,
                pickup_date=pickup,
                product_items=[(products["Frites Maison"].id, 1)],
            )
            crud.update_order_status(session, order.id, models.OrderStatus.NO_SHOW)
    if not bad_student.is_blocked:
        crud.set_user_blocked(session, bad_student.id, True)


def seed_database() -> None:
    create_db_and_tables()
    today = datetime.now(timezone.utc).date()

    with Session(engine) as session:
        users = seed_users(session)
        categories = seed_categories(session)
        products = seed_products(session, categories)
        menus = seed_menus(session, products, today)
        seed_closure_days(session, today)
        seed_orders(session, users, products, menus, today)

        print("Base de données initialisée avec succès !")


if __name__ == "__main__":
    seed_database()