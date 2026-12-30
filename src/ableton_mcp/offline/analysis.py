"""Bounded analysis of existing files and a symmetric comparison of two reports."""

import math
from importlib import import_module
from pathlib import Path
from typing import Any

from ableton_mcp.offline.levels import Meter, np, signal
from ableton_mcp.offline.validation import Params, number, text

sf = import_module("soundfile")
_MAX_FILE = 128 * 1024 * 1024
_MAX_SAMPLES = 6_000_000
_MAX_CAPTURE = 180
_MAX_BLOCK_SAMPLES = 1_600_000
_ROOTS = "C C# D D# E F F# G G# A A# B".split()
_CHORDS = {
    "major": (0, 4, 7),
    "minor": (0, 3, 7),
    "diminished": (0, 3, 6),
    "augmented": (0, 4, 8),
    "dominant7": (0, 4, 7, 10),
    "major7": (0, 4, 7, 11),
    "minor7": (0, 3, 7, 10),
}


def _bounds(file: Any, params: Params, capture: bool) -> tuple[int, int]:
    rate, channels = file.samplerate, file.channels
    if not 8000 <= rate <= 192000 or not 1 <= channels <= 8:
        raise ValueError("Expected 1..8 channels at 8..192 kHz")
    if file.frames <= 0:
        raise ValueError("Cannot analyze an empty file")
    duration = file.frames / rate
    first = round(number(params.get("start_s", 0), "start_s", 0, duration) * rate)
    end = round(number(params.get("end_s", duration), "end_s", 0, duration) * rate)
    length = end - first
    if length <= 0:
        raise ValueError("Requested audio range is empty")
    if capture:
        if length > _MAX_CAPTURE * rate or length * channels > 72_000_000:
            raise ValueError("Capture exceeds 180 s or decoded sample limit")
    elif length > 120 * rate or length * channels > _MAX_SAMPLES:
        raise ValueError(
            "File analysis limit is 120 s or 6 million samples. Select a shorter range"
        )
    return first, length


def _read(path: Path, params: Params, capture: bool) -> Meter:
    if not path.is_file() or not 0 < path.stat().st_size <= _MAX_FILE:
        raise ValueError("Expected a nonempty local audio file at most 128 MiB")
    try:
        with sf.SoundFile(str(path), mode="r") as audio:
            start, remaining = _bounds(audio, params, capture)
            rate, channels = audio.samplerate, audio.channels
            meter = Meter(rate, channels)
            audio.seek(start)
            block_size = rate * max(1, min(15, _MAX_BLOCK_SAMPLES // (rate * channels)))
            while remaining:
                size = min(remaining, block_size)
                frames = audio.read(size, dtype="float64", always_2d=True)
                if len(frames) != size:
                    raise ValueError("File ended before the requested audio range")
                meter.add(frames)
                remaining -= size
            return meter
    except (RuntimeError, OSError) as exc:
        raise ValueError("Unable to decode the local audio file") from exc


def _key(meter: Meter) -> str | None:
    mask = (meter.frequencies >= 50) & (meter.frequencies <= 3000)
    bins = np.rint(69 + 12 * np.log2(meter.frequencies[mask] / 440)).astype(int) % 12
    chroma = np.bincount(bins, weights=np.sqrt(meter.spectrum[mask]), minlength=12)
    if not chroma.any() or (chroma > chroma.max() * 0.08).sum() < 3:
        return None
    profiles = {
        "major": [3, 0, 1, 0, 2, 1, 0, 2, 0, 1, 0, 1],
        "minor": [3, 0, 1, 2, 0, 1, 0, 2, 1, 0, 1, 0],
    }
    scores = sorted(
        (float(chroma @ np.roll(profile, root)), f"{_ROOTS[root]} {mode}")
        for mode, profile in profiles.items()
        for root in range(12)
    )
    return scores[-1][1] if scores[-1][0] > scores[-2][0] * 1.01 else None


def _chord(energy: Any) -> str | None:
    if not energy.any():
        return None
    pitch = np.sqrt(energy / energy.max())
    if np.count_nonzero(pitch > 0.15) < 3:
        return None
    scores = []
    for root, name in enumerate(_ROOTS):
        for label, intervals in _CHORDS.items():
            indices = [(root + i) % 12 for i in intervals]
            score = float(pitch[indices].sum()) / math.sqrt(len(indices))
            if pitch[indices].min() > 0.15:
                scores.append((score, f"{name} {label}"))
    if not scores:
        return None
    score, chord = max(scores)
    return chord if score > 0.75 * float(np.linalg.norm(pitch)) else None


def _chords(meter: Meter, bpm: float) -> Params:
    # Audio files alone do not establish bar boundaries or the set's time signature.
    seconds = 240 / bpm
    bars = np.zeros((math.ceil(meter.frames / meter.rate / seconds), 12))
    for instant, chroma in meter.chromas:
        bars[min(len(bars) - 1, int(instant / seconds))] += chroma
    return {
        "assumed_meter": "4/4",
        "origin": "selection_start",
        "window_s": round(seconds, 6),
        "labels": [_chord(energy) for energy in bars],
    }


def _rhythm(meter: Meter, bpm: float | None) -> Params:
    """Onset autocorrelation and offbeat timing, explicitly labelled as estimates."""
    envelope = np.sqrt(np.asarray(meter.envelope))
    flux = np.maximum(np.diff(envelope, prepend=0), 0)
    peaks, _ = signal.find_peaks(flux, distance=5, height=float(flux.max(initial=0)) * 0.12)
    source = "supplied" if bpm is not None else "estimated"
    if bpm is None and len(peaks) >= 4 and len(flux) >= 200:
        ac = signal.correlate(flux, flux, mode="full", method="fft")[len(flux) - 1 :]
        lag = 30 + int(np.argmax(ac[30:101]))
        if float(ac[lag]) > 0.15 * float(ac[0]):
            bpm = round(6000 / lag, 1)
    swing = None
    if bpm and len(peaks):
        beat = 6000 / bpm
        phases = ((peaks - peaks[0]) / beat) % 1
        offbeats = phases[(phases > 0.35) & (phases < 0.8)]
        if len(offbeats) >= 3:
            swing = round(float(np.median(offbeats)) * 100, 1)
    return {
        "bpm": bpm,
        "bpm_source": source if bpm else None,
        "swing_percent": swing,
        "onsets": len(peaks),
    }


def _warnings(report: Params) -> list[str]:
    if report["silent"]:
        return ["Signal is silent or below the level threshold."]
    warnings = []
    if report["clipped_samples"] or report["true_peak_dbtp"] > 0:
        warnings.append("Peak level suggests clipping. Check headroom.")
    if (report["stereo_correlation"] or 0) < 0:
        warnings.append("Negative stereo correlation. Check the mono mix.")
    if abs(report["balance_db"] or 0) > 6:
        warnings.append("Left and right levels differ by more than 6 dB.")
    if report["channels"] > 2:
        warnings.append(
            "Loudness assumes conventional WAV channel order. Stereo uses the first pair."
        )
    return warnings


def _report(path: object, params: Params, capture: bool) -> Params:
    bpm = number(params["bpm"], "bpm", 20, 400) if params.get("bpm") is not None else None
    meter = _read(Path(text(path, "path", 4096)), params, capture)
    report = meter.result()
    report["estimates"] = {**_rhythm(meter, bpm), "key": _key(meter), "heuristic": True}
    if bpm is not None:
        report["estimates"]["chords"] = _chords(meter, bpm)
    report["warnings"] = _warnings(report)
    return report


def _difference(mix: Params, reference: Params) -> Params:
    result: Params = {}
    for key in (
        "integrated_lufs",
        "loudness_range_lu",
        "peak_dbfs",
        "rms_dbfs",
        "true_peak_dbtp",
        "crest_factor_db",
        "stereo_correlation",
        "balance_db",
    ):
        a, b = mix[key], reference[key]
        result[key] = round(a - b, 3) if a is not None and b is not None else None
    a_bands = mix["spectrum"]["band_energy_pct"]
    b_bands = reference["spectrum"]["band_energy_pct"]
    result["band_energy_delta_db"] = {
        name: round(10 * math.log10(a_bands[name] / b_bands[name]), 2)
        if a_bands[name] and b_bands[name]
        else None
        for name in a_bands
    }
    return result


def execute(action: str, params: Params) -> Params:
    if action not in ("analyze_file", "analyze_capture", "compare"):
        raise ValueError("Unknown audio analysis action")
    mix = _report(params.get("path"), params, action == "analyze_capture")
    if action != "compare":
        return mix
    reference = _report(params.get("reference_path"), params, False)
    return {
        "mix": mix,
        "reference": reference,
        "differences": _difference(mix, reference),
        "comparison": "Mix minus reference. Band energy is relative to total power.",
    }
