"""In-memory fake data for FAKE_DATA mode.

IDs are stable (uuid5 of a name), so the front end can hardcode them in its tests.
Dates are relative to the day the store is built, so "expiring soon" always has content.
"""

import unicodedata
import uuid
from datetime import UTC, date, datetime, timedelta

from app.modules.catalog.schemas import FoodTypeRead
from app.modules.files.schemas import FolderRead, StoredFileRead
from app.modules.households.schemas import HouseholdRead
from app.modules.inventory.models import ItemSource
from app.modules.inventory.schemas import InventoryItemRead
from app.modules.kits.schemas import DetectionResult, KitRead
from app.modules.meal_plans.models import MealSlot
from app.modules.meal_plans.schemas import MealPlanEntryRead
from app.modules.recipes.models import Visibility
from app.modules.recipes.schemas import IngredientRead, RecipeRead
from app.modules.shopping.schemas import ShoppingItemRead
from app.modules.users.schemas import UserRead

_NAMESPACE = uuid.UUID("3f1c2a52-8a7e-4c55-9a43-0f6e2f0b1a00")


def fake_id(kind: str, name: str) -> uuid.UUID:
    return uuid.uuid5(_NAMESPACE, f"{kind}:{name}")


def fold(text: str) -> str:
    """Case- and accent-insensitive form, for searches and label matching."""
    decomposed = unicodedata.normalize("NFKD", text)
    return "".join(c for c in decomposed if not unicodedata.combining(c)).casefold().strip()


USER_ID = fake_id("user", "camille")
HOUSEHOLD_ID = fake_id("household", "coloc")
KIT_ID = fake_id("kit", "FRIG0-KIT-0001")

# name, category, default shelf life (days)
_FOOD_TYPES: list[tuple[str, str, int | None]] = [
    ("lait", "produits laitiers", 7),
    ("yaourt", "produits laitiers", 21),
    ("beurre", "produits laitiers", 60),
    ("crème fraîche", "produits laitiers", 14),
    ("fromage râpé", "produits laitiers", 21),
    ("œufs", "œufs", 28),
    ("poulet", "viande", 3),
    ("jambon", "charcuterie", 5),
    ("tomate", "légumes", 7),
    ("courgette", "légumes", 7),
    ("carotte", "légumes", 21),
    ("salade", "légumes", 5),
    ("pomme", "fruits", 30),
    ("citron", "fruits", 21),
    ("pâtes", "épicerie", None),
    ("riz", "épicerie", None),
]

# name, food type, quantity, unit, expiry (days from today, None = none), estimated, source
_INVENTORY: list[tuple[str, str, float, str | None, int | None, bool, ItemSource]] = [
    ("Jambon", "jambon", 4, "tranches", -1, False, ItemSource.manual),
    ("Blanc de poulet", "poulet", 300, "g", 0, False, ItemSource.manual),
    ("Yaourt nature", "yaourt", 4, None, 1, False, ItemSource.kit),
    ("Tomate", "tomate", 3, None, 2, True, ItemSource.kit),
    ("Crème fraîche", "crème fraîche", 20, "cl", 3, False, ItemSource.manual),
    ("Courgette", "courgette", 2, None, 4, True, ItemSource.kit),
    ("Lait demi-écrémé", "lait", 1, "L", 5, False, ItemSource.manual),
    ("Fromage râpé", "fromage râpé", 200, "g", 9, False, ItemSource.manual),
    ("Œufs", "œufs", 6, None, 12, False, ItemSource.manual),
    ("Carotte", "carotte", 5, None, 15, True, ItemSource.kit),
    ("Beurre", "beurre", 250, "g", 30, False, ItemSource.manual),
    ("Pâtes", "pâtes", 500, "g", None, True, ItemSource.manual),
]

# label, food type, quantity, unit, checked, suggested
_SHOPPING: list[tuple[str, str | None, float | None, str | None, bool, bool]] = [
    ("Baguette", None, 1, None, False, False),
    ("Lait", "lait", 2, "L", False, False),
    ("Citron", "citron", 2, None, False, True),
    ("Riz", "riz", 1, "kg", True, False),
]

# title, servings, prep minutes, visibility, instructions, ingredients
_RECIPES: list[
    tuple[str, int, int, Visibility, str, list[tuple[str, str | None, float | None, str | None]]]
] = [
    (
        "Omelette aux courgettes",
        2,
        15,
        Visibility.catalog,
        "Couper la courgette en dés et la faire revenir 5 min. Battre les œufs, "
        "ajouter le fromage, verser sur la courgette et cuire à feu doux.",
        [
            ("Œufs", "œufs", 4, None),
            ("Courgette", "courgette", 1, None),
            ("Fromage râpé", "fromage râpé", 50, "g"),
        ],
    ),
    (
        "Pâtes à la crème et au jambon",
        2,
        20,
        Visibility.catalog,
        "Cuire les pâtes. Pendant ce temps, faire chauffer la crème avec le jambon "
        "coupé en lanières. Mélanger, parsemer de fromage.",
        [
            ("Pâtes", "pâtes", 250, "g"),
            ("Jambon", "jambon", 4, "tranches"),
            ("Crème fraîche", "crème fraîche", 20, "cl"),
            ("Fromage râpé", "fromage râpé", 50, "g"),
        ],
    ),
    (
        "Poulet aux tomates",
        2,
        30,
        Visibility.catalog,
        "Dorer le poulet coupé en morceaux, ajouter les tomates en quartiers, "
        "laisser mijoter 20 min. Servir avec du riz.",
        [
            ("Blanc de poulet", "poulet", 300, "g"),
            ("Tomate", "tomate", 3, None),
            ("Riz", "riz", 150, "g"),
        ],
    ),
    (
        "Salade de tomates",
        2,
        10,
        Visibility.catalog,
        "Couper les tomates en rondelles, assaisonner d'huile d'olive, sel et poivre.",
        [
            ("Tomate", "tomate", 3, None),
            ("Huile d'olive", None, 2, "c. à soupe"),
        ],
    ),
    (
        "Gratin de courgettes de Camille",
        4,
        45,
        Visibility.private,
        "Trancher les courgettes, les disposer dans un plat. Mélanger crème, œufs et "
        "fromage, verser par-dessus. Four à 180 °C pendant 35 min.",
        [
            ("Courgette", "courgette", 2, None),
            ("Crème fraîche", "crème fraîche", 20, "cl"),
            ("Œufs", "œufs", 2, None),
            ("Fromage râpé", "fromage râpé", 100, "g"),
        ],
    ),
]


class FakeStore:
    """All fake data, per household where the real API scopes it per household."""

    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        today = date.today()
        now = datetime.now(UTC)

        self.user = UserRead(id=USER_ID, email="camille@example.com", display_name="Camille")
        self.households: dict[uuid.UUID, HouseholdRead] = {
            HOUSEHOLD_ID: HouseholdRead(id=HOUSEHOLD_ID, name="Coloc Frig0"),
        }

        self.food_types: dict[uuid.UUID, FoodTypeRead] = {}
        for name, category, shelf_life in _FOOD_TYPES:
            ft = FoodTypeRead(
                id=fake_id("food_type", name),
                name=name,
                category=category,
                default_shelf_life_days=shelf_life,
            )
            self.food_types[ft.id] = ft

        self.inventory: dict[uuid.UUID, dict[uuid.UUID, InventoryItemRead]] = {HOUSEHOLD_ID: {}}
        for name, food, qty, unit, days, estimated, source in _INVENTORY:
            item = InventoryItemRead(
                id=fake_id("inventory_item", name),
                household_id=HOUSEHOLD_ID,
                name=name,
                food_type_id=fake_id("food_type", food),
                quantity=qty,
                unit=unit,
                expiry_date=None if days is None else today + timedelta(days=days),
                expiry_estimated=estimated,
                source=source,
            )
            self.inventory[HOUSEHOLD_ID][item.id] = item

        self.shopping: dict[uuid.UUID, dict[uuid.UUID, ShoppingItemRead]] = {HOUSEHOLD_ID: {}}
        for label, food, qty, unit, checked, suggested in _SHOPPING:
            s = ShoppingItemRead(
                id=fake_id("shopping_item", label),
                label=label,
                food_type_id=fake_id("food_type", food) if food else None,
                quantity=qty,
                unit=unit,
                checked=checked,
                suggested=suggested,
            )
            self.shopping[HOUSEHOLD_ID][s.id] = s

        self.recipes: dict[uuid.UUID, RecipeRead] = {}
        for title, servings, prep, visibility, instructions, ingredients in _RECIPES:
            r = RecipeRead(
                id=fake_id("recipe", title),
                title=title,
                servings=servings,
                prep_minutes=prep,
                visibility=visibility,
                instructions=instructions,
                ingredients=[
                    IngredientRead(
                        label=label,
                        food_type_id=fake_id("food_type", food) if food else None,
                        quantity=qty,
                        unit=unit,
                    )
                    for label, food, qty, unit in ingredients
                ],
            )
            self.recipes[r.id] = r
        self.favorite_recipe_ids: set[uuid.UUID] = {fake_id("recipe", "Omelette aux courgettes")}

        self.meal_plan: dict[uuid.UUID, dict[uuid.UUID, MealPlanEntryRead]] = {HOUSEHOLD_ID: {}}
        for days, slot, title in [
            (0, MealSlot.dinner, "Pâtes à la crème et au jambon"),
            (1, MealSlot.lunch, "Salade de tomates"),
            (1, MealSlot.dinner, "Omelette aux courgettes"),
            (3, MealSlot.dinner, "Poulet aux tomates"),
        ]:
            e = MealPlanEntryRead(
                id=fake_id("meal_plan_entry", f"{days}-{slot}"),
                recipe_id=fake_id("recipe", title),
                day=today + timedelta(days=days),
                slot=slot,
                servings=2,
            )
            self.meal_plan[HOUSEHOLD_ID][e.id] = e

        receipts = fake_id("folder", "Tickets de caisse")
        receipts_nov = fake_id("folder", "Novembre")
        warranties = fake_id("folder", "Garanties")
        self.folders: dict[uuid.UUID, dict[uuid.UUID, FolderRead]] = {
            HOUSEHOLD_ID: {
                receipts: FolderRead(id=receipts, parent_id=None, name="Tickets de caisse"),
                receipts_nov: FolderRead(id=receipts_nov, parent_id=receipts, name="Novembre"),
                warranties: FolderRead(id=warranties, parent_id=None, name="Garanties"),
            }
        }
        self.files: dict[uuid.UUID, list[StoredFileRead]] = {receipts: [], warranties: []}
        self.files[receipts_nov] = [
            StoredFileRead(
                id=fake_id("file", name),
                folder_id=receipts_nov,
                name=name,
                content_type=content_type,
                size_bytes=size,
            )
            for name, content_type, size in [
                ("ticket-carrefour-2026-11-20.pdf", "application/pdf", 84_213),
                ("ticket-monoprix-2026-11-15.jpg", "image/jpeg", 1_203_442),
            ]
        ]
        self.files[warranties] = [
            StoredFileRead(
                id=fake_id("file", "garantie-frigo.pdf"),
                folder_id=warranties,
                name="garantie-frigo.pdf",
                content_type="application/pdf",
                size_bytes=312_877,
            )
        ]

        self.kits: dict[uuid.UUID, KitRead] = {
            KIT_ID: KitRead(
                id=KIT_ID,
                serial_number="FRIG0-KIT-0001",
                name="Frigo cuisine",
                household_id=HOUSEHOLD_ID,
                last_seen_at=now - timedelta(minutes=2),
            )
        }
        # session_id -> result, so a retried batch from the Pi is not applied twice
        self.detection_sessions: dict[uuid.UUID, DetectionResult] = {}

    def food_type_for(self, label: str) -> FoodTypeRead | None:
        key = fold(label)
        return next((ft for ft in self.food_types.values() if fold(ft.name) == key), None)


store = FakeStore()
