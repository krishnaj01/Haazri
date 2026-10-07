from pydantic import BaseModel, ConfigDict


class APIModel(BaseModel):
    """Base for response/request models; reads straight from ORM objects."""

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)


class Message(APIModel):
    message: str
