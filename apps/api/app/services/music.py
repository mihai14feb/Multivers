"""Compatibilitatea a două piese pentru mashup: tempo și tonalitate (roata Camelot)."""

from multivers_contracts import MashupFit, Track

# tonalitățile în română → poziția pe roata Camelot (A = minor, B = major)
CAMELOT = {
    "La♭ minor": "1A", "Sol# minor": "1A", "Si major": "1B",
    "Mi♭ minor": "2A", "Re# minor": "2A", "Fa# major": "2B", "Sol♭ major": "2B",
    "Si♭ minor": "3A", "Re♭ major": "3B", "Do# major": "3B",
    "Fa minor": "4A", "La♭ major": "4B", "Sol# major": "4B",
    "Do minor": "5A", "Mi♭ major": "5B", "Re# major": "5B",
    "Sol minor": "6A", "Si♭ major": "6B",
    "Re minor": "7A", "Fa major": "7B",
    "La minor": "8A", "Do major": "8B",
    "Mi minor": "9A", "Sol major": "9B",
    "Si minor": "10A", "Re major": "10B",
    "Fa# minor": "11A", "Sol♭ minor": "11A", "La major": "11B",
    "Re♭ minor": "12A", "Do# minor": "12A", "Mi major": "12B",
}


def keys_compatible(a: str | None, b: str | None) -> bool:
    ca, cb = CAMELOT.get(a or ""), CAMELOT.get(b or "")
    if not ca or not cb:
        return False
    na, la, nb, lb = int(ca[:-1]), ca[-1], int(cb[:-1]), cb[-1]
    if na == nb:
        return True  # aceeași tonalitate sau relativele (4A ↔ 4B)
    return la == lb and (abs(na - nb) in (1, 11))  # vecinii pe roată


def fit(a: Track, b: Track) -> MashupFit:
    bpm_a, bpm_b = a.bpm or 120, b.bpm or 120
    change = (bpm_a - bpm_b) / bpm_b * 100
    compatible = keys_compatible(a.key, b.key)
    # tempo: până la 3 % e aproape inaudibil, peste 15 % se aude clar
    tempo_score = max(0.0, 100 - max(0.0, abs(change) - 3) * 4)
    score = round(0.55 * tempo_score + 0.45 * (100 if compatible else 20))
    return MashupFit(track_a_id=a.id, track_b_id=b.id, score_pct=min(100, score), target_bpm=bpm_a,
                     b_tempo_change_pct=round(change, 1), key_a=a.key or "necunoscută", key_b=b.key or "necunoscută",
                     keys_compatible=compatible)
