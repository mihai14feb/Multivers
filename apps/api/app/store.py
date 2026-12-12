"""Baza de date: câte un rând pe entitate, cu entitatea din contract salvată ca JSON.

Formele datelor sunt deja în contract; tabela doar le păstrează. Așa nu dublăm câmpurile
în modele SQL, iar o schimbare în contract nu cere migrare.
"""

from datetime import datetime, timezone
from typing import TypeVar

from pydantic import BaseModel
from sqlalchemy import JSON, Column
from sqlmodel import Field, Session, SQLModel, create_engine, select

T = TypeVar("T", bound=BaseModel)


class Record(SQLModel, table=True):
    kind: str = Field(primary_key=True)
    id: str = Field(primary_key=True)
    track_id: str | None = Field(default=None, index=True)
    data: dict = Field(sa_column=Column(JSON, nullable=False))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class Store:
    def __init__(self, url: str):
        args = {"check_same_thread": False} if url.startswith("sqlite") else {}
        if url.startswith("sqlite:///./"):
            from pathlib import Path

            Path(url.removeprefix("sqlite:///")).parent.mkdir(parents=True, exist_ok=True)
        self.engine = create_engine(url, connect_args=args)
        SQLModel.metadata.create_all(self.engine)

    def put(self, kind: str, obj: BaseModel, *, id: str | None = None, track_id: str | None = None) -> None:
        data = obj.model_dump(mode="json")
        rid = id or data["id"]
        tid = track_id if track_id is not None else data.get("track_id") or (data["id"] if kind == "track" else None)
        with Session(self.engine) as s:
            row = s.get(Record, (kind, rid))
            if row is None:
                row = Record(kind=kind, id=rid, track_id=tid, data=data)
            else:
                row.data, row.track_id = data, tid
            row.updated_at = datetime.now(timezone.utc)
            s.add(row)
            s.commit()

    def get(self, kind: str, id: str, model: type[T]) -> T | None:
        with Session(self.engine) as s:
            row = s.get(Record, (kind, id))
            return model.model_validate(row.data) if row else None

    def list(self, kind: str, model: type[T], *, track_id: str | None = None) -> list[T]:
        with Session(self.engine) as s:
            q = select(Record).where(Record.kind == kind)
            if track_id is not None:
                q = q.where(Record.track_id == track_id)
            rows = s.exec(q.order_by(Record.id)).all()
            return [model.model_validate(r.data) for r in rows]

    def delete(self, kind: str, id: str) -> None:
        with Session(self.engine) as s:
            row = s.get(Record, (kind, id))
            if row:
                s.delete(row)
                s.commit()

    def is_empty(self) -> bool:
        with Session(self.engine) as s:
            return s.exec(select(Record).limit(1)).first() is None
