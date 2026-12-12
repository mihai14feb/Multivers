"""Formele datelor din Multivers. Toată echipa scrie cod pe ele; le schimbă doar Mihai.

Id-urile au prefix, ca să se vadă din ce sunt: trk_, var_, clp_, job_, apv_, rdr_, rel_.
Timpii sunt ISO 8601 în UTC. Duratele sunt în secunde. Fișierele sunt chei de stocare
(vezi docs/echipa/README.md), niciodată URL-uri: API-ul face linkuri semnate.
"""

from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field

from .enums import (
    ApprovalDecision,
    JobKind,
    JobStatus,
    Lang,
    MashupMode,
    ProcessStatus,
    RadarAction,
    RadarStatus,
    ReleaseStatus,
    TemplateStyle,
    VariantType,
    VideoSource,
)


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid", use_enum_values=True, json_schema_serialization_defaults_required=True)


# --------------------------------------------------------------------------- piese


class TrackCreate(Model):
    """Câmpurile trimise la încărcare, alături de fișierul master (multipart)."""

    title: str = Field(min_length=1, max_length=200)
    artist: str = Field(min_length=1, max_length=200)
    isrc: str | None = Field(default=None, pattern=r"^[A-Z]{2}-?[A-Z0-9]{3}-?\d{2}-?\d{5}$")
    released_on: date | None = None


class TrackUpdate(Model):
    """Corectura datelor unei piese, după încărcare. Câmpurile lipsă rămân cum sunt; `isrc: null` îl șterge."""

    title: str | None = Field(default=None, min_length=1, max_length=200)
    artist: str | None = Field(default=None, min_length=1, max_length=200)
    isrc: str | None = Field(default=None, pattern=r"^[A-Z]{2}-?[A-Z0-9]{3}-?\d{2}-?\d{5}$")
    released_on: date | None = None


class Track(Model):
    id: str = Field(pattern=r"^trk_")
    title: str
    artist: str
    isrc: str | None = None
    released_on: date | None = None
    bpm: float | None = Field(default=None, description="Detectat la analiză.")
    key: str | None = Field(default=None, description="Tonalitatea, în română: „Fa minor”.")
    duration_sec: float | None = None
    master_key: str = Field(description="tracks/{id}/master.wav sau .flac")
    footage_keys: list[str] = Field(default_factory=list, description="Clipurile artistului: tracks/{id}/footage/{nume}")
    created_at: datetime
    updated_at: datetime


class VariantBrief(Model):
    type: VariantType
    status: ProcessStatus
    approval: ApprovalDecision


class TrackListItem(Model):
    """Un rând din catalogul de piese."""

    track: Track
    variants: list[VariantBrief]
    clips_count: int = 0
    unofficial_count: int = Field(default=0, description="Variante neoficiale găsite de radar și nerevendicate.")


# --------------------------------------------------------------------------- variante


class VariantParams(Model):
    tempo_pct: float = Field(default=0, ge=-30, le=30)
    reverb_mix_pct: float = Field(default=0, ge=0, le=100)
    pitch_st: float = Field(default=0, ge=-6, le=6, description="Semitonuri.")
    bass_db: float = Field(default=0, ge=0, le=12)


DEFAULT_PARAMS: dict[VariantType, VariantParams] = {
    VariantType.sped_up: VariantParams(tempo_pct=20),
    VariantType.slowed_reverb: VariantParams(tempo_pct=-18, reverb_mix_pct=35, pitch_st=-2),
    VariantType.bass_boost: VariantParams(bass_db=6),
    VariantType.acapella: VariantParams(),
    VariantType.karaoke: VariantParams(),
}


class Variant(Model):
    id: str = Field(pattern=r"^var_")
    track_id: str = Field(pattern=r"^trk_")
    type: VariantType
    params: VariantParams
    status: ProcessStatus
    approval: ApprovalDecision = ApprovalDecision.pending
    isrc: str | None = None
    title_at_distributor: str | None = Field(default=None, description="„Noapte pe A2 (Slowed + Reverb)”")
    audio_key: str | None = Field(default=None, description="tracks/{track_id}/variants/{type}.wav")
    bpm: float | None = None
    lufs: float | None = None
    duration_sec: float | None = None
    created_at: datetime


class VariantsRequest(Model):
    """Pornește generarea. Parametrii lipsă iau valorile din DEFAULT_PARAMS."""

    types: list[VariantType] = Field(min_length=1)
    params: dict[VariantType, VariantParams] = Field(default_factory=dict)
    generate_clips: bool = True
    hook_langs: list[Lang] = Field(default_factory=lambda: [Lang.ro, Lang.en])


class VariantUpdate(Model):
    """Reglajele de pe ecranul Variante; schimbarea lor pornește o nouă randare."""

    params: VariantParams


# --------------------------------------------------------------------------- clipuri


class Hook(Model):
    lang: Lang
    text: str = Field(min_length=1, max_length=60)


class ClipCopy(Model):
    """Ce întoarce Claude pentru un clip (JSON pe schemă)."""

    hooks: list[Hook] = Field(min_length=1)
    caption_cta: str = Field(max_length=120)
    template_style: TemplateStyle


class ClipLicense(Model):
    provider: str = Field(description="„artist”, „pixabay” (filmarea de rezervă) sau „pexels” (datele vechi)")
    author: str | None = None
    url: str | None = None


class Clip(Model):
    id: str = Field(pattern=r"^clp_")
    track_id: str = Field(pattern=r"^trk_")
    variant_id: str = Field(pattern=r"^var_")
    template_style: TemplateStyle
    hooks: list[Hook]
    caption_cta: str
    source: VideoSource
    source_file: str | None = Field(default=None, description="Numele fișierului original, pentru afișare.")
    license: ClipLicense | None = None
    start_sec: float = Field(ge=0, description="De unde începe fragmentul din variantă.")
    duration_sec: float = Field(default=15, gt=0, le=60)
    status: ProcessStatus
    approval: ApprovalDecision = ApprovalDecision.pending
    video_key: str | None = Field(default=None, description="tracks/{track_id}/clips/{id}.mp4")
    thumb_key: str | None = Field(default=None, description="tracks/{track_id}/clips/{id}.jpg")


class ClipUpdate(Model):
    hooks: list[Hook] | None = None
    caption_cta: str | None = Field(default=None, max_length=120)
    template_style: TemplateStyle | None = None
    source: VideoSource | None = None


# --------------------------------------------------------------------------- job-uri


class Job(Model):
    """Progresul îl scrie worker-ul în Redis: hash job:{id} (status, step, progress, error), canal jobs:{id}."""

    id: str = Field(pattern=r"^job_")
    kind: JobKind
    status: JobStatus
    step: str | None = Field(default=None, description="Textul pasului, în română: „Separare piste”.")
    progress: int = Field(default=0, ge=0, le=100)
    error: str | None = None
    track_id: str | None = None
    target_id: str | None = Field(default=None, description="Varianta, clipul sau pachetul la care lucrează.")
    created_at: datetime
    updated_at: datetime


class JobEvent(Model):
    """Un mesaj SSE de la /jobs/{id}/events."""

    job_id: str = Field(pattern=r"^job_")
    status: JobStatus
    step: str | None = None
    progress: int = Field(ge=0, le=100)
    error: str | None = None


# --------------------------------------------------------------------------- aprobare


class ApprovalItem(Model):
    variant_id: str = Field(pattern=r"^var_")
    variant_type: VariantType
    decision: ApprovalDecision = ApprovalDecision.pending
    decided_at: datetime | None = None


class Approval(Model):
    """Ce vede artistul pe telefon la /aprobare/{token}."""

    token: str = Field(min_length=16)
    track_id: str = Field(pattern=r"^trk_")
    track_title: str
    requested_by: str = Field(description="„Manager label”")
    items: list[ApprovalItem]
    requested_at: datetime
    expires_at: datetime
    submitted_at: datetime | None = None
    signature: str | None = Field(default=None, description="ML-DSA-65, base64, peste răspuns.")
    signer_key_id: str | None = None


class ApprovalDecisionIn(Model):
    variant_id: str = Field(pattern=r"^var_")
    decision: ApprovalDecision


class ApprovalSubmit(Model):
    decisions: list[ApprovalDecisionIn] = Field(min_length=1)


# --------------------------------------------------------------------------- radar


class RadarVideo(Model):
    id: str = Field(pattern=r"^rdr_")
    track_id: str = Field(pattern=r"^trk_")
    youtube_id: str
    url: str
    title: str
    channel: str
    channel_subscribers: int | None = None
    variant_type: VariantType
    match_pct: float = Field(ge=0, le=100, description="Cât de sigur e că video-ul e o variantă a piesei, după titlu, durată, descriere și, când e confirmat, după sunet (amprenta audio).")
    views: int = Field(ge=0)
    found_at: datetime
    status: RadarStatus = RadarStatus.new
    # Dovada: de ce credem că videoul e o variantă a piesei. Toate sunt goale până când radarul ascultă videoul.
    duration_sec: float | None = Field(default=None, ge=0, description="Durata videoului.")
    published_at: datetime | None = Field(default=None, description="Când a fost urcat videoul.")
    audio_pct: float | None = Field(default=None, ge=0, le=100, description="Cât seamănă sunetul videoului cu masterul, pe o bucată de 30 s (amprenta audio). Gol: videoul n-a fost ascultat încă. De la 40 în sus e confirmat după sunet.")
    audio_speed: float | None = Field(default=None, gt=0, description="Tempo-ul găsit față de original: 1.25 = cu 25 % mai repede, 0.8 = cu 20 % mai încet.")
    audio_pitch: float | None = Field(default=None, gt=0, description="Înălțimea găsită față de original, ca raport de frecvență: 1.06 ≈ un semiton mai sus.")
    audio_judge: str | None = Field(default=None, description="Cine a confirmat sunetul: „fingerprint” (amprenta Chromaprint) sau „listener” (al doilea ascultător, un model care aude audio).")
    has_clip: bool = Field(default=False, description="Bucata de 30 s ascultată de radar se poate reda: GET /radar/{id}/clip.")


class RadarActionIn(Model):
    action: RadarAction


class DemandBar(Model):
    variant_type: VariantType
    views: int = Field(ge=0)


class GoldmineItem(Model):
    track_id: str = Field(pattern=r"^trk_")
    title: str
    subtitle: str = Field(description="„album Neon · 2025”")
    unofficial_views: int = Field(ge=0, description="În perioada cerută.")
    trend_pct: float = Field(description="Față de perioada anterioară.")
    top_variant: VariantType
    official_variants: int = Field(ge=0, le=6)
    videos_count: int = Field(ge=0)
    channels_count: int = Field(ge=0)
    demand: list[DemandBar]
    content_id_claimed: bool = False
    # Separat de variante: originalul neschimbat, reurcat de alții (videouri cu versuri), confirmat după sunet.
    reuploads_count: int = Field(default=0, ge=0, description="Câte reîncărcări ale originalului a confirmat radarul după sunet.")
    reuploads_views: int = Field(default=0, ge=0, description="Vizualizările acelor reîncărcări. Nu intră în unofficial_views.")
    candidates_count: int = Field(default=0, ge=0, description="Câte videouri găsite n-au fost ascultate încă. Nu intră în nicio cifră.")


# --------------------------------------------------------------------------- lansare


class ReleaseItem(Model):
    variant_id: str = Field(pattern=r"^var_")
    variant_type: VariantType
    title_at_distributor: str
    isrc: str
    content_id: bool = True
    canvas_clip_id: str | None = Field(default=None, pattern=r"^clp_")
    approval: ApprovalDecision


class ChecklistItem(Model):
    key: str
    label: str
    done: bool
    detail: str | None = Field(default=None, description="„3 / 4”, „după aprobare”")


class Release(Model):
    id: str = Field(pattern=r"^rel_")
    track_id: str = Field(pattern=r"^trk_")
    items: list[ReleaseItem]
    release_date: date | None = None
    release_time: str | None = Field(default=None, description="„00:00”, ora României")
    distributor: str | None = None
    checklist: list[ChecklistItem]
    status: ReleaseStatus = ReleaseStatus.draft
    manifest_signature: str | None = Field(default=None, description="ML-DSA-65, base64.")
    package_key: str | None = Field(default=None, description="tracks/{track_id}/release/{id}.zip")


class ReleaseUpdate(Model):
    items: list[ReleaseItem] | None = None
    release_date: date | None = None
    release_time: str | None = None
    distributor: str | None = None


# --------------------------------------------------------------------------- mashup


class MashupFit(Model):
    """Compatibilitatea a două piese, pentru ecranul Mashup."""

    track_a_id: str = Field(pattern=r"^trk_")
    track_b_id: str = Field(pattern=r"^trk_")
    score_pct: float = Field(ge=0, le=100)
    target_bpm: float
    b_tempo_change_pct: float
    key_a: str
    key_b: str
    keys_compatible: bool


class MashupRequest(Model):
    track_a_id: str = Field(pattern=r"^trk_")
    track_b_id: str = Field(pattern=r"^trk_")
    mode: MashupMode = MashupMode.vocals_a_instrumental_b
    transition_bars: int = Field(default=16, ge=4, le=32)
    start_sec: float = Field(default=0, ge=0)


# --------------------------------------------------------------------------- erori


class ApiError(Model):
    """Corpul oricărei erori. Mesajul e în română și spune și cum se repară."""

    error: str
    message: str


__all__ = [name for name in dir() if not name.startswith("_")]
