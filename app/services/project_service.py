import csv
import io

from sqlalchemy.ext.asyncio import AsyncSession

from app.database.models import Event, EventStatus, Project
from app.database.repositories.event_repo import EventRepository
from app.database.repositories.project_repo import ProjectRepository
from app.services.audit_service import AuditService


class ProjectEditForbiddenError(Exception):
    pass


class ProjectService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.events = EventRepository(session)
        self.projects = ProjectRepository(session)
        self.audit = AuditService(session)

    async def _event(self) -> Event:
        event = await self.events.get_current()
        if event is None:
            raise RuntimeError("Event not initialized")
        return event

    async def list_projects(self) -> list[Project]:
        event = await self._event()
        return await self.projects.list_all(event.id)

    async def add_project(
        self,
        *,
        admin_id: int,
        name: str,
        short_description: str,
        table_number: str,
        logo_file_id: str | None = None,
    ) -> Project:
        event = await self._event()
        project = await self.projects.create(
            event_id=event.id,
            name=name,
            short_description=short_description,
            table_number=table_number,
            logo_file_id=logo_file_id,
        )
        await self.audit.log(
            admin_telegram_id=admin_id,
            action="project_create",
            details=f"id={project.id} name={project.name}",
            event_id=event.id,
        )
        return project

    async def update_project(
        self,
        *,
        admin_id: int,
        project_id: int,
        allow_during_open: bool = False,
        **fields: object,
    ) -> Project:
        event = await self._event()
        if event.status == EventStatus.open and not allow_during_open:
            raise ProjectEditForbiddenError("Editing projects while voting is open is forbidden")
        project = await self.projects.get(project_id)
        if project is None or project.event_id != event.id:
            raise ValueError("Project not found")
        updated = await self.projects.update(project, **fields)
        await self.audit.log(
            admin_telegram_id=admin_id,
            action="project_update",
            details=f"id={project_id} fields={list(fields)}",
            event_id=event.id,
        )
        return updated

    async def delete_or_archive(self, *, admin_id: int, project_id: int) -> str:
        event = await self._event()
        project = await self.projects.get(project_id)
        if project is None or project.event_id != event.id:
            raise ValueError("Project not found")
        result = await self.projects.delete_or_archive(project)
        await self.audit.log(
            admin_telegram_id=admin_id,
            action=f"project_{result}",
            details=f"id={project_id}",
            event_id=event.id,
        )
        return result

    async def import_csv(self, *, admin_id: int, content: str) -> int:
        event = await self._event()
        reader = csv.DictReader(io.StringIO(content))
        required = {"name", "short_description", "table_number"}
        if reader.fieldnames is None or not required.issubset({f.strip() for f in reader.fieldnames}):
            raise ValueError("CSV must contain columns: name, short_description, table_number")

        count = 0
        for row in reader:
            await self.projects.create(
                event_id=event.id,
                name=row["name"],
                short_description=row.get("short_description", ""),
                table_number=str(row.get("table_number", "")),
            )
            count += 1
        await self.audit.log(
            admin_telegram_id=admin_id,
            action="project_import_csv",
            details=f"imported={count}",
            event_id=event.id,
        )
        return count
