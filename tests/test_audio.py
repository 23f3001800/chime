import wave

from backend.app.voice.audio import pcm_duration_seconds, write_wav


def test_write_wav_round_trips_pcm(tmp_path):
    pcm = b"\x01\x00" * 24_000  # one second at 24 kHz
    path = tmp_path / "out.wav"

    write_wav(path, pcm, 24_000)

    with wave.open(str(path), "rb") as wav:
        assert wav.getframerate() == 24_000
        assert wav.getnchannels() == 1
        assert wav.getsampwidth() == 2
        assert wav.readframes(wav.getnframes()) == pcm
    assert pcm_duration_seconds(pcm, 24_000) == 1.0
