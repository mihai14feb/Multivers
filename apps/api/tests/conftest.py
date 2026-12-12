import fakeredis
import pytest
from fastapi.testclient import TestClient

from app.context import Ctx
from app.main import create_app
from app.services.claude import CopyWriter
from app.services.files import MemoryFiles
from app.services.jobs import Jobs
from app.settings import Settings
from app.store import Store


class Recorder:
    """Ține minte ce ar fi intrat în cozile RQ."""

    def __init__(self):
        self.calls: list[dict] = []

    def __call__(self, kind, job_id, payload, depends_on):
        self.calls.append({"kind": str(kind), "job_id": job_id, "payload": payload, "depends_on": list(depends_on)})

    def of(self, kind):
        return [c for c in self.calls if c["kind"] == kind]


def make_ctx(tmp_path, seed: bool) -> tuple[Ctx, Recorder]:
    server = fakeredis.FakeServer()
    redis = fakeredis.FakeRedis(server=server)
    aredis = fakeredis.FakeAsyncRedis(server=server)
    store = Store(f"sqlite:///{tmp_path}/test.db")
    rec = Recorder()
    settings = Settings(seed_demo=seed, anthropic_api_key=None, database_url=f"sqlite:///{tmp_path}/test.db")
    ctx = Ctx(settings=settings, store=store, files=MemoryFiles(), redis=redis, aredis=aredis,
              jobs=Jobs(store, redis, rec), writer=CopyWriter(None, "claude-sonnet-5-5"), listen=False)
    return ctx, rec


@pytest.fixture
def demo(tmp_path):
    ctx, rec = make_ctx(tmp_path, seed=True)
    with TestClient(create_app(ctx)) as client:
        yield client, ctx, rec


@pytest.fixture
def empty(tmp_path):
    ctx, rec = make_ctx(tmp_path, seed=False)
    with TestClient(create_app(ctx)) as client:
        yield client, ctx, rec


WAV = b"RIFF" + b"\x00" * 64


def upload(client, title="Piesa de test"):
    r = client.post("/tracks", data={"title": title, "artist": "Artist Demo", "isrc": "RO-A12-26-00900"},
                    files={"master": ("master.wav", WAV, "audio/wav")})
    assert r.status_code == 201, r.text
    return r.json()
