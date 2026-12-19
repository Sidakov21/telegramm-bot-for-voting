from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession

from app.database.models import Event, EventStatus, VoterRole
from app.database.repositories.event_repo import EventRepository
from app.database.repositories.vote_repo import VoteRepository
from app.services.audit_service import AuditService


class ResetForbiddenError(Exception):
    pass


@dataclass
class RoleStanding:
    voter_role: VoterRole
    total_votes: int
    rows: list[tuple[str, str, int, float]]
    winner_count: int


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
        by_role = await self.votes.votes_by_role(event.id)
        return {
            "event": event,
            "total_votes": total,
            "by_role": by_role,
        }

    async def standings(self) -> list[RoleStanding]:
        event = await self._event()
        by_role = await self.votes.votes_by_role(event.id)
        result: list[RoleStanding] = []
        for voter_role in VoterRole:
            role_total = by_role.get(voter_role.value, 0)
            project_rows = await self.votes.results_for_role(event.id, voter_role)
            rows: list[tuple[str, str, int, float]] = []
            for project, count in project_rows:
                share = (count / role_total * 100.0) if role_total else 0.0
                rows.append((project.name, project.table_number, count, share))
            result.append(
                RoleStanding(
                    voter_role=voter_role,
                    total_votes=role_total,
                    rows=rows,
                    winner_count=voter_role.winner_count,
                )
            )
        return result

    async def format_public_summary(self) -> str:
        standings = await self.standings()
        lines = ["Итоги голосования по ролям:"]
        for item in standings:
            winners = [row for row in item.rows if row[2] > 0][: item.winner_count]
            lines.append(f"\n{item.voter_role.label} ({item.total_votes} голосов):")
            if not winners:
                lines.append("Пока нет голосов")
                continue
            for place, (name, _table, count, _share) in enumerate(winners, 1):
                lines.append(f"{place}. {name} — {count} голосов")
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
