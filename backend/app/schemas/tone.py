from pydantic import BaseModel, Field


class ToneOut(BaseModel):
    key: str
    name: str
    description: str
    builtin: bool = True


class ToneCreate(BaseModel):
    name: str = Field(min_length=1, max_length=12)
    description: str = Field(min_length=1, max_length=1000)
