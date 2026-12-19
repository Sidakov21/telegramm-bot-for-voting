from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.database.models import Event, EventStatus, Project


DEFAULT_PROJECTS = (
    "АураЧек",
    "Lume",
    "Завод Аналитикс",
    "Система по работе с контрагентами",
    "«Финметр» — интеллектуальная платформа управления свободными денежными средствами корпораций",
    "Вонави - образовательные игрушки по подписке",
    "Винно-гастрономический тур: «Сокровища энотуризма Дагестана»",
    "Близи",
    "Разработка цифровой платформы для продажи товарных остатков продуктов питания в боксах как новое сервисное решение B2B и B2C в России",
    "Система управления автоспортивными площадками",
    "NoDifference.fun",
    "Trendlink",
    "Холст & Co",
    "For future",
    "Цена решения",
    "InSure",
    "Программная платформа роевого управления БПЛА с применением машинного обучения и компьютерного зрения для адаптивного выполнения автономных миссий",
    "Проекторно-графическая навигационная система складской инфраструктуры",
    "АвтоКадр",
    "Энвикс",
    'Веб-приложение для помощи студентам и преподавателям в распределении докладов "Day by Dan"',
    "Я-Живика",
    "SaveQuest",
    "Типо СРМ",
    "СТАЯ",
)


def _ensure_default_projects(
    session: AsyncSession, event_id: int, existing_names: set[str]
) -> None:
    for name in DEFAULT_PROJECTS:
        if name not in existing_names:
            session.add(
                Project(
                    event_id=event_id,
                    name=name,
                    short_description="",
                    table_number="",
                    is_active=True,
                )
            )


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
        if event is None:
            event = Event(name=name, status=EventStatus.closed, public_results_enabled=False)
            self.session.add(event)
            await self.session.flush()

        result = await self.session.execute(
            select(Project.name).where(Project.event_id == event.id)
        )
        existing_names = set(result.scalars().all())
        _ensure_default_projects(self.session, event.id, existing_names)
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
