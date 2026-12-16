"""Physical 5-Tier Suntory Hall / Concert Stage 3D Stereo Impulse Response engine."""

import math
import numpy as np
from scipy.signal import butter, fftconvolve, sosfilt

DEFAULT_TIERS = {
    "stage_spotlight": {"rt60": 0.78, "wet": 0.11, "pre_ms": 4.5,  "lp_hz": 8400.0, "hp_hz": 140.0, "seed": 505},
    "front_strings":   {"rt60": 0.95, "wet": 0.16, "pre_ms": 7.5,  "lp_hz": 7200.0, "hp_hz": 160.0, "seed": 101},
    "mid_winds_keys":  {"rt60": 1.25, "wet": 0.21, "pre_ms": 13.0, "lp_hz": 6400.0, "hp_hz": 175.0, "seed": 202},
    "rear_brass_perc": {"rt60": 1.60, "wet": 0.26, "pre_ms": 19.0, "lp_hz": 5400.0, "hp_hz": 185.0, "seed": 303},
    "cathedral_loft":  {"rt60": 2.15, "wet": 0.33, "pre_ms": 26.0, "lp_hz": 4600.0, "hp_hz": 200.0, "seed": 404},
}


def build_concert_hall_irs(sr: int = 48000, tiers=None):
    """
    Synthesize deterministic 48 kHz stereo Concert Hall Impulse Responses for 5 seating depths:
      - stage_spotlight : Row-1 Concert Grand Piano / soloists (tight warm reflections)
      - front_strings   : Close Decca Tree string orchestra (crisp bow rosin)
      - mid_winds_keys  : Mid-stage woodwinds, harp, marimba, celesta
      - rear_brass_perc : Deep symphonic risers for Wagnerian brass & percussion
      - cathedral_loft  : High rear loft for 80-voice choir & cathedral pipe organ
    """
    tiers = tiers or DEFAULT_TIERS
    irs = {}
    for name, cfg in tiers.items():
        rng = np.random.default_rng(cfg["seed"])
        ir_len = int((cfg["rt60"] + 0.15) * sr)
        ir = np.zeros((ir_len, 2), dtype=np.float32)

        pre = cfg["pre_ms"]
        er_taps = [
            (pre + 0.0,  0.42, 0.38),
            (pre + 4.1,  0.30, 0.42),
            (pre + 9.4,  0.26, 0.32),
            (pre + 14.8, 0.28, 0.24),
            (pre + 22.1, 0.20, 0.22),
            (pre + 30.8, 0.17, 0.19),
            (pre + 41.2, 0.14, 0.15),
        ]
        for ms, gL, gR in er_taps:
            idx = int(ms * 0.001 * sr)
            if 0 <= idx < ir_len:
                ir[idx, 0] += gL
                ir[idx, 1] += gR

        t_start = int((pre + 16.0) * 0.001 * sr)
        t = np.arange(ir_len - t_start, dtype=np.float32) / float(sr)
        tau = cfg["rt60"] / 6.907755
        env = np.exp(-t / tau) * (1.0 - np.exp(-t / 0.024))

        # Coherent low-mid hall warmth + decorrelated stereo diffuse tail
        n_common = rng.standard_normal(len(t)).astype(np.float32) * env
        nL = rng.standard_normal(len(t)).astype(np.float32) * env
        nR = rng.standard_normal(len(t)).astype(np.float32) * env
        ir[t_start:, 0] += 0.06 * n_common + 0.08 * nL
        ir[t_start:, 1] += 0.06 * n_common + 0.08 * nR

        sos_hp = butter(2, cfg["hp_hz"], btype="highpass", fs=sr, output="sos")
        sos_lp = butter(2, cfg["lp_hz"], btype="lowpass", fs=sr, output="sos")
        ir[:, 0] = sosfilt(sos_lp, sosfilt(sos_hp, ir[:, 0]))
        ir[:, 1] = sosfilt(sos_lp, sosfilt(sos_hp, ir[:, 1]))

        rms = math.sqrt(float(np.mean(ir ** 2)) + 1e-12)
        ir /= (rms * 18.0)
        irs[name] = (ir.astype(np.float32), float(cfg["wet"]))
    return irs


def apply_hall_convolution(stereo_buf: np.ndarray, tier: str, hall_irs: dict) -> np.ndarray:
    """Convolve a stereo track buffer with its physical stage-depth impulse response."""
    if tier not in hall_irs:
        return stereo_buf
    ir, wet = hall_irs[tier]
    n = stereo_buf.shape[0]
    wet_L = fftconvolve(stereo_buf[:, 0], ir[:, 0], mode="full")[:n]
    wet_R = fftconvolve(stereo_buf[:, 1], ir[:, 1], mode="full")[:n]
    out = stereo_buf.copy()
    out[:, 0] = stereo_buf[:, 0] + wet * (0.85 * wet_L + 0.15 * wet_R)
    out[:, 1] = stereo_buf[:, 1] + wet * (0.85 * wet_R + 0.15 * wet_L)
    return out
