"""Fake implementation of every /api/v1 route, served when FAKE_DATA=true.

Paths, parameters, status codes and schemas must stay identical to the real routers:
tests/test_fake_api.py compares both OpenAPI contracts and fails on any difference.
When a real route changes, change its twin here.
"""

import uuid
from datetime import UTC, date, datetime, timedelta

from fastapi import APIRouter, HTTPException, status

from app.core.config import settings
from app.fake.store import fold, store
from app.modules.catalog.schemas import FoodTypeRead
from app.modules.files.schemas import FolderRead, StoredFileRead
from app.modules.households.schemas import HouseholdCreate, HouseholdRead
from app.modules.inventory.models import ItemSource
from app.modules.inventory.schemas import (
    InventoryItemCreate,
    InventoryItemRead,
    InventoryItemUpdate,
)
from app.modules.kits.schemas import DetectionBatch, DetectionResult, KitPair, KitRead
from app.modules.meal_plans.schemas import MealPlanEntryCreate, MealPlanEntryRead
from app.modules.receipts.router import router as receipts_router
from app.modules.recipes.schemas import RecipeRead, RecipeSummary
from app.modules.shopping.schemas import ShoppingItemCreate, ShoppingItemRead
from app.modules.users.schemas import UserRead

fake_router = APIRouter()


def _not_found(what: str) -> HTTPException:
    return HTTPException(status.HTTP_404_NOT_FOUND, f"{what} not found")


def _household(household_id: uuid.UUID) -> uuid.UUID:
    if household_id not in store.households:
        raise _not_found("Household")
    return household_id


def _summary(recipe: RecipeRead) -> RecipeSummary:
    return RecipeSummary.model_validate(recipe.model_dump(exclude={"instructions", "ingredients"}))


# --- users ---

users = APIRouter(prefix="/users", tags=["users"])


@users.get("/me", response_model=UserRead)
async def read_me() -> UserRead:
    return store.user


@users.delete("/me", status_code=204)
async def delete_me() -> None:
    """No-op: the fake user always exists."""


# --- households ---

households = APIRouter(prefix="/households", tags=["households"])


@households.get("", response_model=list[HouseholdRead])
async def list_my_households() -> list[HouseholdRead]:
    return list(store.households.values())


@households.post("", response_model=HouseholdRead, status_code=201)
async def create_household(payload: HouseholdCreate) -> HouseholdRead:
    h = HouseholdRead(id=uuid.uuid4(), name=payload.name)
    store.households[h.id] = h
    for scoped in (store.inventory, store.shopping, store.meal_plan, store.folders):
        scoped[h.id] = {}
    return h


# --- catalog ---

catalog = APIRouter(prefix="/food-types", tags=["catalog"])


@catalog.get("", response_model=list[FoodTypeRead])
async def list_food_types(q: str | None = None) -> list[FoodTypeRead]:
    items = sorted(store.food_types.values(), key=lambda ft: fold(ft.name))
    if q:
        items = [ft for ft in items if fold(q) in fold(ft.name)]
    return items


# --- inventory ---

inventory = APIRouter(prefix="/households/{household_id}/inventory", tags=["inventory"])


def _expiring(item: InventoryItemRead) -> bool:
    limit = date.today() + timedelta(days=settings.expiry_warning_days)
    return item.expiry_date is not None and item.expiry_date <= limit


@inventory.get("", response_model=list[InventoryItemRead])
async def list_items(household_id: uuid.UUID, expiring: bool = False) -> list[InventoryItemRead]:
    items = list(store.inventory[_household(household_id)].values())
    if expiring:
        items = [i for i in items if _expiring(i)]
    # Soonest expiry first, items without a date last.
    return sorted(items, key=lambda i: (i.expiry_date is None, i.expiry_date or date.max))


@inventory.post("", response_model=InventoryItemRead, status_code=201)
async def create_item(household_id: uuid.UUID, payload: InventoryItemCreate) -> InventoryItemRead:
    item = InventoryItemRead(
        **payload.model_dump(),
        id=uuid.uuid4(),
        household_id=_household(household_id),
        expiry_estimated=False,
        source=ItemSource.manual,
    )
    store.inventory[household_id][item.id] = item
    return item


@inventory.patch("/{item_id}", response_model=InventoryItemRead)
async def update_item(
    household_id: uuid.UUID, item_id: uuid.UUID, payload: InventoryItemUpdate
) -> InventoryItemRead:
    items = store.inventory[_household(household_id)]
    if item_id not in items:
        raise _not_found("Item")
    changes = payload.model_dump(exclude_unset=True)
    if "expiry_date" in changes:
        changes["expiry_estimated"] = False  # set by the user
    items[item_id] = items[item_id].model_copy(update=changes)
    return items[item_id]


@inventory.delete("/{item_id}", status_code=204)
async def remove_item(household_id: uuid.UUID, item_id: uuid.UUID, discarded: bool = False) -> None:
    items = store.inventory[_household(household_id)]
    if items.pop(item_id, None) is None:
        raise _not_found("Item")


# --- shopping ---

shopping = APIRouter(prefix="/households/{household_id}/shopping-list", tags=["shopping"])


@shopping.get("", response_model=list[ShoppingItemRead])
async def list_shopping_items(household_id: uuid.UUID) -> list[ShoppingItemRead]:
    return list(store.shopping[_household(household_id)].values())


@shopping.post("", response_model=ShoppingItemRead, status_code=201)
async def add_shopping_item(
    household_id: uuid.UUID, payload: ShoppingItemCreate
) -> ShoppingItemRead:
    item = ShoppingItemRead(**payload.model_dump(), id=uuid.uuid4(), checked=False, suggested=False)
    store.shopping[_household(household_id)][item.id] = item
    return item


@shopping.delete("/{item_id}", status_code=204)
async def delete_shopping_item(household_id: uuid.UUID, item_id: uuid.UUID) -> None:
    if store.shopping[_household(household_id)].pop(item_id, None) is None:
        raise _not_found("Item")


# --- recipes ---

recipes = APIRouter(prefix="/recipes", tags=["recipes"])


@recipes.get("", response_model=list[RecipeSummary])
async def search_recipes(q: str | None = None) -> list[RecipeSummary]:
    found = store.recipes.values()
    if q:
        found = [r for r in found if fold(q) in fold(r.title)]
    return [_summary(r) for r in found]


@recipes.get("/suggestions", response_model=list[RecipeSummary])
async def suggest_recipes(household_id: uuid.UUID) -> list[RecipeSummary]:
    """Recipes using what is in the fridge, those saving expiring food first.

    Stand-in for the LLM suggestions (SCRUM-37): a simple ingredient match.
    """
    items = store.inventory[_household(household_id)].values()
    available = {i.food_type_id for i in items}
    expiring = {i.food_type_id for i in items if _expiring(i)}
    scored = []
    for r in store.recipes.values():
        used = {ing.food_type_id for ing in r.ingredients} - {None}
        if used & available:
            scored.append((len(used & expiring), len(used & available), r))
    scored.sort(key=lambda s: (s[0], s[1]), reverse=True)
    return [_summary(r) for _, _, r in scored]


@recipes.get("/{recipe_id}", response_model=RecipeRead)
async def get_recipe(recipe_id: uuid.UUID) -> RecipeRead:
    if recipe_id not in store.recipes:
        raise _not_found("Recipe")
    return store.recipes[recipe_id]


@recipes.put("/{recipe_id}/favorite", status_code=204)
async def add_favorite(recipe_id: uuid.UUID) -> None:
    if recipe_id not in store.recipes:
        raise _not_found("Recipe")
    store.favorite_recipe_ids.add(recipe_id)


@recipes.delete("/{recipe_id}/favorite", status_code=204)
async def remove_favorite(recipe_id: uuid.UUID) -> None:
    store.favorite_recipe_ids.discard(recipe_id)


# --- meal plans ---

meal_plans = APIRouter(prefix="/households/{household_id}/meal-plan", tags=["meal plans"])


@meal_plans.get("", response_model=list[MealPlanEntryRead])
async def list_entries(household_id: uuid.UUID, start: date, end: date) -> list[MealPlanEntryRead]:
    entries = store.meal_plan[_household(household_id)].values()
    return sorted((e for e in entries if start <= e.day <= end), key=lambda e: e.day)


@meal_plans.post("", response_model=MealPlanEntryRead, status_code=201)
async def add_entry(household_id: uuid.UUID, payload: MealPlanEntryCreate) -> MealPlanEntryRead:
    entries = store.meal_plan[_household(household_id)]
    if payload.recipe_id not in store.recipes:
        raise _not_found("Recipe")
    entry = MealPlanEntryRead(**payload.model_dump(), id=uuid.uuid4())
    entries[entry.id] = entry
    return entry


# --- files ---

files = APIRouter(prefix="/households/{household_id}/folders", tags=["files"])


@files.get("", response_model=list[FolderRead])
async def list_folders(household_id: uuid.UUID) -> list[FolderRead]:
    return list(store.folders[_household(household_id)].values())


@files.get("/{folder_id}/files", response_model=list[StoredFileRead])
async def list_files(household_id: uuid.UUID, folder_id: uuid.UUID) -> list[StoredFileRead]:
    if folder_id not in store.folders[_household(household_id)]:
        raise _not_found("Folder")
    return store.files.get(folder_id, [])


# --- kits ---

kits = APIRouter(tags=["kits"])


@kits.post("/households/{household_id}/kits", response_model=KitRead, status_code=201)
async def pair_kit(household_id: uuid.UUID, payload: KitPair) -> KitRead:
    _household(household_id)
    if any(k.serial_number == payload.serial_number for k in store.kits.values()):
        raise HTTPException(status.HTTP_409_CONFLICT, "Kit already paired")
    kit = KitRead(
        id=uuid.uuid4(),
        serial_number=payload.serial_number,
        name=payload.name,
        household_id=household_id,
        last_seen_at=None,
    )
    store.kits[kit.id] = kit
    return kit


@kits.get("/households/{household_id}/kits", response_model=list[KitRead])
async def list_kits(household_id: uuid.UUID) -> list[KitRead]:
    _household(household_id)
    return [k for k in store.kits.values() if k.household_id == household_id]


def _device_kit() -> KitRead:
    # No kit token yet (SCRUM-111): every device call is the first kit's.
    return next(iter(store.kits.values()))


@kits.post("/kit/detections", response_model=DetectionResult)
async def push_detections(payload: DetectionBatch) -> DetectionResult:
    """V1 rule: known item in inventory -> exit, otherwise -> entry (SCRUM-81)."""
    if payload.session_id in store.detection_sessions:
        return store.detection_sessions[payload.session_id]

    kit = _device_kit()
    items = store.inventory[kit.household_id]
    entries = exits = 0
    for d in payload.detections:
        food_type = store.food_type_for(d.label)
        known = next(
            (
                i
                for i in items.values()
                if fold(i.name) == fold(d.label)
                or (food_type is not None and i.food_type_id == food_type.id)
            ),
            None,
        )
        if known is not None:
            exits += 1
            left = known.quantity - d.quantity
            if left > 0:
                items[known.id] = known.model_copy(update={"quantity": left})
            else:
                del items[known.id]
        else:
            entries += 1
            shelf_life = food_type.default_shelf_life_days if food_type else None
            estimated = d.expiry_date is None
            expiry = d.expiry_date
            if estimated and shelf_life is not None:
                expiry = date.today() + timedelta(days=shelf_life)
            item = InventoryItemRead(
                id=uuid.uuid4(),
                household_id=kit.household_id,
                name=d.label,
                food_type_id=food_type.id if food_type else None,
                quantity=d.quantity,
                unit=None,
                expiry_date=expiry,
                expiry_estimated=estimated,
                source=ItemSource.kit,
            )
            items[item.id] = item

    store.kits[kit.id] = kit.model_copy(update={"last_seen_at": datetime.now(UTC)})
    result = DetectionResult(accepted=len(payload.detections), entries=entries, exits=exits)
    store.detection_sessions[payload.session_id] = result
    return result


@kits.post("/kit/heartbeat", status_code=204)
async def heartbeat() -> None:
    kit = _device_kit()
    store.kits[kit.id] = kit.model_copy(update={"last_seen_at": datetime.now(UTC)})


for r in (users, households, catalog, inventory, shopping, recipes, meal_plans, files, kits):
    fake_router.include_router(r)

# Receipt scanning needs no database: the real router is served as is, so both contracts match.
fake_router.include_router(receipts_router)


# --- outside /api/v1: not part of the real API ---

control_router = APIRouter(prefix="/fake", tags=["fake data"])


@control_router.post("/reset", status_code=204)
async def reset() -> None:
    """Restore the initial fake data (for front-end tests)."""
    store.reset()
