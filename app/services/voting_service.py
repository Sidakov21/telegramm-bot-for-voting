from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession

from app.database.models import Event, EventStatus, Nomination, Project, Vote
from app.database.repositories.event_repo import EventRepository
from app.database.repositories.project_repo import ProjectRepository
from app.database.repositories.vote_repo import DuplicateVoteError, VoteRepository
from app.security import hash_voter_id


class VotingClosedError(Exception):
    pass


class AlreadyVotedError(Exception):
    pass


class NotFoundError(Exception):
    pass


@dataclass
class VoteResult:
    vote: Vote
    nomination_name: str
    project_name: str


class VotingService:
    def __init__(self, session: AsyncSession, hmac_secret: str) -> None:
        self.session = session
        self.hmac_secret = hmac_secret
        self.events = EventRepository(session)
        self.projects = ProjectRepository(session)
        self.votes = VoteRepository(session)

    async def get_event(self) -> Event:
        event = await self.events.get_current()
        if event is None:
            raise NotFoundError("Event not found")
        return event

    def voter_hash(self, telegram_id: int) -> str:
        return hash_voter_id(telegram_id, self.hmac_secret)

    async def get_user_vote(self, telegram_id: int) -> tuple[Event, Vote | None]:
        """Return the current event and the user's existing vote (if any)."""
        event = await self.get_event()
        voter_hash = self.voter_hash(telegram_id)
        vote = await self.votes.get_user_vote(event.id, voter_hash)
        return event, vote

    async def list_nominations(self, event_id: int) -> list[Nomination]:
        from sqlalchemy import select

        result = await self.session.execute(
            select(Nomination)
            .where(Nomination.event_id == event_id, Nomination.is_active.is_(True))
            .order_by(Nomination.sort_order.asc())
        )
        return list(result.scalars().all())

    async def get_nomination(self, nomination_id: int) -> Nomination:
        nomination = await self.session.get(Nomination, nomination_id)
        if nomination is None or not nomination.is_active:
            raise NotFoundError("Nomination not found")
        return nomination

    async def list_projects_page(
        self, event_id: int, page: int, per_page: int
    ) -> tuple[list[Project], int]:
        projects = await self.projects.list_active(event_id)
        total_pages = max(1, (len(projects) + per_page - 1) // per_page)
        page = max(0, min(page, total_pages - 1))
        start = page * per_page
        return projects[start : start + per_page], total_pages

    async def get_project(self, project_id: int) -> Project:
        project = await self.projects.get(project_id)
        if project is None or not project.is_active:
            raise NotFoundError("Project not found")
        return project

    async def cast_vote(
        self,
        *,
        telegram_id: int,
        nomination_id: int,
        project_id: int,
    ) -> VoteResult:
        event = await self.get_event()
        if event.status != EventStatus.open:
            raise VotingClosedError("Voting is not open")

        nomination = await self.get_nomination(nomination_id)
        project = await self.get_project(project_id)
        if project.event_id != event.id or nomination.event_id != event.id:
            raise NotFoundError("Invalid nomination or project for event")

        try:
            vote = await self.votes.cast_vote(
                event_id=event.id,
                voter_hash=self.voter_hash(telegram_id),
                nomination_id=nomination_id,
                project_id=project_id,
            )
        except DuplicateVoteError as exc:
            raise AlreadyVotedError("Already voted") from exc

        return VoteResult(
            vote=vote,
            nomination_name=nomination.name,
            project_name=project.name,
        )

    async def cancel_vote(self, telegram_id: int) -> bool:
        """Cancel (delete) the user's vote for the current event."""
        event = await self.get_event()
        return await self.votes.cancel_vote(event.id, self.voter_hash(telegram_id))