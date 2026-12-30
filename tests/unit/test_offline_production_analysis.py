"""Run also in an isolated environment with the optional analysis extra."""

import json
import math

import pytest

from ableton_mcp.offline import execute

np = pytest.importorskip("numpy")
sf = pytest.importorskip("soundfile")
pytest.importorskip("scipy")


def analyze(path, action="analyze_file", **params):
    result = execute("audio_analysis", action, {"path": str(path), **params})
    json.dumps(result, allow_nan=False)
    return result


def tone(rate=48000, length=4):
    return 0.5 * np.sin(2 * np.pi * 997 * np.arange(length * rate) / rate)


@pytest.mark.parametrize("rate", [44100, 48000, 96000])
def test_levels_of_997_hz_mono_tone(tmp_path, rate):
    path = tmp_path / "tone.wav"
    sf.write(path, tone(rate), rate)
    report = analyze(path)
    assert report["integrated_lufs"] == pytest.approx(-9.03, abs=0.1)
    assert report["peak_dbfs"] == pytest.approx(-6.02, abs=0.1)
    assert report["true_peak_dbtp"] == pytest.approx(-6.02, abs=0.15)
    assert report["rms_dbfs"] == pytest.approx(-9.03, abs=0.1)
    assert report["crest_factor_db"] == pytest.approx(3.01, abs=0.1)
    assert report["loudness_range_lu"] == pytest.approx(0, abs=0.1)
    assert report["stereo_correlation"] is None
    assert report["spectrum"]["centroid_hz"] == pytest.approx(997, abs=1)
    assert report["channels"] == 1 and report["duration_s"] == 4


def test_silence_and_empty_signal(tmp_path):
    path = tmp_path / "silence.wav"
    sf.write(path, np.zeros((12000, 2)), 12000)
    report = analyze(path)
    assert report["silent"] and report["integrated_lufs"] is None
    assert report["estimates"]["key"] is None
    assert report["estimates"]["bpm"] is None
    assert report["warnings"]
    sf.write(path, np.zeros((0, 2)), 12000)
    with pytest.raises(ValueError, match="empty"):
        analyze(path)


def test_anti_phase_clipping_and_comparison(tmp_path):
    a = tmp_path / "mix.wav"
    b = tmp_path / "reference.aiff"
    data = tone()
    sf.write(a, np.column_stack((data, -data)), 48000, subtype="FLOAT")
    sf.write(b, np.column_stack((data, data)) / 2, 48000)
    report = analyze(a, "compare", reference_path=str(b), start_s=1, end_s=2)
    assert report["mix"]["stereo_correlation"] == pytest.approx(-1)
    assert report["mix"]["duration_s"] == 1
    assert report["mix"]["spectrum"]["centroid_hz"] == pytest.approx(997, abs=1)
    assert report["reference"]["stereo_correlation"] == pytest.approx(1)
    assert report["differences"]["integrated_lufs"] == pytest.approx(6.02, abs=0.1)
    assert report["mix"]["warnings"]
    sf.write(a, data * 3, 48000)
    assert analyze(a)["clipped_samples"] > 0


def test_tempo_estimate_and_supplied_bpm(tmp_path):
    path = tmp_path / "beats.wav"
    signal = np.zeros(48000 * 8)
    signal[::24000] = 1
    sf.write(path, signal, 48000)
    assert analyze(path)["estimates"]["bpm"] == pytest.approx(120, abs=1)
    report = analyze(path, bpm=90)
    assert report["estimates"]["bpm"] == 90


def test_captures_are_streamed_without_deleting_caller_files(tmp_path):
    path = tmp_path / "capture.wav"
    sf.write(path, np.zeros((8000 * 180, 2)), 8000)
    with pytest.raises(ValueError, match="limit"):
        analyze(path)
    report = analyze(path, "analyze_capture")
    assert report["duration_s"] == 180 and report["segments"] >= 2
    assert path.is_file()
    assert analyze(path, start_s=1, end_s=4)["duration_s"] == 3


@pytest.mark.parametrize(
    "params",
    [
        {"start_s": float("nan")},
        {"start_s": 4, "end_s": 1},
        {"end_s": math.inf},
        {"bpm": True},
        {"start_s": 25},
    ],
)
def test_bounds(tmp_path, params):
    path = tmp_path / "file.wav"
    sf.write(path, tone(), 48000)
    with pytest.raises(ValueError, match=r".+"):
        analyze(path, **params)


def test_band_width_tilt_and_chords_are_labeled_as_estimates(tmp_path):
    path = tmp_path / "calibration.wav"
    samples = np.arange(2 * 48000) / 48000
    center = sum(0.1 * np.sin(2 * np.pi * hz * samples) for hz in (261.6256, 329.6276, 391.9954))
    wide = 0.025 * np.sin(2 * np.pi * 6000 * samples)
    bass = 0.025 * np.sin(2 * np.pi * 80 * samples)
    sf.write(path, np.column_stack((center + wide + bass, center - wide / 2 + bass)), 48000)
    report = analyze(path, bpm=120)
    estimates = report["estimates"]
    assert estimates["heuristic"]
    assert estimates["chords"]["assumed_meter"] == "4/4"
    assert estimates["chords"]["labels"] == ["C major"]
    assert estimates["key"] == "C major"
    widths = report["stereo"]["band_width_db"]
    assert widths["high"] > 0 and widths["low"] < -40
    assert math.isfinite(report["spectrum"]["tilt_db_per_octave"])


@pytest.mark.parametrize("rate,channels", [(48000, 2), (96000, 1), (192000, 1)])
def test_true_peak_independent_of_chunk_edges(rate, channels):
    from ableton_mcp.offline.levels import Meter

    # Deliberately split on a maximum, including blocks smaller than the FIR overlap.
    signal = 0.94 * np.cos(2 * np.pi * 100 * np.arange(rate) / rate)
    signal[:100] *= np.linspace(0, 1, 100)
    signal[-100:] *= np.linspace(1, 0, 100)
    data = np.column_stack([signal, -signal])[:, :channels]
    whole, stream = Meter(rate, channels), Meter(rate, channels)
    whole.add(data)
    for block in np.split(data, [1, 8, rate // 2, rate // 2 + 4, rate - 2]):
        stream.add(block)
    assert stream.result()["true_peak_dbtp"] == pytest.approx(
        whole.result()["true_peak_dbtp"], abs=0.001
    )
    assert stream.result()["true_peak_dbtp"] < 0


def test_true_peak_at_fifteen_second_capture_boundary(tmp_path):
    rate = 48000
    signal = 0.94 * np.cos(2 * np.pi * 100 * np.arange(rate * 16) / rate)
    signal[:1000] *= np.linspace(0, 1, 1000)
    signal[-1000:] *= np.linspace(1, 0, 1000)
    path = tmp_path / "continuous.wav"
    sf.write(path, signal, rate, subtype="FLOAT")
    result = analyze(path, "analyze_capture")
    assert result["segments"] > 1 and result["clipped_samples"] == 0
    assert result["true_peak_dbtp"] == pytest.approx(-0.532, abs=0.02)
    assert not any("clipping" in message for message in result["warnings"])


def test_true_intersample_clipping_remains_detectable(tmp_path):
    rate = 48000
    signal = 1.05 * np.sin(np.pi * np.arange(rate) / 2 + np.pi / 4)
    signal[:100] *= np.linspace(0, 1, 100)
    signal[-100:] *= np.linspace(1, 0, 100)
    path = tmp_path / "interpolated.wav"
    sf.write(path, signal, rate, subtype="FLOAT")
    result = analyze(path)
    assert result["clipped_samples"] == 0
    assert result["peak_dbfs"] < 0 < result["true_peak_dbtp"]
    assert any("clipping" in message for message in result["warnings"])
