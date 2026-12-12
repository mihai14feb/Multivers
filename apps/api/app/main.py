"""API-ul Multivers.

Pornire locală (din apps/api):
    uvicorn app.main:app --reload --port 8000
Documentația interactivă: http://localhost:8000/docs
"""

import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from . import errors
from .context import Ctx, build_ctx, get_ctx
from .routers import insights, items, tracks
from .seed import restore_demo_job, restore_demo_media, seed_if_empty
from .services import signing
from .settings import get_settings

log = logging.getLogger("multivers.api")


async def listen_for_jobs(ctx: Ctx) -> None:
    """Aplică rezultatele trimise de worker-e, chiar dacă nimeni nu urmărește progresul în interfață."""
    while True:
        try:
            pubsub = ctx.aredis.pubsub()
            await pubsub.psubscribe("jobs:*")
            # ce s-a terminat cât nu ascultam (API oprit sau repornit de --reload)
            await asyncio.to_thread(ctx.jobs.sync_unfinished)
            while True:
                msg = await pubsub.get_message(ignore_subscribe_messages=True, timeout=1.0)
                if msg is None:
                    await asyncio.sleep(0.05)
                    continue
                channel = msg["channel"].decode() if isinstance(msg["channel"], bytes) else msg["channel"]
                await asyncio.to_thread(ctx.jobs.sync, channel.split(":", 1)[1])
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            log.warning("Redis nu răspunde (%s); reîncerc în 5 secunde.", exc)
            await asyncio.sleep(5)


def create_app(ctx: Ctx | None = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        c = ctx or build_ctx(get_settings())
        app.state.ctx = c
        # stocarea S3 poate porni după API; verificarea bucket-ului nu blochează pornirea
        bucket = asyncio.create_task(asyncio.to_thread(c.files.ensure_bucket))
        try:
            if await asyncio.to_thread(seed_if_empty, c):
                log.info("Am încărcat datele demo („Noapte pe A2”).")
        except Exception as exc:
            log.warning("Datele demo nu s-au încărcat: %s", exc)
        try:
            await asyncio.to_thread(restore_demo_job, c)
        except Exception as exc:
            log.warning("Starea job-ului demo nu s-a refăcut: %s", exc)
        try:
            if written := await asyncio.to_thread(restore_demo_media, c):
                log.info("Am pus %d fișiere de rezervă pentru clipurile demo.", written)
        except Exception as exc:
            log.warning("Fișierele clipurilor demo nu s-au pus: %s", exc)
        task = asyncio.create_task(listen_for_jobs(c)) if c.listen else None
        yield
        bucket.cancel()
        if task:
            task.cancel()

    app = FastAPI(title="Multivers API", version="0.1.0", lifespan=lifespan,
                  description="Variante oficiale, clipuri UGC și radarul pentru variantele neoficiale.")
    settings = ctx.settings if ctx else get_settings()
    # demo local: interfața poate fi deschisă și de pe alt calculator sau telefon din aceeași rețea
    app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins, allow_origin_regex=settings.cors_origin_regex,
                       allow_credentials=True,
                       allow_methods=["*"], allow_headers=["*"])
    errors.install(app)
    app.include_router(tracks.router)
    app.include_router(items.router)
    app.include_router(insights.router)

    @app.get("/health", tags=["sistem"])
    def health(c: Ctx = Depends(get_ctx)):
        try:
            redis_ok = bool(c.redis.ping())
        except Exception:
            redis_ok = False
        return {"ok": True, "redis": redis_ok, "claude": c.writer.client is not None,
                "semnaturi_ml_dsa": signing.available()}

    return app


app = create_app()
