import asyncio

from app.database import close_database, initialize_database
from app.logger import logger, serialize_error
from app.redis_client import close_redis, get_redis
from app.services.pubsub_service import close_pubsub, initialize_pubsub
from app.workers.context_worker import start_context_worker


async def main() -> None:
    await initialize_database()
    await get_redis()
    await initialize_pubsub()

    future, subscriber = await start_context_worker()
    if future is None:
        while True:
            await asyncio.sleep(60)

    try:
        future.result()
    except KeyboardInterrupt:
        future.cancel()
    except Exception as exc:
        logger.error("Worker fatal error error=%s", serialize_error(exc))
        raise
    finally:
        if subscriber is not None:
            subscriber.close()
        await close_pubsub()
        await close_redis()
        await close_database()


if __name__ == "__main__":
    asyncio.run(main())
