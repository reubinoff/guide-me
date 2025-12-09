from pydantic import BaseModel


class PlaceResponse(BaseModel):
    place_id: int
    place_name: str
