"""Acoustic & mastering verification + visual waveform/spectrogram QC."""

import json
import math
import os
import numpy as np
import soundfile as sf


def _db(x: float) -> float:
    return 20.0 * math.log10(max(float(x), 1e-12))


def analyze_master(wav_path: str, score_json_path: str = None, out_png: str = None) -> dict:
    """Analyze rendered master WAV for loudness proxy, peak, crest, phase correlation, 5-band PSD & tail silence."""
    data, sr = sf.read(wav_path, always_2d=True)
    if data.shape[1] == 1:
        data = np.repeat(data, 2, axis=1)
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
        with open(score_json_path, "r") as f:
            spec = json.load(f)
        title = spec.get("title", title)
        for seg in spec.get("segments", []):
            segments.append((seg["name"], float(seg["start_sec"]), float(seg["end_sec"])))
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
        s0, s1 = int(round(t0 * sr)), min(len(data), int(round(t1 * sr)))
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
        os.environ.setdefault("MPLCONFIGDIR", "/tmp/mpl")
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
        ax1.set_title(f"{title} — Acoustic & Mastering QC ({sr} Hz)", color="#fef3c7", fontsize=11.0, fontweight="bold")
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
