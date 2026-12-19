from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.models import Project, Vote, VoteGuard, VoterRole


class DuplicateVoteError(Exception):
    pass


class VoteRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def has_voted(self, event_id: int, voter_hash: str) -> bool:
        result = await self.session.execute(
            select(VoteGuard.id).where(
                VoteGuard.event_id == event_id,
                VoteGuard.voter_hash == voter_hash,
            )
        )
        return result.scalar_one_or_none() is not None

    async def get_user_vote(self, event_id: int, voter_hash: str) -> Vote | None:
        """Return the user's current vote for this event, if any."""
        result = await self.session.execute(
            select(Vote).where(
                Vote.event_id == event_id,
                Vote.voter_hash == voter_hash,
            )
        )
        return result.scalar_one_or_none()

    async def _delete_user_vote(self, event_id: int, voter_hash: str) -> None:
        """Delete a user's vote and its guard for the given event."""
        await self.session.execute(
            delete(Vote).where(
                Vote.event_id == event_id,
                Vote.voter_hash == voter_hash,
            )
        )
        await self.session.execute(
            delete(VoteGuard).where(
                VoteGuard.event_id == event_id,
                VoteGuard.voter_hash == voter_hash,
            )
        )
        await self.session.commit()

    async def cancel_vote(self, event_id: int, voter_hash: str) -> bool:
        """Cancel (delete) a user's vote for the given event."""
        existing = await self.get_user_vote(event_id, voter_hash)
        if existing is None:
            return False

        await self._delete_user_vote(event_id, voter_hash)
        return True

    async def cast_vote(
        self,
        *,
        event_id: int,
        voter_hash: str,
        voter_role: VoterRole,
        project_id: int,
    ) -> Vote:
        """Cast one vote for a voter in the event."""
        existing = await self.get_user_vote(event_id, voter_hash)
        if existing is not None:
            raise DuplicateVoteError("Vote already recorded for this account")

        self.session.add(VoteGuard(event_id=event_id, voter_hash=voter_hash))
        vote = Vote(
            event_id=event_id,
            voter_role=voter_role.value,
            project_id=project_id,
            voter_hash=voter_hash,
        )
        self.session.add(vote)
        try:
            await self.session.commit()
        except IntegrityError as exc:
            await self.session.rollback()
            raise DuplicateVoteError("Vote already recorded for this account") from exc
        await self.session.refresh(vote)
        return vote

    async def total_votes(self, event_id: int) -> int:
        result = await self.session.execute(
            select(func.count()).select_from(Vote).where(Vote.event_id == event_id)
        )
        return int(result.scalar_one())

    async def votes_by_role(self, event_id: int) -> dict[str, int]:
        result = await self.session.execute(
            select(Vote.voter_role, func.count(Vote.id))
            .where(Vote.event_id == event_id)
            .group_by(Vote.voter_role)
        )
        return {row[0]: int(row[1]) for row in result.all()}

    async def results_for_role(
        self, event_id: int, voter_role: VoterRole
    ) -> list[tuple[Project, int]]:
        result = await self.session.execute(
            select(Project, func.count(Vote.id))
            .outerjoin(
                Vote,
                (Vote.project_id == Project.id)
                & (Vote.event_id == event_id)
                & (Vote.voter_role == voter_role.value),
            )
            .where(Project.event_id == event_id)
            .group_by(Project.id)
            .order_by(func.count(Vote.id).desc(), Project.id.asc())
        )
        return [(row[0], int(row[1])) for row in result.all()]

    async def reset_all(self, event_id: int) -> tuple[int, int]:
        votes = await self.session.execute(delete(Vote).where(Vote.event_id == event_id))
        guards = await self.session.execute(delete(VoteGuard).where(VoteGuard.event_id == event_id))
        await self.session.commit()
        return int(votes.rowcount or 0), int(guards.rowcount or 0)
