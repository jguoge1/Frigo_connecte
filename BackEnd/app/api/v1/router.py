from fastapi import APIRouter

from app.modules.catalog.router import router as catalog_router
from app.modules.files.router import router as files_router
from app.modules.households.router import router as households_router
from app.modules.inventory.router import router as inventory_router
from app.modules.kits.router import router as kits_router
from app.modules.meal_plans.router import router as meal_plans_router
from app.modules.receipts.router import router as receipts_router
from app.modules.recipes.router import router as recipes_router
from app.modules.shopping.router import router as shopping_router
from app.modules.users.router import router as users_router

api_router = APIRouter()

for r in (
    users_router,
    households_router,
    catalog_router,
    inventory_router,
    shopping_router,
    recipes_router,
    meal_plans_router,
    files_router,
    kits_router,
    receipts_router,
):
    api_router.include_router(r)