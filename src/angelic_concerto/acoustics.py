"""Physical 5-Tier Suntory Hall / Concert Stage 3D Stereo Early-Reflection Impulse Response engine."""

import math
from typing import Dict, Optional, Tuple

import numpy as np
from scipy.signal import butter, fftconvolve, sosfilt

# Stage-depth Early Reflections + tight depth-localization body.
# SoundCraft's unified `Suntory Grand Hall Verb` supplies the cohesive shared concert hall tail,
# so per-stem stage IRs stay crisp, high-passed (185-260 Hz), and free of double-reverb wash.
DEFAULT_TIERS: Dict[str, Dict[str, float]] = {
    "stage_spotlight": {
        "rt60": 0.36, "wet": 0.065, "pre_ms": 3.2,
        "lp_hz": 9000.0, "hp_hz": 185.0, "er_bias": -0.12, "er_ratio": 0.74, "seed": 505,
    },
    "front_strings": {
        "rt60": 0.48, "wet": 0.095, "pre_ms": 6.5,
        "lp_hz": 7800.0, "hp_hz": 200.0, "er_bias": -0.06, "er_ratio": 0.68, "seed": 101,
    },
    "mid_winds_keys": {
        "rt60": 0.64, "wet": 0.125, "pre_ms": 11.5,
        "lp_hz": 6800.0, "hp_hz": 220.0, "er_bias": 0.04, "er_ratio": 0.60, "seed": 202,
    },
    "rear_brass_perc": {
        "rt60": 0.84, "wet": 0.155, "pre_ms": 17.5,
        "lp_hz": 5600.0, "hp_hz": 240.0, "er_bias": 0.09, "er_ratio": 0.54, "seed": 303,
    },
    "cathedral_loft": {
        "rt60": 1.05, "wet": 0.180, "pre_ms": 23.5,
        "lp_hz": 4800.0, "hp_hz": 260.0, "er_bias": 0.00, "er_ratio": 0.48, "seed": 404,
    },
}

# Unit-energy IR reference calibration: nominal wet*1.45 spans -20.5..-11.7 dB
# (-21.9..-13.1 dB effective wet-to-dry after 0.84/0.16 stereo cross-feed) regardless of SR or RT60.
_IR_ENERGY_CALIBRATION = 1.45


def build_concert_hall_irs(
    sr: int = 48000,
    tiers: Optional[Dict[str, Dict[str, float]]] = None,
) -> Dict[str, Tuple[np.ndarray, float]]:
    """
    Synthesize deterministic 48 kHz stereo Concert Stage Early-Reflection IRs for 5 seating depths:
      - stage_spotlight : Row-1 Concert Grand Piano / soloists (crisp wood-floor & canopy ERs)
      - front_strings   : Close Decca Tree string orchestra (preserves bow rosin & transient bite)
      - mid_winds_keys  : Mid-stage woodwinds, harp, marimba, vibraphone, celesta
      - rear_brass_perc : Deep symphonic risers for Wagnerian brass & percussion
      - cathedral_loft  : Elevated rear loft for 80-voice choir & cathedral pipe organ

    Returns a dict mapping each tier name to ``(ir_stereo_float32, wet_gain)``.
    """
    if not (8000 <= int(sr) <= 384000):
        raise ValueError(f"Invalid sample rate for concert hall IRs: {sr}")
    tiers = tiers or DEFAULT_TIERS
    irs: Dict[str, Tuple[np.ndarray, float]] = {}

    for name, cfg in tiers.items():
        rng = np.random.default_rng(int(cfg.get("seed", 101)))
        raw_rt60 = float(cfg["rt60"])
        raw_pre = float(cfg["pre_ms"])
        if not math.isfinite(raw_rt60) or not math.isfinite(raw_pre):
            raise ValueError(f"Non-finite acoustics parameter in tier '{name}'.")
        rt60 = max(0.15, min(10.0, raw_rt60))
        pre = max(1.0, min(200.0, raw_pre))
        hp_hz = max(40.0, min(float(cfg.get("hp_hz", 200.0)), sr * 0.4))
        lp_hz = max(hp_hz + 200.0, min(float(cfg.get("lp_hz", 7000.0)), sr * 0.45))
        er_bias = max(-0.4, min(0.4, float(cfg.get("er_bias", 0.0))))
        er_ratio = max(0.25, min(0.90, float(cfg.get("er_ratio", 0.62))))

        ir_len = int((rt60 + 0.14) * sr)
        er_ir = np.zeros((ir_len, 2), dtype=np.float32)

        # Stereo-angled early reflection cluster (floor, canopy, asymmetric left/right walls, rear shell).
        # Separate L/R arrival delays (ITD 0.4-2.4 ms) + asymmetric ILD avoid mono comb filtering.
        er_taps = [
            # (ms_L, ms_R, gain_L, gain_R)
            (pre + 0.0,  pre + 0.7,  0.52, 0.44),
            (pre + 3.6,  pre + 2.4,  0.34, 0.46),
            (pre + 7.2,  pre + 9.1,  0.32, 0.28),
            (pre + 12.6, pre + 10.8, 0.24, 0.31),
            (pre + 17.5, pre + 19.6, 0.23, 0.19),
            (pre + 24.4, pre + 22.1, 0.16, 0.20),
            (pre + 31.8, pre + 34.0, 0.14, 0.12),
            (pre + 40.5, pre + 38.2, 0.10, 0.11),
        ]
        left_scale = 1.0 - er_bias * 0.35
        right_scale = 1.0 + er_bias * 0.35
        for ms_l, ms_r, g_l, g_r in er_taps:
            idx_l = int(round(ms_l * 0.001 * sr))
            idx_r = int(round(ms_r * 0.001 * sr))
            if 0 <= idx_l < ir_len:
                er_ir[idx_l, 0] += float(g_l * left_scale)
            if 0 <= idx_r < ir_len:
                er_ir[idx_r, 1] += float(g_r * right_scale)

        er_norm = math.sqrt(0.5 * float(np.sum(er_ir ** 2)) + 1e-12)
        er_ir /= er_norm

        # Tight depth-localization diffuse body (warmer than early reflections, zero mud).
        tail_ir = np.zeros((ir_len, 2), dtype=np.float32)
        t_start = min(ir_len - 1, int(round((pre + 18.0) * 0.001 * sr)))
        tail_n = ir_len - t_start
        if tail_n > 32:
            t = np.arange(tail_n, dtype=np.float32) / float(sr)
            tau = rt60 / 6.907755
            env = np.exp(-t / tau) * (1.0 - np.exp(-t / 0.018))
            fade_n = min(tail_n, int(0.06 * sr))
            if fade_n > 1:
                env[-fade_n:] *= np.linspace(1.0, 0.0, fade_n, dtype=np.float32)

            # Balanced coherent hall body + gentle stereo decorrelation (preserves phase correlation)
            n_common = rng.standard_normal(tail_n).astype(np.float32) * env
            n_l = rng.standard_normal(tail_n).astype(np.float32) * env
            n_r = rng.standard_normal(tail_n).astype(np.float32) * env
            tail_ir[t_start:, 0] = 0.50 * n_common + 0.50 * n_l
            tail_ir[t_start:, 1] = 0.50 * n_common + 0.50 * n_r

            # Gentle air-absorption roll-off on the diffuse stage body
            tail_lp = max(hp_hz + 150.0, lp_hz * 0.78)
            sos_tail_lp = butter(2, tail_lp, btype="lowpass", fs=sr, output="sos")
            tail_ir[:, 0] = sosfilt(sos_tail_lp, tail_ir[:, 0])
            tail_ir[:, 1] = sosfilt(sos_tail_lp, tail_ir[:, 1])

            tail_norm = math.sqrt(0.5 * float(np.sum(tail_ir ** 2)) + 1e-12)
            tail_ir /= tail_norm

        ir = (math.sqrt(er_ratio) * er_ir + math.sqrt(1.0 - er_ratio) * tail_ir).astype(np.float32)

        # Clean 3rd-order high-pass (185-260 Hz) keeps bass & low-mids completely dry and focused.
        sos_hp = butter(3, hp_hz, btype="highpass", fs=sr, output="sos")
        sos_lp = butter(2, lp_hz, btype="lowpass", fs=sr, output="sos")
        ir[:, 0] = sosfilt(sos_lp, sosfilt(sos_hp, ir[:, 0]))
        ir[:, 1] = sosfilt(sos_lp, sosfilt(sos_hp, ir[:, 1]))

        # True L2-energy normalization so wet_to_dry stays exact across all RT60 lengths & sample rates
        l2_energy = math.sqrt(0.5 * float(np.sum(ir ** 2)) + 1e-12)
        ir = (ir / l2_energy * _IR_ENERGY_CALIBRATION).astype(np.float32)

        irs[name] = (ir, float(cfg["wet"]))
    return irs


def apply_hall_convolution(
    stereo_buf: np.ndarray,
    tier: str,
    hall_irs: Dict[str, Tuple[np.ndarray, float]],
    wet_scale: float = 1.0,
    pan: float = 0.0,
) -> np.ndarray:
    """Convolve a stereo track buffer with its physical stage-depth early-reflection IR."""
    if tier not in hall_irs:
        return stereo_buf
    ir, wet = hall_irs[tier]
    if not math.isfinite(float(wet_scale)) or not math.isfinite(float(pan)):
        raise ValueError("Hall convolution wet_scale and pan must be finite.")
    wet_eff = max(0.0, min(10.0, float(wet) * float(wet_scale)))
    if wet_eff <= 1e-6:
        return stereo_buf

    n = stereo_buf.shape[0]
    wet_l = fftconvolve(stereo_buf[:, 0], ir[:, 0], mode="full")[:n]
    wet_r = fftconvolve(stereo_buf[:, 1], ir[:, 1], mode="full")[:n]

    # Subtle stereo-angled reflection imaging: off-center sources excite opposite-wall ERs smoothly
    p = max(-1.0, min(1.0, float(pan)))
    cross_l = 0.16 + 0.04 * max(0.0, p)
    cross_r = 0.16 + 0.04 * max(0.0, -p)
    direct_l = 1.0 - cross_l
    direct_r = 1.0 - cross_r

    out = stereo_buf.copy()
    out[:, 0] = stereo_buf[:, 0] + wet_eff * (direct_l * wet_l + cross_l * wet_r)
    out[:, 1] = stereo_buf[:, 1] + wet_eff * (direct_r * wet_r + cross_r * wet_l)
    return out
