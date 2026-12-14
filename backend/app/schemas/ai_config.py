from uuid import UUID

from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel


class AIConfigOut(BaseModel):
    id: UUID
    conversation_id: UUID
    ai_name: str
    user_name: str
    tone_template_id: UUID | None = None
    tone_key: str | None = None
    tone_text: str
    max_reply_len: int
    assistant_system_prompt: str
    assistant_preset_version: int
    version: int

    model_config = ConfigDict(
        from_attributes=True,
        alias_generator=to_camel,
        populate_by_name=True,
    )

class AIConfigUpdate(BaseModel):
    ai_name: str
    user_name: str
    tone_template_id: UUID | None = None
    tone_key: str | None = None
    tone_text: str
    max_reply_len: int
    # assistant_system_prompt: str
    # assistant_preset_version: int
    # version: int

    model_config = ConfigDict(
        from_attributes=True,
        alias_generator=to_camel,
        populate_by_name=True,
    )
