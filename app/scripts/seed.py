import asyncio
from datetime import datetime, timedelta

from ..models import IngestEventBody
from ..services.event_service import EventService


async def main() -> None:
    svc = EventService("dev-tenant")
    user_id = "seed_user"
    now = datetime.utcnow()
    for idx in range(60):
        event_type = "purchase" if idx % 7 == 0 else "page_view"
        properties = {"path": f"/page-{idx}"} if event_type == "page_view" else {"amount": 10 + idx}
        await svc.ingest_event(
            IngestEventBody(
                user_id=user_id,
                event_type=event_type,
                timestamp=now - timedelta(minutes=idx),
                properties=properties,
            )
        )


if __name__ == "__main__":
    asyncio.run(main())
