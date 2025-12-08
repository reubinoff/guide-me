from pydantic import BaseModel


class PlaceResponse(BaseModel):
    place_id: str
