from __future__ import annotations

from sqlalchemy import func, or_, select

from app.database.models import User
from app.database.repositories.base import BaseRepository


class UserRepository(BaseRepository):
    async def get(self, user_id: int) -> User | None:
        return await self.session.get(User, user_id)

    async def get_for_update(self, user_id: int) -> User | None:
        """Row-level lock: serialises balance changes and order creation for one user."""
        stmt = (
            select(User)
            .where(User.user_id == user_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        return (await self.session.execute(stmt)).scalar_one_or_none()

    async def search(self, query: str, limit: int = 10) -> list[User]:
        query = query.strip().lstrip("@")
        conditions = [func.lower(User.username) == query.lower(), User.first_name.ilike(f"%{query}%")]
        if query.isdigit():
            conditions.append(User.user_id == int(query))
        stmt = select(User).where(or_(*conditions)).order_by(User.last_seen_at.desc()).limit(limit)
        return list((await self.session.execute(stmt)).scalars())

    async def get_by_username(self, username: str) -> User | None:
        stmt = select(User).where(func.lower(User.username) == username.lower().lstrip("@"))
        return (await self.session.execute(stmt)).scalars().first()
