from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.models import Project, Vote


class ProjectRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def list_active(self, event_id: int) -> list[Project]:
        result = await self.session.execute(
            select(Project)
            .where(Project.event_id == event_id, Project.is_active.is_(True))
            .order_by(Project.table_number.asc(), Project.id.asc())
        )
        return list(result.scalars().all())

    async def list_all(self, event_id: int) -> list[Project]:
        result = await self.session.execute(
            select(Project)
            .where(Project.event_id == event_id)
            .order_by(Project.table_number.asc(), Project.id.asc())
        )
        return list(result.scalars().all())

    async def get(self, project_id: int) -> Project | None:
        return await self.session.get(Project, project_id)

    async def create(
        self,
        *,
        event_id: int,
        name: str,
        short_description: str,
        table_number: str,
        logo_file_id: str | None = None,
    ) -> Project:
        project = Project(
            event_id=event_id,
            name=name.strip(),
            short_description=short_description.strip(),
            table_number=table_number.strip(),
            logo_file_id=logo_file_id,
            is_active=True,
        )
        self.session.add(project)
        await self.session.commit()
        await self.session.refresh(project)
        return project

    async def update(self, project: Project, **fields: object) -> Project:
        for key, value in fields.items():
            setattr(project, key, value)
        await self.session.commit()
        await self.session.refresh(project)
        return project

    async def vote_count(self, project_id: int) -> int:
        result = await self.session.execute(
            select(func.count()).select_from(Vote).where(Vote.project_id == project_id)
        )
        return int(result.scalar_one())

    async def delete_or_archive(self, project: Project) -> str:
        votes = await self.vote_count(project.id)
        if votes == 0:
            await self.session.delete(project)
            await self.session.commit()
            return "deleted"
        project.is_active = False
        await self.session.commit()
        return "archived"
