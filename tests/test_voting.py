import pytest

from app.database.models import EventStatus, Project, VoterRole
from app.database.repositories.event_repo import DEFAULT_PROJECTS, EventRepository
from app.services.project_service import ProjectService
from app.services.result_service import ResultService
from app.services.voting_service import AlreadyVotedError, VotingClosedError, VotingService


HMAC = "test-secret"


async def _prepare_open_event(session):
    events = EventRepository(session)
    event = await events.get_current()
    await events.set_status(event, EventStatus.open)
    project = (await ProjectService(session).list_projects())[0]
    return event, project


@pytest.mark.asyncio
async def test_cast_vote_once(session):
    event, project = await _prepare_open_event(session)
    voting = VotingService(session, HMAC)
    result = await voting.cast_vote(
        telegram_id=1001,
        voter_role=VoterRole.expert,
        project_id=project.id,
    )
    assert result.project_name == project.name
    assert result.voter_role == VoterRole.expert

    with pytest.raises(AlreadyVotedError):
        await voting.cast_vote(
            telegram_id=1001,
            voter_role=VoterRole.guest,
            project_id=project.id,
        )

    assert await voting.cancel_vote(1001)
    next_project = (await ProjectService(session).list_projects())[1]
    changed_vote = await voting.cast_vote(
        telegram_id=1001,
        voter_role=VoterRole.guest,
        project_id=next_project.id,
    )
    assert changed_vote.voter_role == VoterRole.guest
    assert changed_vote.project_name == next_project.name


@pytest.mark.asyncio
async def test_cannot_vote_when_closed(session):
    _event, project = await _prepare_open_event(session)
    await EventRepository(session).set_status(
        await EventRepository(session).get_current(),
        EventStatus.closed,
    )
    voting = VotingService(session, HMAC)
    with pytest.raises(VotingClosedError):
        await voting.cast_vote(
            telegram_id=2002,
            voter_role=VoterRole.expert,
            project_id=project.id,
        )


@pytest.mark.asyncio
async def test_results_and_reset(session):
    event, project = await _prepare_open_event(session)
    voting = VotingService(session, HMAC)
    await voting.cast_vote(
        telegram_id=4004,
        voter_role=VoterRole.expert,
        project_id=project.id,
    )
    results = ResultService(session)
    overview = await results.overview()
    assert overview["total_votes"] == 1
    assert overview["by_role"] == {VoterRole.expert.value: 1}
    standings = await results.standings()
    assert [item.winner_count for item in standings] == [2, 2, 1]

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
    _event, project = await _prepare_open_event(session)
    voting = VotingService(session, HMAC)
    await voting.cast_vote(
        telegram_id=5005,
        voter_role=VoterRole.guest,
        project_id=project.id,
    )
    result = await ProjectService(session).delete_or_archive(admin_id=1, project_id=project.id)
    assert result == "archived"
    refreshed = await session.get(Project, project.id)
    assert refreshed is not None
    assert refreshed.is_active is False


@pytest.mark.asyncio
async def test_default_project_list_is_seeded_once(session):
    events = EventRepository(session)
    event = await events.get_current()
    await events.ensure_default_event(event.name)

    projects = await ProjectService(session).list_projects()
    assert [project.name for project in projects] == list(DEFAULT_PROJECTS)


@pytest.mark.asyncio
async def test_results_select_two_winners_for_experts_and_guests_one_online(session):
    _event, _project = await _prepare_open_event(session)
    projects = await ProjectService(session).list_projects()
    voting = VotingService(session, HMAC)
    ballots = [
        (6001, VoterRole.expert, projects[0]),
        (6002, VoterRole.expert, projects[0]),
        (6003, VoterRole.expert, projects[1]),
        (6004, VoterRole.expert, projects[2]),
        (6005, VoterRole.guest, projects[3]),
        (6006, VoterRole.guest, projects[4]),
        (6007, VoterRole.guest, projects[4]),
        (6008, VoterRole.online, projects[5]),
    ]
    for telegram_id, voter_role, project in ballots:
        await voting.cast_vote(
            telegram_id=telegram_id,
            voter_role=voter_role,
            project_id=project.id,
        )

    standings = await ResultService(session).standings()
    winners = {
        item.voter_role: [
            name for name, _table, count, _share in item.rows[: item.winner_count] if count > 0
        ]
        for item in standings
    }
    assert winners[VoterRole.expert] == [projects[0].name, projects[1].name]
    assert winners[VoterRole.guest] == [projects[4].name, projects[3].name]
    assert winners[VoterRole.online] == [projects[5].name]
