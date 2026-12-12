from pydantic import BaseModel


class AssistantOut(BaseModel):
    key: str
    name: str
    description: str
    greeting: str
    default_tone_key: str
    default_max_reply_len: int
