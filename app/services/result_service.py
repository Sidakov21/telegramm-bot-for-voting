from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession

from app.database.models import Event, EventStatus
from app.database.repositories.event_repo import EventRepository
from app.database.repositories.vote_repo import VoteRepository
from app.services.audit_service import AuditService


class ResetForbiddenError(Exception):
    pass


@dataclass
class NominationStanding:
    nomination_id: int
    nomination_name: str
    total_votes: int
    rows: list[tuple[str, str, int, float]]
    leaders: list[str]


class ResultService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.events = EventRepository(session)
        self.votes = VoteRepository(session)
        self.audit = AuditService(session)

    async def _event(self) -> Event:
        event = await self.events.get_current()
        if event is None:
            raise RuntimeError("Event not initialized")
        return event

    async def overview(self) -> dict:
        event = await self._event()
        total = await self.votes.total_votes(event.id)
        by_nom = await self.votes.votes_by_nomination(event.id)
        return {
            "event": event,
            "total_votes": total,
            "by_nomination": by_nom,
        }

    async def standings(self) -> list[NominationStanding]:
        event = await self._event()
        by_nom = await self.votes.votes_by_nomination(event.id)
        result: list[NominationStanding] = []
        for nomination_id, nomination_name, nom_total in by_nom:
            project_rows = await self.votes.results_for_nomination(event.id, nomination_id)
            rows: list[tuple[str, str, int, float]] = []
            max_votes = 0
            for project, count in project_rows:
                share = (count / nom_total * 100.0) if nom_total else 0.0
                rows.append((project.name, project.table_number, count, share))
                if count > max_votes:
                    max_votes = count
            leaders = [name for name, _, count, _ in rows if count == max_votes and max_votes > 0]
            result.append(
                NominationStanding(
                    nomination_id=nomination_id,
                    nomination_name=nomination_name,
                    total_votes=nom_total,
                    rows=rows,
                    leaders=leaders,
                )
            )
        return result

    async def format_public_summary(self) -> str:
        standings = await self.standings()
        lines = ["Промежуточные результаты:"]
        for item in standings:
            if not item.leaders:
                lines.append(f"\n{item.nomination_name}: пока нет голосов")
                continue
            leader_text = ", ".join(item.leaders)
            label = "лидер" if len(item.leaders) == 1 else "ничья"
            lines.append(
                f"\n{item.nomination_name}: {label} — {leader_text} "
                f"({item.total_votes} голосов в номинации)"
            )
        return "\n".join(lines)

    async def set_status(self, *, admin_id: int, status: EventStatus) -> Event:
        event = await self._event()
        updated = await self.events.set_status(event, status)
        await self.audit.log(
            admin_telegram_id=admin_id,
            action="voting_status",
            details=f"status={status.value}",
            event_id=event.id,
        )
        return updated

    async def set_public_results(self, *, admin_id: int, enabled: bool) -> Event:
        event = await self._event()
        updated = await self.events.set_public_results(event, enabled)
        await self.audit.log(
            admin_telegram_id=admin_id,
            action="public_results",
            details=f"enabled={enabled}",
            event_id=event.id,
        )
        return updated

    async def reset_votes(self, *, admin_id: int) -> tuple[int, int]:
        event = await self._event()
        if event.status == EventStatus.open:
            raise ResetForbiddenError("Cannot reset while voting is open")
        if event.status == EventStatus.finished:
            raise ResetForbiddenError("Cannot reset when event is finished")
        votes, guards = await self.votes.reset_all(event.id)
        await self.audit.log(
            admin_telegram_id=admin_id,
            action="votes_reset",
            details=f"votes={votes} guards={guards}",
            event_id=event.id,
        )
        return votes, guards
