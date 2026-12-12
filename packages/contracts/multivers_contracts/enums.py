"""Valorile fixe din contract. Valorile sunt chei tehnice; textele în română le pune interfața."""

from enum import StrEnum


class VariantType(StrEnum):
    original = "original"
    sped_up = "sped_up"
    slowed_reverb = "slowed_reverb"
    bass_boost = "bass_boost"
    acapella = "acapella"
    karaoke = "karaoke"
    mashup = "mashup"


class ProcessStatus(StrEnum):
    """Starea unei variante sau a unui clip în producție."""

    queued = "queued"
    processing = "processing"
    ready = "ready"
    failed = "failed"


class ApprovalDecision(StrEnum):
    pending = "pending"
    approved = "approved"
    rejected = "rejected"


class JobStatus(StrEnum):
    queued = "queued"
    running = "running"
    done = "done"
    failed = "failed"


class JobKind(StrEnum):
    analyze = "analyze"
    separate = "separate"
    variant = "variant"
    clip = "clip"
    mashup = "mashup"
    radar_scan = "radar_scan"
    release_export = "release_export"


class Queue(StrEnum):
    """Cozile RQ și cine le consumă."""

    gpu = "gpu"  # workers/audio: separarea pistelor
    audio = "audio"  # workers/audio: variante, mastering, mashup
    video = "video"  # workers/video/render
    radar = "radar"  # workers/radar


class Lang(StrEnum):
    ro = "ro"
    en = "en"
    es = "es"


class TemplateStyle(StrEnum):
    hook_mare = "hook_mare"
    versuri_pe_ecran = "versuri_pe_ecran"
    inainte_dupa = "inainte_dupa"
    reactie = "reactie"


class VideoSource(StrEnum):
    artist = "artist"
    pexels = "pexels"


class RadarStatus(StrEnum):
    new = "new"
    claimed = "claimed"
    partner = "partner"
    takedown = "takedown"
    ignored = "ignored"


class RadarAction(StrEnum):
    claim = "claim"  # revendicare prin Content ID
    partner = "partner"  # propunere de parteneriat
    takedown = "takedown"  # cerere de eliminare
    ignore = "ignore"


class ReleaseStatus(StrEnum):
    draft = "draft"
    ready = "ready"
    sent = "sent"


class MashupMode(StrEnum):
    vocals_a_instrumental_b = "vocals_a_instrumental_b"
    alternate_choruses = "alternate_choruses"
