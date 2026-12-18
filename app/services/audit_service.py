from sqlalchemy.ext.asyncio import AsyncSession

from app.database.models import AdminAuditLog


class AuditService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def log(
        self,
        *,
        admin_telegram_id: int,
        action: str,
        details: str = "",
        event_id: int | None = None,
    ) -> None:
        self.session.add(
            AdminAuditLog(
                event_id=event_id,
                admin_telegram_id=admin_telegram_id,
                action=action,
                details=details,
            )
        )
        await self.session.commit()
