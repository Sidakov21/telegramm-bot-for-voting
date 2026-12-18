from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.database.models import Event, EventStatus, Nomination


DEFAULT_NOMINATIONS = [
    ("Идея", "Лучшая идея стартапа", 1),
    ("MVP", "Лучший MVP", 2),
    ("Первые продажи", "Лучшие первые продажи", 3),
    ("Прототип", "Лучший прототип", 4),
    ("Народный любимчик", "Проект — народный любимчик", 5),
]


class EventRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_current(self) -> Event | None:
        result = await self.session.execute(select(Event).order_by(Event.id.asc()).limit(1))
        return result.scalar_one_or_none()

    async def get_current_with_relations(self) -> Event | None:
        result = await self.session.execute(
            select(Event)
            .options(
                selectinload(Event.nominations),
                selectinload(Event.projects),
            )
            .order_by(Event.id.asc())
            .limit(1)
        )
        return result.scalar_one_or_none()

    async def ensure_default_event(self, name: str) -> Event:
        event = await self.get_current()
        if event is not None:
            return event

        event = Event(name=name, status=EventStatus.closed, public_results_enabled=False)
        self.session.add(event)
        await self.session.flush()

        for nom_name, description, sort_order in DEFAULT_NOMINATIONS:
            self.session.add(
                Nomination(
                    event_id=event.id,
                    name=nom_name,
                    description=description,
                    sort_order=sort_order,
                    is_active=True,
                )
            )
        await self.session.commit()
        await self.session.refresh(event)
        return event

    async def set_status(self, event: Event, status: EventStatus) -> Event:
        event.status = status
        await self.session.commit()
        await self.session.refresh(event)
        return event

    async def set_public_results(self, event: Event, enabled: bool) -> Event:
        event.public_results_enabled = enabled
        await self.session.commit()
        await self.session.refresh(event)
        return event
