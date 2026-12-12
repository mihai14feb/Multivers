from app.services.files import make_files
from app.settings import Settings


def test_stocarea_locala_salveaza_si_citeste(tmp_path):
    settings = Settings(multivers_storage="local", multivers_storage_dir=str(tmp_path / "obiecte"))
    files = make_files(settings)
    files.ensure_bucket()
    files.put("tracks/trk_1/master.wav", b"RIFF", "audio/wav")
    assert files.exists("tracks/trk_1/master.wav")
    assert files.get("tracks/trk_1/master.wav") == b"RIFF"
    assert not files.exists("tracks/trk_1/lipsa.wav")
    assert (tmp_path / "obiecte/multivers/tracks/trk_1/master.wav").is_file()
