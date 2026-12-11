"""Import every table model so SQLModel.metadata is complete (used by Alembic).

Add new modules' models here.
"""

from app.modules.catalog.models import FoodType
from app.modules.files.models import Folder, StoredFile
from app.modules.households.models import Household, Membership
from app.modules.inventory.models import InventoryEvent, InventoryItem
from app.modules.kits.models import Kit
from app.modules.meal_plans.models import MealPlanEntry
from app.modules.recipes.models import FavoriteRecipe, Recipe, RecipeIngredient
from app.modules.shopping.models import ShoppingItem
from app.modules.users.models import User

__all__ = [
    "FavoriteRecipe",
    "Folder",
    "FoodType",
    "Household",
    "InventoryEvent",
    "InventoryItem",
    "Kit",
    "MealPlanEntry",
    "Membership",
    "Recipe",
    "RecipeIngredient",
    "ShoppingItem",
    "StoredFile",
    "User",
]
