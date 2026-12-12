"""Worker-ul audio Multivers: analiză, separarea pistelor, variante, mastering și mashup.

Tot audio-ul circulă între funcții ca `numpy.float32`, de forma (canale, eșantioane), stereo, la 44,1 kHz.
"""

SR = 44100  # frecvența de lucru; modelele de separare o cer, iar variantele ies la ea


class AudioError(Exception):
    """O problemă pe care utilizatorul o poate înțelege și repara. Mesajul e în română și ajunge în interfață."""
