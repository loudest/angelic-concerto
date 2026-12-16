// engine/orchestra_engine.cpp
// Angelic Concerto — Native C++17 Multi-Desk Symphonic SFZ DSP Engine (48 kHz Stereo Float32)
//
// Features:
//   - Catmull-Rom 4-point cubic resampling (zero-aliasing pitch shifting & 44.1k -> 48k conversion)
//   - Equal-power Hann crossfade looping (honors SFZ loop points, WAV RIFF smpl chunks, & auto-sustain)
//   - Full SFZ velocity & live CC1 dynamics crossfading (xfin/xfout lovel & locc1) + round-robin cycling
//   - Deterministic anti-machine-gun per-note micro-variation (velocity-coupled attack bloom,
//     per-note brightness/cutoff variance, bow/breath transient realism, & multi-desk phase decorrelation)
//   - Dynamic 1-pole / 2-pole acoustic brightness filter modulated by CC1, CC11, velocity & keytrack
//   - Organic delayed vibrato LFO bloom per acoustic player desk
//   - Stereo-width-preserving concert stage balance panning

#include <cmath>
#include <cstdint>
#include <algorithm>

static constexpr double PI = 3.14159265358979323846;

extern "C" {

struct SampleBuf {
    const float* data;   // interleaved stereo [L0, R0, L1, R1, ...]
    int32_t num_frames;
    int32_t sample_rate;
    int32_t smpl_loop_start;
    int32_t smpl_loop_end;
};

struct RegionDesc {
    int32_t sample_idx;
    int32_t lokey;
    int32_t hikey;
    int32_t pitch_keycenter;
    int32_t lovel;
    int32_t hivel;
    int32_t seq_pos;          // 1-based; 0 = ignore
    int32_t seq_len;          // 0 or 1 = ignore

    float xfin_lovel;         // -1 if unused
    float xfin_hivel;
    float xfout_lovel;        // -1 if unused
    float xfout_hivel;

    float xfin_locc1;         // -1 if unused
    float xfin_hicc1;
    float xfout_locc1;        // -1 if unused
    float xfout_hicc1;

    float tune_cents;
    float transpose;
    float volume_db;          // base SFZ volume + group_volume
    float gain_cc1_db;        // dB added as CC1 goes 0 -> 1
    float amp_veltrack;       // 0..100
    float pan;                // -1..+1
    int32_t offset;           // sample start offset

    float ampeg_attack;
    float ampeg_vel2attack;
    float ampeg_hold;
    float ampeg_decay;
    float ampeg_sustain;      // 0..1
    float ampeg_release;

    int32_t loop_mode;        // 0=no_loop, 1=one_shot, 2=loop_continuous, 3=auto_sustain_loop
    int32_t loop_start;       // -1 if not set in SFZ
    int32_t loop_end;         // -1 if not set in SFZ

    float cutoff_hz;          // <= 0 means no explicit SFZ filter (engine applies natural acoustic micro-tone)
    float cutoff_cc1_hz;      // additional Hz at CC1=127
    float fil_veltrack_hz;    // additional Hz at Vel=127
    int32_t fil_keycenter;
    float fil_keytrack;       // cents per key (100 = tracks pitch)
    int32_t fil_poles;        // 1 or 2
};

struct VoiceEvent {
    int32_t start_frame;
    int32_t release_frame;
    int32_t midi_note;
    int32_t velocity;
    float desk_detune_cents;
    float desk_pan;           // -1..+1
    float desk_gain;          // linear gain multiplier
    float vib_rate_hz;
    float vib_depth_cents;
    float vib_delay_sec;
    float vib_phase0;
    int32_t rr_index;         // 0-based round-robin counter
};

static inline float clampf(float v, float lo, float hi) {
    return v < lo ? lo : (v > hi ? hi : v);
}

static inline uint32_t hash_u32(uint32_t x) {
    x += 0x9e3779b9u;
    x = (x ^ (x >> 16)) * 0x85ebca6bu;
    x = (x ^ (x >> 13)) * 0xc2b2ae35u;
    return x ^ (x >> 16);
}

// Deterministic thread-safe float in [-1.0f, +1.0f]
static inline float hash_signed(uint32_t seed) {
    uint32_t h = hash_u32(seed);
    return (static_cast<float>(h & 0x00FFFFFFu) * (1.0f / 8388607.5f)) - 1.0f;
}

// Deterministic thread-safe float in [0.0f, 1.0f]
static inline float hash_unit(uint32_t seed) {
    uint32_t h = hash_u32(seed);
    return static_cast<float>(h & 0x00FFFFFFu) * (1.0f / 16777215.0f);
}

static inline float flush_denormal(float x) {
    return (std::fabs(x) < 1e-20f) ? 0.0f : x;
}

static inline void sample_cubic(const float* data, int32_t n, double pos, float& outL, float& outR) {
    int32_t i1 = static_cast<int32_t>(std::floor(pos));
    float frac = static_cast<float>(pos - static_cast<double>(i1));
    int32_t i0 = std::max(0, std::min(n - 1, i1 - 1));
    int32_t ia = std::max(0, std::min(n - 1, i1));
    int32_t i2 = std::max(0, std::min(n - 1, i1 + 1));
    int32_t i3 = std::max(0, std::min(n - 1, i1 + 2));

    float y0L = data[i0 * 2],     y0R = data[i0 * 2 + 1];
    float y1L = data[ia * 2],     y1R = data[ia * 2 + 1];
    float y2L = data[i2 * 2],     y2R = data[i2 * 2 + 1];
    float y3L = data[i3 * 2],     y3R = data[i3 * 2 + 1];

    float a0L = -0.5f * y0L + 1.5f * y1L - 1.5f * y2L + 0.5f * y3L;
    float a1L = y0L - 2.5f * y1L + 2.0f * y2L - 0.5f * y3L;
    float a2L = -0.5f * y0L + 0.5f * y2L;
    outL = ((a0L * frac + a1L) * frac + a2L) * frac + y1L;

    float a0R = -0.5f * y0R + 1.5f * y1R - 1.5f * y2R + 0.5f * y3R;
    float a1R = y0R - 2.5f * y1R + 2.0f * y2R - 0.5f * y3R;
    float a2R = -0.5f * y0R + 0.5f * y2R;
    outR = ((a0R * frac + a1R) * frac + a2R) * frac + y1R;
}

static inline float calc_xf(float val, float in_lo, float in_hi, float out_lo, float out_hi) {
    float g = 1.0f;
    if (in_lo >= 0.0f && in_hi > in_lo) {
        if (val <= in_lo) return 0.0f;
        if (val < in_hi) g *= (val - in_lo) / (in_hi - in_lo);
    }
    if (out_lo >= 0.0f && out_hi > out_lo) {
        if (val >= out_hi) return 0.0f;
        if (val > out_lo) g *= (out_hi - val) / (out_hi - out_lo);
    }
    return g;
}

void render_sfz_track(
    const SampleBuf* samples,
    int32_t num_samples,
    const RegionDesc* regions,
    int32_t num_regions,
    const VoiceEvent* events,
    int32_t num_events,
    const float* cc1_blocks,    // 0..127, 1 entry per 64 frames
    const float* cc11_blocks,   // 0..127, 1 entry per 64 frames
    int32_t num_blocks,
    float* out_stereo,          // interleaved stereo float32 [total_frames * 2], zeroed by caller
    int32_t total_frames,
    int32_t out_sr
) {
    if (!samples || !regions || !events || !out_stereo || num_samples <= 0 || num_regions <= 0 ||
        num_events <= 0 || total_frames <= 0 || out_sr <= 0) {
        return;
    }

    const double inv_out_sr = 1.0 / static_cast<double>(out_sr);
    const float inv_out_sr_f = static_cast<float>(inv_out_sr);
    const bool has_cc1 = (cc1_blocks != nullptr && num_blocks > 0);
    const bool has_cc11 = (cc11_blocks != nullptr && num_blocks > 0);

    for (int32_t ei = 0; ei < num_events; ++ei) {
        const VoiceEvent& ev = events[ei];
        if (ev.start_frame >= total_frames || ev.start_frame < 0) continue;
        float vel_norm = clampf(static_cast<float>(ev.velocity) / 127.0f, 0.01f, 1.0f);
        float softness = (1.0f - vel_norm) * (1.0f - vel_norm);

        // Deterministic per-note micro-variation shared across velocity/rank layers of the same voice
        uint32_t vseed = hash_u32(
            static_cast<uint32_t>(ei) * 73856093u
            ^ static_cast<uint32_t>(ev.start_frame) * 19349663u
            ^ static_cast<uint32_t>(ev.midi_note + 17) * 83492791u
            ^ static_cast<uint32_t>(ev.rr_index + 3) * 2654435761u
        );
        float u_atk   = hash_signed(vseed ^ 0x11u);
        float u_flt   = hash_signed(vseed ^ 0x22u);
        float u_gain  = hash_signed(vseed ^ 0x33u);
        float u_pitch = hash_signed(vseed ^ 0x44u);
        float u_off   = hash_unit(vseed ^ 0x55u);
        float u_scoop = hash_signed(vseed ^ 0x66u);

        bool is_multi_desk = (ev.desk_gain < 0.95f);

        for (int32_t ri = 0; ri < num_regions; ++ri) {
            const RegionDesc& reg = regions[ri];
            if (ev.midi_note < reg.lokey || ev.midi_note > reg.hikey) continue;
            if (ev.velocity < reg.lovel || ev.velocity > reg.hivel) continue;
            if (reg.seq_len > 1 && reg.seq_pos > 0) {
                int32_t rr_mod = ev.rr_index % reg.seq_len;
                if (rr_mod < 0) rr_mod += reg.seq_len;
                if (rr_mod + 1 != reg.seq_pos) continue;
            }
            if (reg.sample_idx < 0 || reg.sample_idx >= num_samples) continue;
            const SampleBuf& sb = samples[reg.sample_idx];
            if (sb.num_frames < 16 || sb.data == nullptr || sb.sample_rate <= 0) continue;

            float vel_xf = calc_xf(static_cast<float>(ev.velocity),
                                   reg.xfin_lovel, reg.xfin_hivel,
                                   reg.xfout_lovel, reg.xfout_hivel);
            if (vel_xf <= 1e-5f) continue;

            // Loop configuration
            int32_t l_start = -1;
            int32_t l_end = -1;
            bool do_loop = false;
            if (reg.loop_mode == 2) {
                if (reg.loop_start >= 0 && reg.loop_end > reg.loop_start + 512 && reg.loop_end < sb.num_frames) {
                    l_start = reg.loop_start;
                    l_end = reg.loop_end;
                    do_loop = true;
                } else if (sb.smpl_loop_start >= 0 && sb.smpl_loop_end > sb.smpl_loop_start + 512 && sb.smpl_loop_end < sb.num_frames) {
                    l_start = sb.smpl_loop_start;
                    l_end = sb.smpl_loop_end;
                    do_loop = true;
                }
            }
            if (!do_loop && (reg.loop_mode == 2 || reg.loop_mode == 3) && sb.num_frames > 44100) {
                l_start = static_cast<int32_t>(sb.num_frames * 0.36);
                l_end   = static_cast<int32_t>(sb.num_frames * 0.78);
                if (l_end > l_start + 8192) do_loop = true;
            }
            const int32_t xfade_len = do_loop ? std::min(3072, (l_end - l_start) / 4) : 0;

            bool one_shot = (reg.loop_mode == 1);
            bool is_sustained = (!one_shot) && (do_loop || reg.ampeg_sustain > 0.35f);

            // Subtle per-note intonation micro-variation (avoid detuning zero-detune unpitched drums)
            float micro_pitch_cents = 0.0f;
            if (!one_shot || std::fabs(ev.desk_detune_cents) > 1e-4f) {
                micro_pitch_cents = (is_sustained ? 1.15f : 0.75f) * u_pitch;
            }
            double semitones = static_cast<double>(ev.midi_note - reg.pitch_keycenter)
                             + static_cast<double>(reg.transpose)
                             + static_cast<double>(reg.tune_cents + ev.desk_detune_cents + micro_pitch_cents) / 100.0;
            double base_ratio = std::pow(2.0, semitones / 12.0) * (static_cast<double>(sb.sample_rate) * inv_out_sr);
            if (!std::isfinite(base_ratio) || base_ratio <= 1e-4 || base_ratio > 32.0) continue;

            // Safe multi-desk sample-start decorrelation on sustained patches to prevent comb/phase cancellation
            int32_t base_offset = std::max(0, std::min(sb.num_frames - 2, reg.offset));
            int32_t desk_off = 0;
            if (is_sustained && is_multi_desk) {
                int32_t safe_end = do_loop
                    ? std::max(base_offset, l_end - xfade_len - 2048)
                    : std::max(base_offset, sb.num_frames - 8192);
                int32_t avail = safe_end - base_offset;
                if (avail > 4096) {
                    float max_off_sec = do_loop ? 0.055f : 0.012f;
                    int32_t desk_slot = ev.rr_index % 3;
                    if (desk_slot < 0) desk_slot += 3;
                    float frac_off = (desk_slot == 0) ? (0.08f * u_off) : (0.22f + 0.78f * u_off);
                    int32_t desired = static_cast<int32_t>(frac_off * max_off_sec * static_cast<float>(sb.sample_rate));
                    desk_off = std::max(0, std::min(desired, avail / 4));
                }
            }
            double pos = static_cast<double>(std::min(sb.num_frames - 2, base_offset + desk_off));

            // Velocity-coupled attack softening + deterministic micro-variation (soft notes bloom slower than ff)
            float raw_atk = std::max(0.002f, reg.ampeg_attack + reg.ampeg_vel2attack * vel_norm);
            float atk_s = is_sustained
                ? std::max(0.004f, (raw_atk + softness * 0.042f) * (1.0f + 0.14f * u_atk))
                : std::max(0.002f, (raw_atk + softness * 0.009f) * (1.0f + 0.10f * u_atk));
            if (desk_off > 64) {
                // Guarantee smooth click-free fade-in whenever desk sample-start is offset into waveform
                atk_s = std::max(atk_s, 0.014f);
            }
            float hold_s = std::max(0.0f, reg.ampeg_hold);
            float dec_s = std::max(0.005f, reg.ampeg_decay);
            float sus_lvl = clampf(reg.ampeg_sustain, 0.0f, 1.0f);
            float rel_s = std::max(0.02f, reg.ampeg_release);

            int32_t atk_frames = std::max(1, static_cast<int32_t>(atk_s * out_sr));
            int32_t hold_frames = std::max(0, static_cast<int32_t>(hold_s * out_sr));
            int32_t dec_frames = std::max(1, static_cast<int32_t>(dec_s * out_sr));
            int32_t rel_frames = std::max(1, static_cast<int32_t>(rel_s * out_sr));
            float atk_curve_blend = is_sustained
                ? clampf(0.25f + 0.75f * softness, 0.0f, 1.0f)
                : clampf(0.65f * softness, 0.0f, 0.85f);

            float veltrack_frac = clampf(reg.amp_veltrack / 100.0f, 0.0f, 1.0f);
            float vel_amp = (1.0f - veltrack_frac) + veltrack_frac * (vel_norm * vel_norm);
            // Subtle +/-3.5% (~0.3 dB) per-note touch variance eliminating robotic identical hits
            float touch_var = 1.0f + 0.035f * u_gain;
            float base_gain = std::pow(10.0f, reg.volume_db / 20.0f) * vel_amp * vel_xf * ev.desk_gain * touch_var;
            if (!std::isfinite(base_gain) || base_gain <= 1e-8f) continue;

            // Width-preserving concert stage balance panning
            float total_pan = clampf(reg.pan + ev.desk_pan, -1.0f, 1.0f);
            float pan_L = (total_pan <= 0.0f) ? 1.0f : (1.0f - 0.62f * total_pan);
            float pan_R = (total_pan >= 0.0f) ? 1.0f : (1.0f + 0.62f * total_pan);
            float pan_norm = 1.0f / std::sqrt(0.5f * (pan_L * pan_L + pan_R * pan_R));
            pan_L *= pan_norm;
            pan_R *= pan_norm;

            // Acoustic tone & anti-machine-gun brightness variation (active on both SFZ-filtered and raw patches)
            bool has_sfz_filter = (reg.cutoff_hz > 10.0f);
            float lp1L = 0.0f, lp1R = 0.0f, lp2L = 0.0f, lp2R = 0.0f;
            float keytrack_mult = 1.0f;
            if (has_sfz_filter && reg.fil_keytrack != 0.0f) {
                double kt_semi = static_cast<double>(ev.midi_note - reg.fil_keycenter) * (reg.fil_keytrack / 100.0);
                keytrack_mult = clampf(static_cast<float>(std::pow(2.0, kt_semi / 12.0)), 0.125f, 8.0f);
            }
            float note_bright_var = 1.0f + (has_sfz_filter ? 0.09f : 0.11f) * u_flt;
            float trans_tilt = (vel_norm - 0.62f) * (is_sustained ? 0.34f : 0.24f);
            // Subtle bow/breath initial pitch settling on expressive vibrato voices
            double onset_scoop_cents = (is_sustained && ev.vib_depth_cents >= 8.0f)
                ? (static_cast<double>(u_scoop) * 2.0)
                : 0.0;

            int32_t rel_frame = one_shot ? total_frames : std::max(ev.start_frame + 1, ev.release_frame);
            bool in_release = false;
            int32_t rel_age = 0;
            float env = 0.0f;
            float rel_start_env = 1.0f;

            int32_t max_end = one_shot ? total_frames : std::min(total_frames, rel_frame + rel_frames + 64);

            int32_t last_blk = -1;
            float cc1_norm = 0.75f;
            float cc11_norm = 0.90f;
            float cc1_xf = 1.0f;
            float cc1_gain = 1.0f;
            float expr_gain = 1.0f;
            float lp_a = 1.0f;

            for (int32_t f = ev.start_frame; f < max_end; ++f) {
                int32_t age = f - ev.start_frame;

                if (!one_shot && !in_release && f >= rel_frame) {
                    in_release = true;
                    rel_age = 0;
                    rel_start_env = env;
                }

                if (!in_release) {
                    if (age < atk_frames) {
                        float t = static_cast<float>(age) / static_cast<float>(atk_frames);
                        float convex = t * (2.0f - t);
                        float s_curve = t * t * (3.0f - 2.0f * t);
                        env = convex * (1.0f - atk_curve_blend) + s_curve * atk_curve_blend;
                    } else if (age < atk_frames + hold_frames) {
                        env = 1.0f;
                    } else if (sus_lvl < 0.999f) {
                        float td = static_cast<float>(age - atk_frames - hold_frames) / static_cast<float>(dec_frames);
                        env = sus_lvl + (1.0f - sus_lvl) * std::exp(-3.5f * td);
                    } else {
                        env = 1.0f;
                    }
                } else {
                    float tr = static_cast<float>(rel_age) / static_cast<float>(rel_frames);
                    if (tr >= 1.0f) break;
                    env = rel_start_env * std::exp(-5.0f * tr) * (1.0f - tr * tr * tr);
                    rel_age++;
                    if (env < 1e-5f) break;
                }

                int32_t blk = has_cc1 ? std::max(0, std::min(num_blocks - 1, f >> 6)) : 0;
                if (blk != last_blk) {
                    last_blk = blk;
                    float cc1_val = has_cc1 ? cc1_blocks[blk] : 96.0f;
                    float cc11_val = has_cc11 ? cc11_blocks[blk] : 116.0f;
                    cc1_norm = clampf(cc1_val / 127.0f, 0.0f, 1.0f);
                    cc11_norm = clampf(cc11_val / 127.0f, 0.0f, 1.0f);
                    cc1_xf = calc_xf(cc1_val, reg.xfin_locc1, reg.xfin_hicc1, reg.xfout_locc1, reg.xfout_hicc1);
                    cc1_gain = (reg.gain_cc1_db != 0.0f)
                               ? std::pow(10.0f, (reg.gain_cc1_db * cc1_norm) / 20.0f)
                               : 1.0f;
                    expr_gain = 0.15f + 0.85f * std::pow(cc11_norm, 1.25f);
                }

                float total_gain = base_gain * env * cc1_xf * cc1_gain * expr_gain;

                double cur_ratio = base_ratio;
                double t_sec = static_cast<double>(age) * inv_out_sr;
                if (onset_scoop_cents != 0.0 && t_sec < 0.16) {
                    double scoop_c = onset_scoop_cents * std::exp(-t_sec * 28.0);
                    cur_ratio *= std::pow(2.0, scoop_c / 1200.0);
                }
                if (ev.vib_depth_cents > 0.01f && t_sec > ev.vib_delay_sec) {
                    double ramp = std::min(1.0, (t_sec - ev.vib_delay_sec) / 0.45);
                    double vib_c = ev.vib_depth_cents * ramp * (0.65 + 0.35 * cc1_norm)
                                 * std::sin(2.0 * PI * ev.vib_rate_hz * t_sec + ev.vib_phase0);
                    cur_ratio *= std::pow(2.0, vib_c / 1200.0);
                }

                if (do_loop && pos >= static_cast<double>(l_end)) {
                    double loop_len = static_cast<double>(l_end - l_start);
                    pos = static_cast<double>(l_start) + std::fmod(pos - static_cast<double>(l_start), loop_len);
                }
                if (pos >= static_cast<double>(sb.num_frames - 2) || pos < 0.0) {
                    break;
                }

                float sL, sR;
                sample_cubic(sb.data, sb.num_frames, pos, sL, sR);

                if (do_loop && xfade_len > 0 && pos >= static_cast<double>(l_end - xfade_len)) {
                    float alpha = static_cast<float>((pos - static_cast<double>(l_end - xfade_len)) / static_cast<double>(xfade_len));
                    alpha = clampf(alpha, 0.0f, 1.0f);
                    float w_out = std::cos(alpha * static_cast<float>(PI * 0.5));
                    float w_in  = std::sin(alpha * static_cast<float>(PI * 0.5));
                    double pos_in = static_cast<double>(l_start) + (pos - static_cast<double>(l_end - xfade_len));
                    float iL, iR;
                    sample_cubic(sb.data, sb.num_frames, pos_in, iL, iR);
                    sL = sL * w_out + iL * w_in;
                    sR = sR * w_out + iR * w_in;
                } else if (!do_loop && pos > static_cast<double>(sb.num_frames - 130)) {
                    // Graceful 128-frame natural sample-end taper to eliminate any end-of-buffer click
                    float rem = static_cast<float>(static_cast<double>(sb.num_frames - 2) - pos) * (1.0f / 128.0f);
                    float end_fade = clampf(rem, 0.0f, 1.0f);
                    sL *= end_fade;
                    sR *= end_fade;
                }

                pos += cur_ratio;

                // Update dynamic brightness filter every 8 samples (~0.167 ms) for bow/breath transient realism
                if ((age & 7) == 0) {
                    float trans_env = (age < 12000) ? std::exp(-static_cast<float>(age) * inv_out_sr_f * 22.0f) : 0.0f;
                    float trans_bright = 1.0f + trans_env * trans_tilt;
                    float fc;
                    if (has_sfz_filter) {
                        fc = (reg.cutoff_hz + reg.cutoff_cc1_hz * cc1_norm + reg.fil_veltrack_hz * vel_norm) * keytrack_mult;
                        fc *= (0.72f + 0.28f * cc11_norm) * note_bright_var * trans_bright;
                        fc = clampf(fc, 380.0f, 20500.0f);
                    } else {
                        fc = (5600.0f + 13200.0f * vel_norm) * (0.84f + 0.16f * cc11_norm) * note_bright_var * trans_bright;
                        fc = clampf(fc, 1200.0f, 20500.0f);
                    }
                    lp_a = 1.0f - std::exp(-2.0f * static_cast<float>(PI) * fc * inv_out_sr_f);
                }

                lp1L = flush_denormal(lp1L + lp_a * (sL - lp1L));
                lp1R = flush_denormal(lp1R + lp_a * (sR - lp1R));
                if (has_sfz_filter && reg.fil_poles >= 2) {
                    lp2L = flush_denormal(lp2L + lp_a * (lp1L - lp2L));
                    lp2R = flush_denormal(lp2R + lp_a * (lp1R - lp2R));
                    sL = lp2L;
                    sR = lp2R;
                } else {
                    sL = lp1L;
                    sR = lp1R;
                }

                float oL = sL * total_gain * pan_L;
                float oR = sR * total_gain * pan_R;
                if (std::isfinite(oL) && std::isfinite(oR)) {
                    out_stereo[f * 2]     += oL;
                    out_stereo[f * 2 + 1] += oR;
                }
            }
        }
    }
}

} // extern "C"
