"""Serviciile API-ului, create o dată la pornire. Testele le înlocuiesc cu variante în memorie."""

from dataclasses import dataclass
from typing import Any

from fastapi import Request

from .services.claude import CopyWriter
from .services.files import Files, MemoryFiles, make_files
from .services.jobs import Jobs, rq_enqueue
from .settings import Settings
from .store import Store


@dataclass
class Ctx:
    settings: Settings
    store: Store
    files: Files | MemoryFiles
    redis: Any  # redis.Redis (sincron): RQ, progres
    aredis: Any  # redis.asyncio.Redis: SSE, ascultătorul de job-uri
    jobs: Jobs
    writer: CopyWriter
    listen: bool = True


def build_ctx(settings: Settings) -> Ctx:
    import redis
    import redis.asyncio as aredis

    r = redis.Redis.from_url(settings.redis_url)
    store = Store(settings.database_url)
    return Ctx(
        settings=settings,
        store=store,
        files=make_files(settings),
        redis=r,
        aredis=aredis.Redis.from_url(settings.redis_url),
        jobs=Jobs(store, r, rq_enqueue(r)),
        writer=CopyWriter(settings.anthropic_api_key, settings.claude_model),
    )


def get_ctx(request: Request) -> Ctx:
    return request.app.state.ctx
