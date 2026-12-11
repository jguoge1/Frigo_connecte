from sqlmodel import Field

from app.db.base import UUIDModel


class FoodType(UUIDModel, table=True):
    """Reference list of foods; bridges YOLO classes and default shelf life (SCRUM-79, 92)."""

    __tablename__ = "food_types"

    name: str = Field(max_length=100, unique=True)
    category: str | None = Field(default=None, max_length=50)
    default_shelf_life_days: int | None = None
    yolo_class: str | None = Field(default=None, max_length=100, unique=True)
