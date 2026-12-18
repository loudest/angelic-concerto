"""Acoustic & mastering verification + visual waveform/spectrogram QC."""

import atexit
import math
import os
import shutil
import tempfile
from typing import Any, Dict, List, Optional, Tuple
import numpy as np
import soundfile as sf

from .sfz_parser import MAX_SAMPLE_CHANNELS
from .validator import MAX_SCORE_TOTAL_SAMPLES, MAX_SCORE_TRACKS, load_json_bounded

_TEMP_MPL_DIR: Optional[str] = None


def _ensure_secure_mplconfigdir() -> None:
    """Create a private 0700 temp directory for Matplotlib config if MPLCONFIGDIR is unset."""
    global _TEMP_MPL_DIR
    if os.environ.get("MPLCONFIGDIR"):
        return
    if _TEMP_MPL_DIR is None:
        _TEMP_MPL_DIR = tempfile.mkdtemp(prefix="angelic_mpl_")
        atexit.register(lambda d=_TEMP_MPL_DIR: shutil.rmtree(d, ignore_errors=True))
    os.environ["MPLCONFIGDIR"] = _TEMP_MPL_DIR

SEPARATION_BANDS: List[Tuple[str, float, float]] = [
    ("low", 40.0, 250.0),
    ("low_mid", 250.0, 800.0),
    ("presence", 800.0, 3500.0),
    ("air", 3500.0, 12000.0),
]


def _db(x: float) -> float:
    return 20.0 * math.log10(max(float(x), 1e-12))


def analyze_master(wav_path: str, score_json_path: str = None, out_png: str = None) -> dict:
    """Analyze rendered master WAV for loudness proxy, peak, crest, phase correlation, 5-band PSD & tail silence."""
    info = sf.info(wav_path)
    if info.samplerate < 8000 or info.samplerate > 384000 or info.frames <= 0 or info.frames > MAX_SCORE_TOTAL_SAMPLES:
        raise ValueError(
            f"WAV file has invalid sample rate ({info.samplerate} Hz) or frame count ({info.frames}): {wav_path}"
        )
    if not (1 <= info.channels <= MAX_SAMPLE_CHANNELS):
        raise ValueError(f"WAV file channel count out of bounds ({info.channels}): {wav_path}")
    data, sr = sf.read(wav_path, frames=info.frames, always_2d=True)
    if sr <= 0 or len(data) == 0:
        raise ValueError(f"WAV file has invalid sample rate or zero frames: {wav_path}")
    if data.shape[1] == 1:
        data = np.repeat(data, 2, axis=1)
    elif data.shape[1] > 2:
        data = data[:, :2]
    dur = len(data) / float(sr)
    peak = float(np.max(np.abs(data)))
    rms = float(np.sqrt(np.mean(data ** 2)))
    n_clip = int(np.sum(np.abs(data) >= 0.999))
    has_nan = bool(np.isnan(data).any() or np.isinf(data).any())
    tail_n = min(len(data), int(0.2 * sr))
    tail_peak = _db(float(np.max(np.abs(data[-tail_n:]))))

    segments = []
    title = os.path.basename(wav_path)
    if score_json_path and os.path.isfile(score_json_path):
        spec = load_json_bounded(score_json_path)
        if isinstance(spec, dict):
            title = str(spec.get("title", title))
            for seg in spec.get("segments", []):
                if isinstance(seg, dict) and "start_sec" in seg and "end_sec" in seg:
                    t0_s, t1_s = float(seg["start_sec"]), float(seg["end_sec"])
                    if math.isfinite(t0_s) and math.isfinite(t1_s):
                        segments.append((str(seg.get("name", "Movement")), t0_s, t1_s))
    if not segments:
        segments = [("Full Master", 0.0, dur)]

    print(f"=== ANGELIC CONCERTO ACOUSTIC QC: {wav_path} ===")
    print(f"Duration   : {dur:.3f}s ({int(dur//60)}:{dur%60:06.3f}) | Samples: {len(data)} | SR: {sr} Hz")
    print(f"Peak       : {_db(peak):+.2f} dBFS | RMS: {_db(rms):+.2f} dBFS | Crest: {_db(peak)-_db(rms):.2f} dB")
    print(f"Clips>=0dB : {n_clip} | NaN/Inf: {has_nan} | Final 0.2s peak: {tail_peak:+.2f} dBFS\n")
    print(f"{'Movement':32s} | {'Time':11s} | {'Peak':7s} | {'RMS':7s} | {'Corr':6s} | {'Sub%':5s} {'Low%':5s} {'Mid%':5s} {'HiM%':5s} {'Air%':5s}")
    print("-" * 111)

    section_stats = []
    for name, t0, t1 in segments:
        s0 = max(0, min(len(data), int(round(t0 * sr))))
        s1 = max(s0, min(len(data), int(round(t1 * sr))))
        seg = data[s0:s1]
        if len(seg) < 64:
            continue
        p = _db(np.max(np.abs(seg)))
        r = _db(np.sqrt(np.mean(seg ** 2)))
        l, ri = seg[:, 0], seg[:, 1]
        corr = float(np.sum(l * ri) / (math.sqrt(float(np.sum(l * l) * np.sum(ri * ri))) + 1e-12))
        mono = 0.5 * (l + ri)
        nfft = min(1 << 16, 1 << int(math.floor(math.log2(len(mono)))))
        if len(mono) >= nfft and nfft >= 256:
            step = max(1, (len(mono) - nfft) // 7)
            psd = np.zeros(nfft // 2 + 1)
            win = np.hanning(nfft)
            cnt = 0
            for st in range(0, len(mono) - nfft + 1, step):
                psd += np.abs(np.fft.rfft(mono[st:st + nfft] * win)) ** 2
                cnt += 1
            psd /= max(1, cnt)
            freqs = np.fft.rfftfreq(nfft, 1.0 / sr)
        else:
            psd = np.abs(np.fft.rfft(mono * np.hanning(len(mono)))) ** 2
            freqs = np.fft.rfftfreq(len(mono), 1.0 / sr)
        tot = float(np.sum(psd)) + 1e-18
        bp = lambda f0, f1: 100.0 * float(np.sum(psd[(freqs >= f0) & (freqs < f1)])) / tot
        bands = {
            "sub": bp(20, 80), "low": bp(80, 300), "mid": bp(300, 2000),
            "himid": bp(2000, 8000), "air": bp(8000, 20000),
        }
        tstr = f"{int(t0//60)}:{t0%60:04.1f}-{int(t1//60)}:{t1%60:04.1f}"
        print(f"{name[:32]:32s} | {tstr:11s} | {p:+6.2f} | {r:+6.2f} | {corr:+5.2f} | {bands['sub']:4.1f}% {bands['low']:4.1f}% {bands['mid']:4.1f}% {bands['himid']:4.1f}% {bands['air']:4.1f}%")
        section_stats.append({"name": name, "t0": t0, "t1": t1, "peak_db": p, "rms_db": r, "corr": corr, "bands": bands})

    if out_png:
        _ensure_secure_mplconfigdir()
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt

        mono = 0.5 * (data[:, 0] + data[:, 1])
        n_bins = min(2800, max(200, len(mono) // 256))
        blk = max(1, len(mono) // n_bins)
        tr = mono[:n_bins * blk].reshape(n_bins, blk)
        peaks = np.max(np.abs(tr), axis=1)
        rmss = np.sqrt(np.mean(tr ** 2, axis=1))
        t_env = np.linspace(0, dur, n_bins)

        fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(15, 7), sharex=True, gridspec_kw={"height_ratios": [1, 1.3]})
        fig.patch.set_facecolor("#071a12")
        for ax in (ax1, ax2):
            ax.set_facecolor("#0c2419")
            ax.tick_params(colors="#d1fae5")
            for sp in ax.spines.values():
                sp.set_color("#15803d")

        ax1.fill_between(t_env, -peaks, peaks, color="#34d399", alpha=0.45, label="Peak")
        ax1.fill_between(t_env, -rmss, rmss, color="#fbbf24", alpha=0.84, label="RMS")
        ax1.set_ylim(-1.05, 1.05)
        ax1.set_ylabel("Amplitude", color="#ecfdf5")
        ax1.set_title(f"{title} - Acoustic & Mastering QC ({sr} Hz)", color="#fef3c7", fontsize=11.0, fontweight="bold")
        ax1.legend(loc="upper right", facecolor="#0f3324", edgecolor="#34d399", labelcolor="#ecfdf5")

        ax2.specgram(mono[::2], NFFT=min(2048, max(256, len(mono[::2]) // 4)), Fs=sr // 2, noverlap=128, cmap="viridis", vmin=-110, vmax=-18)
        ax2.set_ylim(0, 12000)
        ax2.set_ylabel("Frequency (Hz)", color="#ecfdf5")
        ax2.set_xlabel("Time (seconds)", color="#ecfdf5")

        for name, sec, _ in segments:
            ax1.axvline(sec, color="#fde68a", alpha=0.48, linestyle="--", linewidth=0.9)
            ax2.axvline(sec, color="#fde68a", alpha=0.35, linestyle="--", linewidth=0.9)
            ax1.text(sec + max(0.3, dur * 0.0025), 0.85, name[:20], color="#fef3c7", fontsize=7.5, fontweight="bold")

        os.makedirs(os.path.dirname(os.path.abspath(out_png)), exist_ok=True)
        plt.tight_layout()
        plt.savefig(out_png, dpi=140, facecolor=fig.get_facecolor())
        plt.close(fig)
        print(f"\nSaved visual QC: {out_png}")

    return {
        "duration_sec": dur,
        "samples": len(data),
        "sample_rate": sr,
        "peak_db": _db(peak),
        "rms_db": _db(rms),
        "crest_db": _db(peak) - _db(rms),
        "clips": n_clip,
        "has_nan": has_nan,
        "tail_peak_db": tail_peak,
        "sections": section_stats,
    }


def analyze_stem_separation(
    stem_dir: str,
    score_json_path: Optional[str] = None,
    active_threshold_db: float = -42.0,
    collision_threshold: float = 0.55,
) -> Dict[str, Any]:
    """
    Compute real audio-domain inter-stem spectral collision & separation metrics across rendered WAV stems:
      - Pairwise spectral energy overlap across 4 bands: Low (40-250 Hz), Low-Mid (250-800 Hz),
        Presence (800-3500 Hz), and Air (3.5-12 kHz)
      - Simultaneous active stem counts per 1-second window (overall & per frequency band)
      - Dynamic range & breathing contrast across intimate vs climax movements
      - Ranked list of flagged high-collision stem pairs
    """
    if not os.path.isdir(stem_dir):
        raise FileNotFoundError(f"Stem directory not found: {stem_dir}")

    wav_files = sorted(
        f for f in os.listdir(stem_dir)
        if f.lower().endswith(".wav")
        and not f.startswith(".")
        and not os.path.islink(os.path.join(stem_dir, f))
        and os.path.isfile(os.path.join(stem_dir, f))
    )
    if not wav_files:
        return {
            "stem_dir": stem_dir,
            "stem_count": 0,
            "duration_sec": 0.0,
            "sample_rate": 0,
            "bands_hz": {name: [lo, hi] for name, lo, hi in SEPARATION_BANDS},
            "active_stems_per_sec": {"mean": 0.0, "median": 0.0, "p90": 0.0, "max": 0, "max_at_sec": 0.0},
            "dynamic_contrast": {
                "overall_rms_range_db": 0.0,
                "intimate_rms_db": -120.0,
                "climax_rms_db": -120.0,
                "breathing_contrast_db": 0.0,
                "quiet_window_ratio": 0.0,
                "movements": [],
            },
            "band_crowding": {name: {"mean_active": 0.0, "max_active": 0} for name, _, _ in SEPARATION_BANDS},
            "pairwise_summary": {
                "total_pairs": 0,
                "mean_collision_score": 0.0,
                "max_collision_score": 0.0,
                "high_collision_count": 0,
                "collision_threshold": float(collision_threshold),
            },
            "high_collision_pairs": [],
            "top_pairs": [],
            "stems": [],
        }

    if len(wav_files) > MAX_SCORE_TRACKS:
        raise ValueError(f"Stem directory contains too many WAV files ({len(wav_files)} > {MAX_SCORE_TRACKS}).")

    # Inspect metadata first so all stems align on a common 1-second grid without holding raw audio in RAM.
    max_frames = 0
    sr = 48000
    for idx, fname in enumerate(wav_files):
        info = sf.info(os.path.join(stem_dir, fname))
        if not (8000 <= int(info.samplerate) <= 384000):
            raise ValueError(f"Stem '{fname}' has invalid sample rate: {info.samplerate}")
        if info.frames < 0 or info.frames > MAX_SCORE_TOTAL_SAMPLES:
            raise ValueError(f"Stem '{fname}' frame count out of bounds: {info.frames}")
        if not (1 <= info.channels <= MAX_SAMPLE_CHANNELS):
            raise ValueError(f"Stem '{fname}' channel count out of bounds: {info.channels}")
        if idx == 0:
            sr = int(info.samplerate)
        max_frames = max(max_frames, int(info.frames))

    win_frames = min(max_frames, sr) if max_frames > 0 else sr
    win_sec = win_frames / float(sr)
    n_windows = max(1, int(math.ceil(max_frames / float(win_frames))))
    dur_sec = max_frames / float(sr)

    nfft = min(4096, 1 << int(math.floor(math.log2(max(64, win_frames)))))
    hop = max(32, nfft // 2)
    hann = np.hanning(nfft).astype(np.float32)
    win_norm = float(np.sum(hann ** 2)) + 1e-18
    freqs = np.fft.rfftfreq(nfft, 1.0 / float(sr))
    band_masks = [(freqs >= lo) & (freqs < hi) for _, lo, hi in SEPARATION_BANDS]
    band_names = [name for name, _, _ in SEPARATION_BANDS]

    n_stems = len(wav_files)
    band_energy = np.zeros((n_stems, n_windows, len(SEPARATION_BANDS)), dtype=np.float64)
    win_power = np.zeros((n_stems, n_windows), dtype=np.float64)
    active_mat = np.zeros((n_stems, n_windows), dtype=bool)
    stem_summaries: List[Dict[str, Any]] = []

    for s_idx, fname in enumerate(wav_files):
        data, file_sr = sf.read(os.path.join(stem_dir, fname), dtype="float32", always_2d=True)
        if data.shape[1] == 1:
            data = np.repeat(data, 2, axis=1)

        peak = float(np.max(np.abs(data))) if len(data) else 0.0
        rms = float(np.sqrt(np.mean(data ** 2))) if len(data) else 0.0
        rms_l = float(np.sqrt(np.mean(data[:, 0] ** 2))) if len(data) else 0.0
        rms_r = float(np.sqrt(np.mean(data[:, 1] ** 2))) if len(data) else 0.0
        pan_est = (rms_r - rms_l) / (rms_r + rms_l + 1e-12)

        mono = 0.5 * (data[:, 0] + data[:, 1])
        n_samp = len(mono)

        for w in range(n_windows):
            start = w * win_frames
            if start >= n_samp:
                break
            seg = mono[start:min(n_samp, start + win_frames)]
            if len(seg) == 0:
                continue
            pwr = float(np.mean(seg.astype(np.float64) ** 2))
            win_power[s_idx, w] = pwr
            w_rms_db = 10.0 * math.log10(max(pwr, 1e-24))
            if w_rms_db > active_threshold_db:
                active_mat[s_idx, w] = True

            if len(seg) < nfft:
                padded = np.zeros(nfft, dtype=np.float32)
                padded[:len(seg)] = seg
                frames = padded[None, :]
            else:
                n_fr = 1 + (len(seg) - nfft) // hop
                strides = (seg.strides[0] * hop, seg.strides[0])
                frames = np.lib.stride_tricks.as_strided(seg, shape=(n_fr, nfft), strides=strides)

            spec_pow = np.abs(np.fft.rfft(frames * hann[None, :], axis=-1)) ** 2
            # Parseval-calibrated mean power per frequency bin across the window
            mean_psd = np.mean(spec_pow, axis=0) / (win_norm * float(nfft) * 0.5)
            for b_idx, mask in enumerate(band_masks):
                band_energy[s_idx, w, b_idx] = float(np.sum(mean_psd[mask]))

        tot_b = np.sum(band_energy[s_idx], axis=0)
        tot_b_sum = float(np.sum(tot_b)) + 1e-24
        band_pct = {band_names[b]: round(100.0 * float(tot_b[b]) / tot_b_sum, 2) for b in range(len(band_names))}
        dom_band = band_names[int(np.argmax(tot_b))] if tot_b_sum > 1e-20 else "none"
        act_sec = int(np.sum(active_mat[s_idx])) * win_sec

        stem_summaries.append({
            "filename": fname,
            "peak_db": round(_db(peak), 2),
            "rms_db": round(_db(rms), 2),
            "active_sec": round(act_sec, 2),
            "active_ratio": round(float(np.mean(active_mat[s_idx])), 4),
            "pan_est": round(pan_est, 3),
            "dominant_band": dom_band,
            "band_pct": band_pct,
        })

    # Simultaneous active stem count per window (overall & per frequency band)
    active_per_win = np.sum(active_mat, axis=0)
    max_active = int(np.max(active_per_win)) if n_windows > 0 else 0
    max_active_sec = round(int(np.argmax(active_per_win)) * win_sec, 2) if n_windows > 0 else 0.0

    band_active_thresh_pow = 10.0 ** ((active_threshold_db - 6.0) / 10.0)
    band_crowding: Dict[str, Dict[str, Any]] = {}
    for b_idx, bname in enumerate(band_names):
        b_act = np.sum(band_energy[:, :, b_idx] > band_active_thresh_pow, axis=0)
        band_crowding[bname] = {
            "mean_active": round(float(np.mean(b_act)), 2),
            "max_active": int(np.max(b_act)) if len(b_act) else 0,
        }

    # Dynamic range & breathing contrast across movements (or global time windows)
    mix_pwr_per_win = np.sum(win_power, axis=0)
    mix_rms_per_win = np.array([10.0 * math.log10(max(float(p), 1e-24)) for p in mix_pwr_per_win], dtype=np.float64)
    active_mix_mask = mix_rms_per_win > -65.0
    if np.any(active_mix_mask):
        act_vals = mix_rms_per_win[active_mix_mask]
        overall_rms_range_db = float(np.percentile(act_vals, 95) - np.percentile(act_vals, 10))
        quiet_thresh = max(1, int(round(0.35 * max(1, max_active))))
        quiet_window_ratio = float(np.mean(active_per_win[active_mix_mask] <= quiet_thresh))
    else:
        overall_rms_range_db = 0.0
        quiet_window_ratio = 1.0

    segments: List[Tuple[str, float, float]] = []
    if score_json_path and os.path.isfile(score_json_path):
        spec = load_json_bounded(score_json_path)
        cur_t = 0.0
        for seg in (spec.get("segments", []) if isinstance(spec, dict) else []):
            if isinstance(seg, dict) and "start_sec" in seg and "end_sec" in seg:
                segments.append((str(seg.get("name", "Movement")), float(seg["start_sec"]), float(seg["end_sec"])))
            elif isinstance(seg, (list, tuple)) and len(seg) >= 4:
                seg_dur = float(seg[2]) * 4.0 * 60.0 / max(1.0, float(seg[3]))
                segments.append((str(seg[0]), cur_t, cur_t + seg_dur))
                cur_t += seg_dur

    movement_stats: List[Dict[str, Any]] = []
    if segments:
        for name, t0, t1 in segments:
            w0 = max(0, int(math.floor(t0 / win_sec)))
            w1 = min(n_windows, max(w0 + 1, int(math.ceil(t1 / win_sec))))
            seg_act = active_per_win[w0:w1]
            seg_pwr = mix_pwr_per_win[w0:w1]
            seg_rms_db = 10.0 * math.log10(max(float(np.mean(seg_pwr)), 1e-24)) if len(seg_pwr) else -120.0
            seg_be = np.sum(band_energy[:, w0:w1, :], axis=(0, 1))
            seg_be_tot = float(np.sum(seg_be)) + 1e-24
            movement_stats.append({
                "name": name,
                "start_sec": round(t0, 3),
                "end_sec": round(t1, 3),
                "mean_active_stems": round(float(np.mean(seg_act)), 2) if len(seg_act) else 0.0,
                "max_active_stems": int(np.max(seg_act)) if len(seg_act) else 0,
                "mix_rms_db": round(seg_rms_db, 2),
                "band_pct": {band_names[b]: round(100.0 * float(seg_be[b]) / seg_be_tot, 2) for b in range(len(band_names))},
            })
        non_silent_mvt_rms = [m["mix_rms_db"] for m in movement_stats if m["mix_rms_db"] > -65.0]
        if non_silent_mvt_rms:
            intimate_rms_db = float(min(non_silent_mvt_rms))
            climax_rms_db = float(max(non_silent_mvt_rms))
        else:
            intimate_rms_db = -120.0
            climax_rms_db = -120.0
    else:
        if np.any(active_mix_mask):
            intimate_rms_db = float(np.percentile(mix_rms_per_win[active_mix_mask], 15))
            climax_rms_db = float(np.percentile(mix_rms_per_win[active_mix_mask], 95))
        else:
            intimate_rms_db = -120.0
            climax_rms_db = -120.0

    breathing_contrast_db = max(0.0, climax_rms_db - intimate_rms_db)

    # Pairwise 4-band spectral collision metrics across all stem pairs
    amp_mat = np.sqrt(np.maximum(band_energy, 0.0))
    total_stem_e = np.sum(band_energy, axis=(1, 2))
    active_counts_per_stem = np.sum(active_mat, axis=1)
    min_co_windows = 1 if n_windows <= 10 else 3

    all_pairs: List[Dict[str, Any]] = []
    for i in range(n_stems):
        for j in range(i + 1, n_stems):
            co_mask = active_mat[i] & active_mat[j]
            co_wins = int(np.sum(co_mask))
            denom_global = float(total_stem_e[i] + total_stem_e[j]) + 1e-24
            global_overlap = float(2.0 * np.sum(amp_mat[i] * amp_mat[j]) / denom_global)

            if co_wins > 0:
                co_ei = band_energy[i, co_mask, :]
                co_ej = band_energy[j, co_mask, :]
                co_ai = amp_mat[i, co_mask, :]
                co_aj = amp_mat[j, co_mask, :]
                co_denom = float(np.sum(co_ei) + np.sum(co_ej)) + 1e-24
                cov = co_wins / float(max(1, min(int(active_counts_per_stem[i]), int(active_counts_per_stem[j]))))
                cov_w = math.sqrt(min(1.0, cov))
                band_contribs = [
                    float(2.0 * np.sum(co_ai[:, b] * co_aj[:, b]) / co_denom) * cov_w
                    for b in range(len(band_names))
                ]
                collision_score = float(sum(band_contribs))
                dom_b_idx = int(np.argmax(band_contribs))
                dom_band = band_names[dom_b_idx] if collision_score > 1e-6 else "none"
            else:
                band_contribs = [0.0] * len(band_names)
                collision_score = 0.0
                dom_band = "none"

            pan_sep = abs(float(stem_summaries[i]["pan_est"]) - float(stem_summaries[j]["pan_est"]))
            all_pairs.append({
                "stem_a": wav_files[i],
                "stem_b": wav_files[j],
                "collision_score": round(collision_score, 4),
                "global_overlap": round(global_overlap, 4),
                "dominant_band": dom_band,
                "band_overlaps": {band_names[b]: round(band_contribs[b], 4) for b in range(len(band_names))},
                "co_active_sec": round(co_wins * win_sec, 2),
                "pan_separation": round(pan_sep, 3),
                "_co_wins": co_wins,
            })

    all_pairs.sort(key=lambda x: x["collision_score"], reverse=True)
    high_collision_pairs = [
        {k: v for k, v in p.items() if k != "_co_wins"}
        for p in all_pairs
        if p["collision_score"] >= collision_threshold and p["_co_wins"] >= min_co_windows
    ]
    top_pairs = [{k: v for k, v in p.items() if k != "_co_wins"} for p in all_pairs[:15]]
    scores = [p["collision_score"] for p in all_pairs]

    report: Dict[str, Any] = {
        "stem_dir": stem_dir,
        "stem_count": n_stems,
        "duration_sec": round(dur_sec, 3),
        "sample_rate": sr,
        "bands_hz": {name: [lo, hi] for name, lo, hi in SEPARATION_BANDS},
        "active_stems_per_sec": {
            "mean": round(float(np.mean(active_per_win)), 2),
            "median": round(float(np.median(active_per_win)), 2),
            "p90": round(float(np.percentile(active_per_win, 90)), 2),
            "max": max_active,
            "max_at_sec": max_active_sec,
        },
        "dynamic_contrast": {
            "overall_rms_range_db": round(overall_rms_range_db, 2),
            "intimate_rms_db": round(intimate_rms_db, 2),
            "climax_rms_db": round(climax_rms_db, 2),
            "breathing_contrast_db": round(breathing_contrast_db, 2),
            "quiet_window_ratio": round(quiet_window_ratio, 4),
            "movements": movement_stats,
        },
        "band_crowding": band_crowding,
        "pairwise_summary": {
            "total_pairs": len(all_pairs),
            "mean_collision_score": round(float(np.mean(scores)), 4) if scores else 0.0,
            "max_collision_score": round(float(max(scores)), 4) if scores else 0.0,
            "high_collision_count": len(high_collision_pairs),
            "collision_threshold": float(collision_threshold),
        },
        "high_collision_pairs": high_collision_pairs,
        "top_pairs": top_pairs,
        "stems": stem_summaries,
    }

    print(f"=== INTER-STEM SPECTRAL SEPARATION QC: {stem_dir} ({n_stems} stems, {dur_sec:.2f}s) ===")
    print(
        f"Active stems/sec : mean={report['active_stems_per_sec']['mean']:.2f} | "
        f"p90={report['active_stems_per_sec']['p90']:.1f} | "
        f"max={max_active} (@ {max_active_sec:.1f}s)"
    )
    print(
        f"Dynamic contrast : breathing={breathing_contrast_db:.2f} dB "
        f"(intimate={intimate_rms_db:+.1f} dB -> climax={climax_rms_db:+.1f} dB) | "
        f"p95-p10={overall_rms_range_db:.2f} dB"
    )
    print(
        f"Band crowding    : "
        + " | ".join(
            f"{b}={band_crowding[b]['mean_active']:.1f} avg / {band_crowding[b]['max_active']} max"
            for b in band_names
        )
    )
    print(
        f"Pairwise overlap : mean={report['pairwise_summary']['mean_collision_score']:.3f} | "
        f"max={report['pairwise_summary']['max_collision_score']:.3f} | "
        f"flagged(>={collision_threshold:.2f})={len(high_collision_pairs)}/{len(all_pairs)}"
    )
    if high_collision_pairs:
        print("Top flagged stem collisions:")
        for p in high_collision_pairs[:8]:
            print(
                f"  - {p['stem_a']} <-> {p['stem_b']} | score={p['collision_score']:.3f} "
                f"| dom={p['dominant_band']} | co={p['co_active_sec']:.1f}s | pan_sep={p['pan_separation']:.2f}"
            )
    return report
