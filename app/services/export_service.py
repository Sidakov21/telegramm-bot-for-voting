from datetime import datetime, timezone
from pathlib import Path

from openpyxl import Workbook
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.audit_service import AuditService
from app.services.result_service import ResultService


class ExportService:
    def __init__(self, session: AsyncSession, exports_dir: str | Path = "exports") -> None:
        self.session = session
        self.exports_dir = Path(exports_dir)
        self.exports_dir.mkdir(parents=True, exist_ok=True)
        self.results = ResultService(session)
        self.audit = AuditService(session)

    async def export_xlsx(self, *, admin_id: int) -> Path:
        overview = await self.results.overview()
        standings = await self.results.standings()
        event = overview["event"]

        wb = Workbook()
        ws_general = wb.active
        ws_general.title = "Общая статистика"
        ws_general.append(["Мероприятие", event.name])
        ws_general.append(["Статус", event.status.value])
        ws_general.append(["Всего голосов", overview["total_votes"]])
        ws_general.append(["Публичные результаты", "да" if event.public_results_enabled else "нет"])
        ws_general.append(["Сформировано", datetime.now(timezone.utc).isoformat()])

        ws_roles = wb.create_sheet("Результаты по ролям")
        ws_roles.append(["Роль", "Место", "Проект", "Голоса", "Доля, %", "Победитель"])
        for item in standings:
            for place, (name, _table, count, share) in enumerate(item.rows, 1):
                ws_roles.append(
                    [
                        item.voter_role.label,
                        place,
                        name,
                        count,
                        round(share, 2),
                        "да" if count > 0 and place <= item.winner_count else "нет",
                    ]
                )

        ws_projects = wb.create_sheet("Проекты")
        ws_projects.append(["Проект", "Стол", "Всего голосов по всем ролям"])
        totals: dict[str, tuple[str, int]] = {}
        for item in standings:
            for name, table, count, _share in item.rows:
                prev = totals.get(name, (table, 0))
                totals[name] = (table, prev[1] + count)
        for name, (table, total) in sorted(totals.items(), key=lambda x: (-x[1][1], x[0])):
            ws_projects.append([name, table, total])

        stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        path = self.exports_dir / f"expo_results_{stamp}.xlsx"
        wb.save(path)

        await self.audit.log(
            admin_telegram_id=admin_id,
            action="export_xlsx",
            details=f"file={path.name}",
            event_id=event.id,
        )
        return path
