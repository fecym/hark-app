from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import conversation
from app.models.conversation import Conversation

class ConversationRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def list_by_user(self, user_id: str):
      res = await self.db.execute(select(Conversation).where(Conversation.created_by == user_id).order_by(Conversation.created_at.desc()))
      return res.scalars().all()

    def get_by_id(self, conversation_id: str):
      return self.db.get(Conversation, conversation_id)

    def create(self, user_id: int, key: str) -> Conversation:
      conversation = Conversation(user_id=user_id, key=key)
      self.db.add(conversation)
      return conversation
