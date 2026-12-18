import pytest
from sqlalchemy import select

from app.database.models import EventStatus, Nomination, Project
from app.database.repositories.event_repo import EventRepository
from app.services.project_service import ProjectService
from app.services.result_service import ResultService
from app.services.voting_service import AlreadyVotedError, VotingClosedError, VotingService


HMAC = "test-secret"


async def _prepare_open_event(session):
    events = EventRepository(session)
    event = await events.get_current()
    await events.set_status(event, EventStatus.open)
    project = await ProjectService(session).add_project(
        admin_id=1,
        name="Startup A",
        short_description="Demo",
        table_number="1",
    )
    nomination = (
        await session.execute(select(Nomination).where(Nomination.event_id == event.id).limit(1))
    ).scalar_one()
    return event, nomination, project


@pytest.mark.asyncio
async def test_cast_vote_once(session):
    event, nomination, project = await _prepare_open_event(session)
    voting = VotingService(session, HMAC)
    result = await voting.cast_vote(
        telegram_id=1001,
        nomination_id=nomination.id,
        project_id=project.id,
    )
    assert result.project_name == "Startup A"

    with pytest.raises(AlreadyVotedError):
        await voting.cast_vote(
            telegram_id=1001,
            nomination_id=nomination.id,
            project_id=project.id,
        )


@pytest.mark.asyncio
async def test_cannot_vote_when_closed(session):
    _event, nomination, project = await _prepare_open_event(session)
    await EventRepository(session).set_status(
        await EventRepository(session).get_current(),
        EventStatus.closed,
    )
    voting = VotingService(session, HMAC)
    with pytest.raises(VotingClosedError):
        await voting.cast_vote(
            telegram_id=2002,
            nomination_id=nomination.id,
            project_id=project.id,
        )


@pytest.mark.asyncio
async def test_results_and_reset(session):
    event, nomination, project = await _prepare_open_event(session)
    voting = VotingService(session, HMAC)
    await voting.cast_vote(
        telegram_id=4004,
        nomination_id=nomination.id,
        project_id=project.id,
    )
    results = ResultService(session)
    overview = await results.overview()
    assert overview["total_votes"] == 1

    await EventRepository(session).set_status(event, EventStatus.closed)
    deleted_votes, deleted_guards = await results.reset_votes(admin_id=1)
    assert deleted_votes == 1
    assert deleted_guards == 1
    overview = await results.overview()
    assert overview["total_votes"] == 0


@pytest.mark.asyncio
async def test_csv_import(session):
    csv_text = "name,short_description,table_number\nAlpha,Desc A,10\nBeta,Desc B,11\n"
    count = await ProjectService(session).import_csv(admin_id=1, content=csv_text)
    assert count == 2
    projects = await ProjectService(session).list_projects()
    names = {p.name for p in projects}
    assert {"Alpha", "Beta"}.issubset(names)


@pytest.mark.asyncio
async def test_archive_project_with_votes(session):
    _event, nomination, project = await _prepare_open_event(session)
    voting = VotingService(session, HMAC)
    await voting.cast_vote(
        telegram_id=5005,
        nomination_id=nomination.id,
        project_id=project.id,
    )
    result = await ProjectService(session).delete_or_archive(admin_id=1, project_id=project.id)
    assert result == "archived"
    refreshed = await session.get(Project, project.id)
    assert refreshed is not None
    assert refreshed.is_active is False
