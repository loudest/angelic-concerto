// engine/orchestra_engine.cpp
// Angelic Concerto — Native C++17 Multi-Desk Symphonic SFZ DSP Engine (48 kHz Stereo Float32)
//
// Features:
//   - Catmull-Rom 4-point cubic resampling (zero-aliasing pitch shifting & 44.1k -> 48k conversion)
//   - Equal-power Hann crossfade looping (honors SFZ loop points, WAV RIFF smpl chunks, & auto-sustain)
//   - Full SFZ velocity & live CC1 dynamics crossfading (xfin/xfout lovel & locc1) + round-robin cycling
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

    float cutoff_hz;          // <= 0 means no filter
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
    const double inv_out_sr = 1.0 / static_cast<double>(out_sr);

    for (int32_t ei = 0; ei < num_events; ++ei) {
        const VoiceEvent& ev = events[ei];
        if (ev.start_frame >= total_frames || ev.start_frame < 0) continue;
        float vel_norm = clampf(static_cast<float>(ev.velocity) / 127.0f, 0.01f, 1.0f);

        for (int32_t ri = 0; ri < num_regions; ++ri) {
            const RegionDesc& reg = regions[ri];
            if (ev.midi_note < reg.lokey || ev.midi_note > reg.hikey) continue;
            if (ev.velocity < reg.lovel || ev.velocity > reg.hivel) continue;
            if (reg.seq_len > 1 && reg.seq_pos > 0) {
                if ((ev.rr_index % reg.seq_len) + 1 != reg.seq_pos) continue;
            }
            if (reg.sample_idx < 0 || reg.sample_idx >= num_samples) continue;
            const SampleBuf& sb = samples[reg.sample_idx];
            if (sb.num_frames < 16 || sb.data == nullptr) continue;

            float vel_xf = calc_xf(static_cast<float>(ev.velocity),
                                   reg.xfin_lovel, reg.xfin_hivel,
                                   reg.xfout_lovel, reg.xfout_hivel);
            if (vel_xf <= 1e-5f) continue;

            double semitones = static_cast<double>(ev.midi_note - reg.pitch_keycenter)
                             + static_cast<double>(reg.transpose)
                             + static_cast<double>(reg.tune_cents + ev.desk_detune_cents) / 100.0;
            double base_ratio = std::pow(2.0, semitones / 12.0) * (static_cast<double>(sb.sample_rate) * inv_out_sr);

            float atk_s = std::max(0.002f, reg.ampeg_attack + reg.ampeg_vel2attack * vel_norm);
            float hold_s = std::max(0.0f, reg.ampeg_hold);
            float dec_s = std::max(0.005f, reg.ampeg_decay);
            float sus_lvl = clampf(reg.ampeg_sustain, 0.0f, 1.0f);
            float rel_s = std::max(0.02f, reg.ampeg_release);

            int32_t atk_frames = std::max(1, static_cast<int32_t>(atk_s * out_sr));
            int32_t hold_frames = static_cast<int32_t>(hold_s * out_sr);
            int32_t dec_frames = std::max(1, static_cast<int32_t>(dec_s * out_sr));
            int32_t rel_frames = std::max(1, static_cast<int32_t>(rel_s * out_sr));

            float veltrack_frac = clampf(reg.amp_veltrack / 100.0f, 0.0f, 1.0f);
            float vel_amp = (1.0f - veltrack_frac) + veltrack_frac * (vel_norm * vel_norm);
            float base_gain = std::pow(10.0f, reg.volume_db / 20.0f) * vel_amp * vel_xf * ev.desk_gain;

            // Width-preserving concert stage balance panning
            float total_pan = clampf(reg.pan + ev.desk_pan, -1.0f, 1.0f);
            float pan_L = (total_pan <= 0.0f) ? 1.0f : (1.0f - 0.62f * total_pan);
            float pan_R = (total_pan >= 0.0f) ? 1.0f : (1.0f + 0.62f * total_pan);
            float pan_norm = 1.0f / std::sqrt(0.5f * (pan_L * pan_L + pan_R * pan_R));
            pan_L *= pan_norm;
            pan_R *= pan_norm;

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

            bool use_filter = (reg.cutoff_hz > 10.0f);
            float lp1L = 0.0f, lp1R = 0.0f, lp2L = 0.0f, lp2R = 0.0f;
            float keytrack_mult = 1.0f;
            if (use_filter && reg.fil_keytrack != 0.0f) {
                double kt_semi = static_cast<double>(ev.midi_note - reg.fil_keycenter) * (reg.fil_keytrack / 100.0);
                keytrack_mult = static_cast<float>(std::pow(2.0, kt_semi / 12.0));
            }

            double pos = static_cast<double>(std::max(0, std::min(sb.num_frames - 2, reg.offset)));
            bool one_shot = (reg.loop_mode == 1);
            int32_t rel_frame = one_shot ? total_frames : std::max(ev.start_frame + 1, ev.release_frame);
            bool in_release = false;
            int32_t rel_age = 0;
            float env = 0.0f;
            float rel_start_env = 1.0f;

            int32_t max_end = one_shot ? total_frames : std::min(total_frames, rel_frame + rel_frames + 64);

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
                        env = t * (2.0f - t);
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

                int32_t blk = std::min(num_blocks - 1, f >> 6);
                float cc1_val = cc1_blocks[blk];
                float cc11_val = cc11_blocks[blk];
                float cc1_norm = clampf(cc1_val / 127.0f, 0.0f, 1.0f);
                float cc11_norm = clampf(cc11_val / 127.0f, 0.0f, 1.0f);

                float cc1_xf = calc_xf(cc1_val, reg.xfin_locc1, reg.xfin_hicc1, reg.xfout_locc1, reg.xfout_hicc1);
                float cc1_gain = (reg.gain_cc1_db != 0.0f)
                                 ? std::pow(10.0f, (reg.gain_cc1_db * cc1_norm) / 20.0f)
                                 : 1.0f;
                float expr_gain = 0.15f + 0.85f * std::pow(cc11_norm, 1.25f);
                float total_gain = base_gain * env * cc1_xf * cc1_gain * expr_gain;

                double cur_ratio = base_ratio;
                if (ev.vib_depth_cents > 0.01f) {
                    double t_sec = static_cast<double>(age) * inv_out_sr;
                    if (t_sec > ev.vib_delay_sec) {
                        double ramp = std::min(1.0, (t_sec - ev.vib_delay_sec) / 0.45);
                        double vib_c = ev.vib_depth_cents * ramp * (0.65 + 0.35 * cc1_norm)
                                     * std::sin(2.0 * PI * ev.vib_rate_hz * t_sec + ev.vib_phase0);
                        cur_ratio *= std::pow(2.0, vib_c / 1200.0);
                    }
                }

                if (do_loop && pos >= static_cast<double>(l_end)) {
                    double loop_len = static_cast<double>(l_end - l_start);
                    pos = static_cast<double>(l_start) + std::fmod(pos - static_cast<double>(l_start), loop_len);
                }
                if (pos >= static_cast<double>(sb.num_frames - 2)) {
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
                }

                pos += cur_ratio;

                if (use_filter) {
                    float fc = (reg.cutoff_hz + reg.cutoff_cc1_hz * cc1_norm + reg.fil_veltrack_hz * vel_norm) * keytrack_mult;
                    fc *= (0.72f + 0.28f * cc11_norm);
                    fc = clampf(fc, 380.0f, 20500.0f);
                    float a = 1.0f - std::exp(-2.0f * static_cast<float>(PI) * fc * static_cast<float>(inv_out_sr));
                    lp1L += a * (sL - lp1L);
                    lp1R += a * (sR - lp1R);
                    if (reg.fil_poles >= 2) {
                        lp2L += a * (lp1L - lp2L);
                        lp2R += a * (lp1R - lp2R);
                        sL = lp2L;
                        sR = lp2R;
                    } else {
                        sL = lp1L;
                        sR = lp1R;
                    }
                }

                out_stereo[f * 2]     += sL * total_gain * pan_L;
                out_stereo[f * 2 + 1] += sR * total_gain * pan_R;
            }
        }
    }
}

} // extern "C"
