"""Streaming level, stereo and spectrum measurements, loaded only with the analysis extra."""

import math
from importlib import import_module
from typing import Any

from ableton_mcp.offline.validation import Params

# Imports are deferred until a file analysis is requested. A base install has no scientific stack.
np = import_module("numpy")
signal = import_module("scipy.signal")


def db(amplitude: float) -> float:
    return round(20 * math.log10(max(amplitude, 1e-6)), 3)


def _filter(rate: int) -> Any:
    """Re-map the 48 kHz biquads to the incoming rate via the bilinear transform.

    ITU-R BS.1770, Annex 1, Tables 1 and 2. https://www.itu.int/rec/R-REC-BS.1770
    """
    filters = np.array(
        [
            [
                1.53512485958697,
                -2.69169618940638,
                1.19839281085285,
                1.0,
                -1.69065929318241,
                0.73248077421585,
            ],
            [1.0, -2.0, 1.0, 1.0, -1.99004745483398, 0.99007225036621],
        ]
    )
    ratio = (48000 - rate) / (48000 + rate)
    transform = np.array(
        [[1.0, 2 * ratio, ratio**2], [ratio, 1 + ratio**2, ratio], [ratio**2, 2 * ratio, 1.0]]
    )
    sections = (filters.reshape(-1, 3) @ transform).reshape(2, 6)
    return sections / sections[:, 3:4]


def _channel_gains(channels: int) -> Any:
    # Conventional WAV order. For six or more channels the fourth is LFE.
    weights = np.ones(channels)
    if channels >= 4:
        weights[3 if channels == 5 else 2 :] = 1.41
    if channels >= 6:
        weights[2:4] = [1.0, 0.0]
    return weights


def _gated(energy: Any, size: int, step: int, relative: float) -> Any:
    if len(energy) < size:
        return np.array([])
    full = np.convolve(energy, np.ones(size) / size, mode="valid")[::step]
    audible = full[full > 10 ** ((-70 + 0.691) / 10)]
    if not len(audible):
        return audible
    accepted = audible[audible >= audible.mean() * relative]
    return accepted


def _loudness(energy: Any) -> Params:
    blocks = _gated(energy, 4, 1, 0.1)
    short = _gated(energy, 30, 10, 0.01)
    integrated = -0.691 + 10 * math.log10(float(blocks.mean())) if len(blocks) else None
    span = None
    if len(short):
        low, high = np.percentile(10 * np.log10(short), [10, 95])
        span = round(float(high - low), 3)
    return {
        "integrated_lufs": round(integrated, 3) if integrated is not None else None,
        "loudness_range_lu": span,
    }


def _stereo(gram: Any, offsets: Any, frames: int) -> Params:
    if len(gram) < 2:
        return {"stereo_correlation": None, "balance_db": None, "stereo": {}}
    left, right = float(gram[0, 0]), float(gram[1, 1])
    cross = float(gram[0, 1])
    covariance = gram - np.outer(offsets, offsets) / frames
    divisor = math.sqrt(max(0, float(covariance[0, 0])) * max(0, float(covariance[1, 1])))
    correlation = (
        min(1.0, max(-1.0, float(covariance[0, 1]) / divisor)) if divisor > 1e-12 else None
    )
    mid = (left + right + 2 * cross) / 4
    side = (left + right - 2 * cross) / 4
    ratio = round(db(math.sqrt(max(0.0, side) / mid)), 3) if mid > 0 else None
    return {
        "stereo_correlation": round(correlation, 4) if correlation is not None else None,
        "balance_db": db(math.sqrt(right / left)) if left > 0 and right > 0 else None,
        "stereo": {
            "width_db": ratio,
            "left_rms_dbfs": db(math.sqrt(left / frames)),
            "right_rms_dbfs": db(math.sqrt(right / frames)),
        },
    }


def _spectrum(freq: Any, energy: Any) -> Params:
    bands = {
        "sub": (20, 60),
        "bass": (60, 250),
        "low_mid": (250, 500),
        "mid": (500, 2000),
        "presence": (2000, 5000),
        "brilliance": (5000, 10000),
        "air": (10000, 20000),
    }
    total = float(energy.sum())
    band_pct = {
        name: round(float(energy[(freq >= low) & (freq < high)].sum()) * 100 / (total or 1), 3)
        for name, (low, high) in bands.items()
    }
    center = float(freq @ energy) / total if total else None
    # Regress octave energies on log frequency, ignoring bands below the noise floor.
    octaves = []
    for octave in range(10):
        lo = 20 * 2**octave
        power = float(energy[(freq >= lo) & (freq < 2 * lo)].sum())
        if power > total * 1e-7 and 2 * lo <= freq[-1]:
            octaves.append((octave, 10 * math.log10(power)))
    tilt = None
    if len(octaves) >= 3:
        x, y = np.asarray(octaves).T
        tilt = round(float(np.polyfit(x, y, 1)[0]), 2)
    return {
        "centroid_hz": round(center, 2) if center is not None else None,
        "band_energy_pct": band_pct,
        "tilt_db_per_octave": tilt,
    }


def _width(freq: Any, power: Any) -> Params:
    widths: Params = {}
    for band, lower, upper in (("low", 20, 150), ("mid", 150, 5000), ("high", 5000, 20000)):
        mid, side = power[(freq >= lower) & (freq < upper)].sum(axis=0)
        widths[band] = db(math.sqrt(side / mid)) if mid > 0 else None
    return widths


# The interpolation kernel spans ten input frames on each side of a peak.
# Use the same explicit kernel for each window, including the final tail.
_PEAK_RADIUS = 10


class Meter:
    """Bound sample memory by processing one block at a time, carrying filter state forward."""

    def __init__(self, rate: int, channels: int) -> None:
        self.rate = rate
        self.channels = channels
        self.frames = 0
        self.peak = 0.0
        self.true_peak = 0.0
        self._up = 4 if rate < 96000 else 2 if rate < 192000 else 1
        self._peak_tail = np.empty((0, channels))
        self._peak_kernel = (
            signal.firwin(2 * _PEAK_RADIUS * self._up + 1, 1 / self._up, window=("kaiser", 5.0))
            if self._up > 1
            else None
        )
        self.clipped = 0
        self.segments = 0
        self.filters = _filter(rate)
        self.memory = np.zeros((2, 2, channels))
        self.weights = _channel_gains(channels)
        self.gram = np.zeros((channels, channels))
        self.offsets = np.zeros(channels)
        self.spectrum = np.zeros(8193)
        self.mid_side = np.zeros((8193, 2))
        self.frequencies = np.fft.rfftfreq(16384, 1.0 / rate)
        self.chromas: list[tuple[float, Any]] = []
        self.envelope: list[float] = []
        self.weighted: list[float] = []

    def _energy(self, block: Any) -> None:
        filtered, self.memory = signal.sosfilt(self.filters, block, axis=0, zi=self.memory)
        power = (filtered**2) @ self.weights
        # 100 ms K-weighted blocks and a 10 ms onset envelope. Except for the
        # final read the input chunk always spans an integer number of seconds.
        for source, target, fps in (
            (power, self.weighted, 10),
            (np.mean(block**2, axis=1), self.envelope, 100),
        ):
            edges = np.rint(
                np.arange(len(block) * fps // self.rate + 1) * (self.rate / fps)
            ).astype(int)
            if len(edges) > 1:
                summed = np.add.reduceat(source[: edges[-1]], edges[:-1])
                target.extend((summed / np.diff(edges)).tolist())

    def _analyze_bands(self, block: Any) -> None:
        # An orthonormal mid/side transform preserves total spectral power, including
        # anti-phase signals, and gives us the two spectra for band-specific width.
        samples = block
        if self.channels >= 2:
            samples = block.copy()
            samples[:, 0] = (block[:, 0] + block[:, 1]) / math.sqrt(2)
            samples[:, 1] = (block[:, 0] - block[:, 1]) / math.sqrt(2)
        size = min(len(samples), 8192)
        _, seconds, psd = signal.spectrogram(
            samples,
            fs=self.rate,
            window="hann",
            nperseg=size,
            noverlap=size // 2,
            nfft=16384,
            detrend=False,
            axis=0,
        )
        power = psd.mean(axis=-1) * len(samples)
        self.spectrum += power.sum(axis=1)
        if self.channels >= 2:
            self.mid_side += power[:, :2]
        pitched = (self.frequencies >= 50) & (self.frequencies <= 3000)
        bins = np.rint(69 + 12 * np.log2(self.frequencies[pitched] / 440)).astype(int) % 12
        start = (self.frames - len(block)) / self.rate
        for instant, spectrum in zip(seconds, psd[pitched].sum(axis=1).T, strict=True):
            self.chromas.append(
                (start + instant, np.bincount(bins, weights=spectrum, minlength=12))
            )

    def _interpolated_peak(self, frames: Any, start: int, stop: int) -> float:
        if start >= stop:
            return 0.0
        values = signal.resample_poly(frames, self._up, 1, axis=0, window=self._peak_kernel)
        return float(np.max(np.abs(values[start * self._up : stop * self._up])))

    def _peak_block(self, block: Any) -> None:
        self.true_peak = max(self.true_peak, self.peak)
        if self._up == 1:
            return
        # Defer the last radius of samples until their right context arrives.
        # Retain a second radius as left context, even for very short reads.
        start = max(0, len(self._peak_tail) - _PEAK_RADIUS)
        frames = np.concatenate((self._peak_tail, block), axis=0) if len(self._peak_tail) else block
        self.true_peak = max(
            self.true_peak, self._interpolated_peak(frames, start, len(frames) - _PEAK_RADIUS)
        )
        self._peak_tail = frames[-2 * _PEAK_RADIUS :].copy()

    def add(self, block: Any) -> None:
        if not len(block) or not np.isfinite(block).all():
            raise ValueError("Invalid or empty audio data")
        self.frames += len(block)
        self.segments += 1
        self.gram += block.T @ block
        self.offsets += block.sum(axis=0)
        self.peak = max(self.peak, float(np.max(np.abs(block))))
        self.clipped += int(np.count_nonzero(np.abs(block) >= 0.999))
        self._peak_block(block)
        self._energy(block)
        self._analyze_bands(block)

    def result(self) -> Params:
        # Only the end of the actual selection may have zero-padded right context.
        tail = self._peak_tail
        final_peak = self._interpolated_peak(tail, max(0, len(tail) - _PEAK_RADIUS), len(tail))
        rms = math.sqrt(float(np.trace(self.gram)) / (self.frames * self.channels))
        stereo = _stereo(self.gram, self.offsets, self.frames)
        if self.channels >= 2:
            stereo["stereo"]["band_width_db"] = _width(self.frequencies, self.mid_side)
        return {
            "sample_rate": self.rate,
            "channels": self.channels,
            "duration_s": round(self.frames / self.rate, 6),
            "segments": self.segments,
            "peak_dbfs": db(self.peak),
            "rms_dbfs": db(rms),
            "silent": self.peak < 0.001,
            "clipped_samples": self.clipped,
            "crest_factor_db": db(self.peak / rms) if rms else None,
            "true_peak_dbtp": db(max(self.true_peak, final_peak)),
            **_loudness(np.array(self.weighted)),
            **stereo,
            "spectrum": _spectrum(self.frequencies, self.spectrum),
        }
