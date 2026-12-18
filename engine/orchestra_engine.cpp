// engine/orchestra_engine.cpp
// Angelic Concerto - Native C++20 Multi-Desk Symphonic SFZ DSP Engine (48 kHz Stereo Float32)
//
// Features:
//   - Catmull-Rom 4-point cubic resampling (low-aliasing pitch shifting & 44.1k -> 48k conversion)
//   - Equal-power sine/cosine crossfade looping (honors SFZ loop points, WAV RIFF smpl chunks, & auto-sustain)
//   - Full SFZ velocity & live CC1 dynamics crossfading (xfin/xfout lovel & locc1) + round-robin cycling
//   - Deterministic anti-machine-gun per-note micro-variation (velocity-coupled attack bloom,
//     per-note brightness/cutoff variance, bow/breath transient realism, & multi-desk phase decorrelation)
//   - Dynamic 1-pole / 2-pole acoustic brightness filter modulated by CC1, CC11, velocity & keytrack
//   - Organic delayed vibrato LFO bloom per acoustic player desk
//   - Stereo-width-preserving concert stage balance panning

#include <algorithm>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <numbers>
#include <span>

static_assert(__cplusplus >= 202002L, "Angelic Concerto DSP engine requires C++20 (-std=c++20)");

namespace {

inline constexpr double kPi = std::numbers::pi;
inline constexpr float kPiF = std::numbers::pi_v<float>;
inline constexpr float kHalfPiF = std::numbers::pi_v<float> * 0.5f;
inline constexpr int32_t kMaxFFISamples = 65536;
inline constexpr int32_t kMaxFFIRegions = 262144;
inline constexpr int32_t kMaxFFIEvents = 2000000;

[[nodiscard]] inline float clampf(float v, float lo, float hi) noexcept {
    if (!std::isfinite(v)) return lo;
    return std::clamp(v, lo, hi);
}

[[nodiscard]] inline float sanitize_time(float v, float lo, float hi) noexcept {
    if (!std::isfinite(v)) return lo;
    return std::clamp(v, lo, hi);
}

[[nodiscard]] constexpr uint32_t hash_u32(uint32_t x) noexcept {
    x += 0x9e3779b9u;
    x = (x ^ (x >> 16)) * 0x85ebca6bu;
    x = (x ^ (x >> 13)) * 0xc2b2ae35u;
    return x ^ (x >> 16);
}

// Deterministic thread-safe float in [-1.0f, +1.0f]
[[nodiscard]] constexpr float hash_signed(uint32_t seed) noexcept {
    const uint32_t h = hash_u32(seed);
    return (static_cast<float>(h & 0x00FFFFFFu) * (1.0f / 8388607.5f)) - 1.0f;
}

// Deterministic thread-safe float in [0.0f, 1.0f]
[[nodiscard]] constexpr float hash_unit(uint32_t seed) noexcept {
    const uint32_t h = hash_u32(seed);
    return static_cast<float>(h & 0x00FFFFFFu) * (1.0f / 16777215.0f);
}

[[nodiscard]] inline float flush_denormal(float x) noexcept {
    return (std::fabs(x) < 1e-20f) ? 0.0f : x;
}

inline void sample_cubic(std::span<const float> stereo_data, int32_t n, double pos, float& outL, float& outR) noexcept {
    if (!std::isfinite(pos) || n <= 0 || stereo_data.size() < static_cast<std::size_t>(n) * 2u) [[unlikely]] {
        outL = 0.0f;
        outR = 0.0f;
        return;
    }
    const int32_t last = n - 1;
    const double clamped_pos = std::clamp(pos, 0.0, static_cast<double>(last));
    const int32_t i1 = static_cast<int32_t>(std::floor(clamped_pos));
    const float frac = static_cast<float>(clamped_pos - static_cast<double>(i1));
    const auto i0 = static_cast<std::size_t>(std::clamp(i1 - 1, 0, last));
    const auto ia = static_cast<std::size_t>(std::clamp(i1, 0, last));
    const auto i2 = static_cast<std::size_t>(std::clamp(i1 + 1, 0, last));
    const auto i3 = static_cast<std::size_t>(std::clamp(i1 + 2, 0, last));

    const float y0L = stereo_data[i0 * 2],     y0R = stereo_data[i0 * 2 + 1];
    const float y1L = stereo_data[ia * 2],     y1R = stereo_data[ia * 2 + 1];
    const float y2L = stereo_data[i2 * 2],     y2R = stereo_data[i2 * 2 + 1];
    const float y3L = stereo_data[i3 * 2],     y3R = stereo_data[i3 * 2 + 1];

    const float a0L = -0.5f * y0L + 1.5f * y1L - 1.5f * y2L + 0.5f * y3L;
    const float a1L = y0L - 2.5f * y1L + 2.0f * y2L - 0.5f * y3L;
    const float a2L = -0.5f * y0L + 0.5f * y2L;
    outL = ((a0L * frac + a1L) * frac + a2L) * frac + y1L;

    const float a0R = -0.5f * y0R + 1.5f * y1R - 1.5f * y2R + 0.5f * y3R;
    const float a1R = y0R - 2.5f * y1R + 2.0f * y2R - 0.5f * y3R;
    const float a2R = -0.5f * y0R + 0.5f * y2R;
    outR = ((a0R * frac + a1R) * frac + a2R) * frac + y1R;
}

[[nodiscard]] inline float calc_xf(float val, float in_lo, float in_hi, float out_lo, float out_hi) noexcept {
    if (!std::isfinite(val)) return 0.0f;
    float g = 1.0f;
    if (std::isfinite(in_lo) && std::isfinite(in_hi) && in_lo >= 0.0f && in_hi > in_lo) {
        if (val <= in_lo) return 0.0f;
        if (val < in_hi) g *= (val - in_lo) / (in_hi - in_lo);
    }
    if (std::isfinite(out_lo) && std::isfinite(out_hi) && out_lo >= 0.0f && out_hi > out_lo) {
        if (val >= out_hi) return 0.0f;
        if (val > out_lo) g *= (out_hi - val) / (out_hi - out_lo);
    }
    return g;
}

} // namespace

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

int32_t engine_cpp_standard() {
    return static_cast<int32_t>(__cplusplus);
}

int32_t engine_backend_id() {
    return 1;
}

const char* engine_backend_name() {
    return "cpp20";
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
    if (!samples || !regions || !events || !out_stereo ||
        num_samples <= 0 || num_samples > kMaxFFISamples ||
        num_regions <= 0 || num_regions > kMaxFFIRegions ||
        num_events <= 0 || num_events > kMaxFFIEvents ||
        total_frames <= 0 || total_frames > (INT32_MAX / 2) ||
        out_sr <= 0 || out_sr > 384000) [[unlikely]] {
        return;
    }

    const int64_t max_needed_blocks = (static_cast<int64_t>(total_frames) >> 6) + 2;
    const std::size_t eff_blocks = (num_blocks > 0)
        ? static_cast<std::size_t>(std::min<int64_t>(num_blocks, max_needed_blocks))
        : 0u;

    const std::span<const SampleBuf> sample_span(samples, static_cast<std::size_t>(num_samples));
    const std::span<const RegionDesc> region_span(regions, static_cast<std::size_t>(num_regions));
    const std::span<const VoiceEvent> event_span(events, static_cast<std::size_t>(num_events));
    const std::span<const float> cc1_span(
        (cc1_blocks != nullptr && eff_blocks > 0u) ? cc1_blocks : nullptr,
        (cc1_blocks != nullptr && eff_blocks > 0u) ? eff_blocks : 0u
    );
    const std::span<const float> cc11_span(
        (cc11_blocks != nullptr && eff_blocks > 0u) ? cc11_blocks : nullptr,
        (cc11_blocks != nullptr && eff_blocks > 0u) ? eff_blocks : 0u
    );
    const std::span<float> out_span(out_stereo, static_cast<std::size_t>(total_frames) * 2u);

    const double inv_out_sr = 1.0 / static_cast<double>(out_sr);
    const float inv_out_sr_f = static_cast<float>(inv_out_sr);
    const bool has_cc1 = !cc1_span.empty();
    const bool has_cc11 = !cc11_span.empty();
    const int32_t num_cc1 = static_cast<int32_t>(cc1_span.size());
    const int32_t num_cc11 = static_cast<int32_t>(cc11_span.size());

    for (int32_t ei = 0; ei < num_events; ++ei) {
        const VoiceEvent& ev = event_span[static_cast<std::size_t>(ei)];
        if (ev.start_frame >= total_frames || ev.start_frame < 0) [[unlikely]] continue;
        const float vel_norm = clampf(static_cast<float>(ev.velocity) / 127.0f, 0.01f, 1.0f);
        const float softness = (1.0f - vel_norm) * (1.0f - vel_norm);

        // Deterministic per-note micro-variation shared across velocity/rank layers of the same voice
        const uint32_t vseed = hash_u32(
            static_cast<uint32_t>(ei) * 73856093u
            ^ static_cast<uint32_t>(ev.start_frame) * 19349663u
            ^ (static_cast<uint32_t>(ev.midi_note) + 17u) * 83492791u
            ^ (static_cast<uint32_t>(ev.rr_index) + 3u) * 2654435761u
        );
        const float u_atk   = hash_signed(vseed ^ 0x11u);
        const float u_flt   = hash_signed(vseed ^ 0x22u);
        const float u_gain  = hash_signed(vseed ^ 0x33u);
        const float u_pitch = hash_signed(vseed ^ 0x44u);
        const float u_off   = hash_unit(vseed ^ 0x55u);
        const float u_scoop = hash_signed(vseed ^ 0x66u);

        const bool is_multi_desk = (ev.desk_gain < 0.95f);

        for (const RegionDesc& reg : region_span) {
            if (ev.midi_note < reg.lokey || ev.midi_note > reg.hikey) continue;
            if (ev.velocity < reg.lovel || ev.velocity > reg.hivel) continue;
            if (reg.seq_len > 1 && reg.seq_pos > 0) {
                int32_t rr_mod = ev.rr_index % reg.seq_len;
                if (rr_mod < 0) rr_mod += reg.seq_len;
                if (rr_mod + 1 != reg.seq_pos) continue;
            }
            if (reg.sample_idx < 0 || reg.sample_idx >= num_samples) [[unlikely]] continue;
            const SampleBuf& sb = sample_span[static_cast<std::size_t>(reg.sample_idx)];
            if (sb.num_frames < 16 || sb.num_frames > (INT32_MAX / 2) || sb.data == nullptr ||
                sb.sample_rate <= 0 || sb.sample_rate > 384000) [[unlikely]] continue;

            const std::span<const float> sb_data(sb.data, static_cast<std::size_t>(sb.num_frames) * 2u);

            const float vel_xf = calc_xf(static_cast<float>(ev.velocity),
                                         reg.xfin_lovel, reg.xfin_hivel,
                                         reg.xfout_lovel, reg.xfout_hivel);
            if (vel_xf <= 1e-5f) continue;

            // Loop configuration
            int32_t l_start = -1;
            int32_t l_end = -1;
            bool do_loop = false;
            if (reg.loop_mode == 2) {
                if (reg.loop_start >= 0 && reg.loop_end < sb.num_frames && reg.loop_end > reg.loop_start && (reg.loop_end - reg.loop_start) > 512) {
                    l_start = reg.loop_start;
                    l_end = reg.loop_end;
                    do_loop = true;
                } else if (sb.smpl_loop_start >= 0 && sb.smpl_loop_end < sb.num_frames && sb.smpl_loop_end > sb.smpl_loop_start && (sb.smpl_loop_end - sb.smpl_loop_start) > 512) {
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

            const bool one_shot = (reg.loop_mode == 1);
            const bool is_sustained = (!one_shot) && (do_loop || reg.ampeg_sustain > 0.35f);

            // Subtle per-note intonation micro-variation (avoid detuning zero-detune unpitched drums)
            float micro_pitch_cents = 0.0f;
            if (!one_shot || std::fabs(ev.desk_detune_cents) > 1e-4f) {
                micro_pitch_cents = (is_sustained ? 1.15f : 0.75f) * u_pitch;
            }
            const double semitones = static_cast<double>(static_cast<int64_t>(ev.midi_note) - static_cast<int64_t>(reg.pitch_keycenter))
                                   + static_cast<double>(reg.transpose)
                                   + static_cast<double>(reg.tune_cents + ev.desk_detune_cents + micro_pitch_cents) / 100.0;
            const double base_ratio = std::pow(2.0, semitones / 12.0) * (static_cast<double>(sb.sample_rate) * inv_out_sr);
            if (!std::isfinite(base_ratio) || base_ratio <= 1e-4 || base_ratio > 32.0) [[unlikely]] continue;

            // Safe multi-desk sample-start decorrelation on sustained patches to prevent comb/phase cancellation
            const int32_t base_offset = std::clamp(reg.offset, 0, sb.num_frames - 2);
            int32_t desk_off = 0;
            if (is_sustained && is_multi_desk) {
                const int32_t safe_end = do_loop
                    ? std::max(base_offset, l_end - xfade_len - 2048)
                    : std::max(base_offset, sb.num_frames - 8192);
                const int32_t avail = safe_end - base_offset;
                if (avail > 4096) {
                    const float max_off_sec = do_loop ? 0.055f : 0.012f;
                    int32_t desk_slot = ev.rr_index % 3;
                    if (desk_slot < 0) desk_slot += 3;
                    const float frac_off = (desk_slot == 0) ? (0.08f * u_off) : (0.22f + 0.78f * u_off);
                    const int32_t desired = static_cast<int32_t>(frac_off * max_off_sec * static_cast<float>(sb.sample_rate));
                    desk_off = std::clamp(desired, 0, avail / 4);
                }
            }
            double pos = static_cast<double>(std::min(sb.num_frames - 2, base_offset + desk_off));

            // Velocity-coupled attack softening + deterministic micro-variation (soft notes bloom slower than ff)
            const float raw_atk = sanitize_time(reg.ampeg_attack + reg.ampeg_vel2attack * vel_norm, 0.002f, 60.0f);
            float atk_s = is_sustained
                ? sanitize_time((raw_atk + softness * 0.042f) * (1.0f + 0.14f * u_atk), 0.004f, 60.0f)
                : sanitize_time((raw_atk + softness * 0.009f) * (1.0f + 0.10f * u_atk), 0.002f, 60.0f);
            if (desk_off > 64) {
                // Guarantee smooth click-free fade-in whenever desk sample-start is offset into waveform
                atk_s = std::max(atk_s, 0.014f);
            }
            const float hold_s = sanitize_time(reg.ampeg_hold, 0.0f, 60.0f);
            const float dec_s = sanitize_time(reg.ampeg_decay, 0.005f, 120.0f);
            const float sus_lvl = clampf(reg.ampeg_sustain, 0.0f, 1.0f);
            const float rel_s = sanitize_time(reg.ampeg_release, 0.02f, 120.0f);

            const double out_sr_d = static_cast<double>(out_sr);
            const int32_t atk_frames = std::max(1, static_cast<int32_t>(static_cast<double>(atk_s) * out_sr_d));
            const int32_t hold_frames = std::max(0, static_cast<int32_t>(static_cast<double>(hold_s) * out_sr_d));
            const int32_t dec_frames = std::max(1, static_cast<int32_t>(static_cast<double>(dec_s) * out_sr_d));
            const int32_t rel_frames = std::max(1, static_cast<int32_t>(static_cast<double>(rel_s) * out_sr_d));
            const float atk_curve_blend = is_sustained
                ? clampf(0.25f + 0.75f * softness, 0.0f, 1.0f)
                : clampf(0.65f * softness, 0.0f, 0.85f);

            const float veltrack_frac = clampf(reg.amp_veltrack / 100.0f, 0.0f, 1.0f);
            const float vel_amp = std::lerp(1.0f, vel_norm * vel_norm, veltrack_frac);
            // Subtle +/-3.5% (~0.3 dB) per-note touch variance eliminating robotic identical hits
            const float touch_var = 1.0f + 0.035f * u_gain;
            const float base_gain = std::pow(10.0f, reg.volume_db / 20.0f) * vel_amp * vel_xf * ev.desk_gain * touch_var;
            if (!std::isfinite(base_gain) || base_gain <= 1e-8f) [[unlikely]] continue;

            // Width-preserving concert stage balance panning
            const float total_pan = clampf(reg.pan + ev.desk_pan, -1.0f, 1.0f);
            float pan_L = (total_pan <= 0.0f) ? 1.0f : (1.0f - 0.62f * total_pan);
            float pan_R = (total_pan >= 0.0f) ? 1.0f : (1.0f + 0.62f * total_pan);
            const float pan_norm = 1.0f / std::sqrt(0.5f * (pan_L * pan_L + pan_R * pan_R));
            pan_L *= pan_norm;
            pan_R *= pan_norm;

            // Acoustic tone & anti-machine-gun brightness variation (active on both SFZ-filtered and raw patches)
            const bool has_sfz_filter = (reg.cutoff_hz > 10.0f);
            float lp1L = 0.0f, lp1R = 0.0f, lp2L = 0.0f, lp2R = 0.0f;
            float keytrack_mult = 1.0f;
            if (has_sfz_filter && reg.fil_keytrack != 0.0f) {
                const double kt_semi = static_cast<double>(static_cast<int64_t>(ev.midi_note) - static_cast<int64_t>(reg.fil_keycenter)) * (static_cast<double>(reg.fil_keytrack) / 100.0);
                keytrack_mult = clampf(static_cast<float>(std::pow(2.0, kt_semi / 12.0)), 0.125f, 8.0f);
            }
            const float note_bright_var = 1.0f + (has_sfz_filter ? 0.09f : 0.11f) * u_flt;
            const float trans_tilt = (vel_norm - 0.62f) * (is_sustained ? 0.34f : 0.24f);
            // Subtle bow/breath initial pitch settling on expressive vibrato voices
            const double onset_scoop_cents = (is_sustained && ev.vib_depth_cents >= 8.0f)
                ? (static_cast<double>(u_scoop) * 2.0)
                : 0.0;

            const int64_t rel_frame_64 = one_shot
                ? static_cast<int64_t>(total_frames)
                : std::max(static_cast<int64_t>(ev.start_frame) + 1, static_cast<int64_t>(ev.release_frame));
            const int32_t rel_frame = static_cast<int32_t>(std::min<int64_t>(total_frames, rel_frame_64));
            bool in_release = false;
            int32_t rel_age = 0;
            float env = 0.0f;
            float rel_start_env = 1.0f;

            const int64_t end_cand = rel_frame_64 + static_cast<int64_t>(rel_frames) + 64;
            const int32_t max_end = one_shot
                ? total_frames
                : static_cast<int32_t>(std::min<int64_t>(total_frames, end_cand));
            const int64_t atk_plus_hold = static_cast<int64_t>(atk_frames) + static_cast<int64_t>(hold_frames);

            int32_t last_blk = -1;
            float cc1_norm = 0.75f;
            float cc11_norm = 0.90f;
            float cc1_xf = 1.0f;
            float cc1_gain = 1.0f;
            float expr_gain = 1.0f;
            float lp_a = 1.0f;

            for (int32_t f = ev.start_frame; f < max_end; ++f) {
                const int32_t age = f - ev.start_frame;

                if (!one_shot && !in_release && f >= rel_frame) {
                    in_release = true;
                    rel_age = 0;
                    rel_start_env = env;
                }

                if (!in_release) [[likely]] {
                    if (age < atk_frames) {
                        const float t = static_cast<float>(age) / static_cast<float>(atk_frames);
                        const float convex = t * (2.0f - t);
                        const float s_curve = t * t * (3.0f - 2.0f * t);
                        env = std::lerp(convex, s_curve, atk_curve_blend);
                    } else if (static_cast<int64_t>(age) < atk_plus_hold) {
                        env = 1.0f;
                    } else if (sus_lvl < 0.999f) {
                        const float td = static_cast<float>(static_cast<int64_t>(age) - atk_plus_hold) / static_cast<float>(dec_frames);
                        env = std::lerp(sus_lvl, 1.0f, std::exp(-3.5f * td));
                    } else {
                        env = 1.0f;
                    }
                } else {
                    const float tr = static_cast<float>(rel_age) / static_cast<float>(rel_frames);
                    if (tr >= 1.0f) [[unlikely]] break;
                    env = rel_start_env * std::exp(-5.0f * tr) * (1.0f - tr * tr * tr);
                    rel_age++;
                    if (env < 1e-5f) [[unlikely]] break;
                }

                const int32_t blk = (has_cc1 || has_cc11) ? (f >> 6) : 0;
                if (blk != last_blk) {
                    last_blk = blk;
                    const float raw_cc1 = has_cc1
                        ? cc1_span[static_cast<std::size_t>(std::clamp(blk, 0, num_cc1 - 1))]
                        : 96.0f;
                    const float raw_cc11 = has_cc11
                        ? cc11_span[static_cast<std::size_t>(std::clamp(blk, 0, num_cc11 - 1))]
                        : 116.0f;
                    const float cc1_val = clampf(raw_cc1, 0.0f, 127.0f);
                    const float cc11_val = clampf(raw_cc11, 0.0f, 127.0f);
                    cc1_norm = cc1_val / 127.0f;
                    cc11_norm = cc11_val / 127.0f;
                    cc1_xf = calc_xf(cc1_val, reg.xfin_locc1, reg.xfin_hicc1, reg.xfout_locc1, reg.xfout_hicc1);
                    const float safe_gain_cc1_db = clampf(reg.gain_cc1_db, -144.0f, 48.0f);
                    cc1_gain = (safe_gain_cc1_db != 0.0f)
                               ? std::pow(10.0f, (safe_gain_cc1_db * cc1_norm) / 20.0f)
                               : 1.0f;
                    expr_gain = 0.15f + 0.85f * std::pow(cc11_norm, 1.25f);
                }

                const float total_gain = base_gain * env * cc1_xf * cc1_gain * expr_gain;

                double cur_ratio = base_ratio;
                const double t_sec = static_cast<double>(age) * inv_out_sr;
                if (onset_scoop_cents != 0.0 && t_sec < 0.16) {
                    const double scoop_c = onset_scoop_cents * std::exp(-t_sec * 28.0);
                    cur_ratio *= std::pow(2.0, scoop_c / 1200.0);
                }
                if (ev.vib_depth_cents > 0.01f && t_sec > ev.vib_delay_sec) {
                    const double ramp = std::min(1.0, (t_sec - ev.vib_delay_sec) / 0.45);
                    const double vib_c = ev.vib_depth_cents * ramp * (0.65 + 0.35 * cc1_norm)
                                       * std::sin(2.0 * kPi * ev.vib_rate_hz * t_sec + ev.vib_phase0);
                    cur_ratio *= std::pow(2.0, vib_c / 1200.0);
                }

                if (!std::isfinite(cur_ratio) || cur_ratio < 0.0) [[unlikely]] {
                    cur_ratio = base_ratio;
                }

                if (do_loop && std::isfinite(pos) && pos >= static_cast<double>(l_end)) {
                    const double wrap_start = static_cast<double>(l_start + xfade_len);
                    const double loop_len = static_cast<double>(l_end - (l_start + xfade_len));
                    if (loop_len > 1.0) {
                        pos = wrap_start + std::fmod(pos - wrap_start, loop_len);
                    } else {
                        pos = static_cast<double>(l_start) + std::fmod(pos - static_cast<double>(l_start), static_cast<double>(l_end - l_start));
                    }
                }
                if (!std::isfinite(pos) || pos >= static_cast<double>(sb.num_frames - 2) || pos < 0.0) [[unlikely]] {
                    break;
                }

                float sL, sR;
                sample_cubic(sb_data, sb.num_frames, pos, sL, sR);

                if (do_loop && xfade_len > 0 && pos >= static_cast<double>(l_end - xfade_len)) {
                    const float alpha = clampf(
                        static_cast<float>((pos - static_cast<double>(l_end - xfade_len)) / static_cast<double>(xfade_len)),
                        0.0f, 1.0f
                    );
                    const float w_out = std::cos(alpha * kHalfPiF);
                    const float w_in  = std::sin(alpha * kHalfPiF);
                    const double pos_in = static_cast<double>(l_start) + (pos - static_cast<double>(l_end - xfade_len));
                    float iL, iR;
                    sample_cubic(sb_data, sb.num_frames, pos_in, iL, iR);
                    sL = sL * w_out + iL * w_in;
                    sR = sR * w_out + iR * w_in;
                } else if (!do_loop && pos > static_cast<double>(sb.num_frames - 130)) {
                    // Graceful 128-frame natural sample-end taper to eliminate any end-of-buffer click
                    const float rem = static_cast<float>(static_cast<double>(sb.num_frames - 2) - pos) * (1.0f / 128.0f);
                    const float end_fade = clampf(rem, 0.0f, 1.0f);
                    sL *= end_fade;
                    sR *= end_fade;
                }

                pos += cur_ratio;

                // Update dynamic brightness filter every 8 samples (~0.167 ms) for bow/breath transient realism
                if ((age & 7) == 0) {
                    const float trans_env = (age < 12000) ? std::exp(-static_cast<float>(age) * inv_out_sr_f * 22.0f) : 0.0f;
                    const float trans_bright = 1.0f + trans_env * trans_tilt;
                    float fc;
                    if (has_sfz_filter) {
                        fc = (reg.cutoff_hz + reg.cutoff_cc1_hz * cc1_norm + reg.fil_veltrack_hz * vel_norm) * keytrack_mult;
                        fc *= (0.72f + 0.28f * cc11_norm) * note_bright_var * trans_bright;
                        fc = clampf(fc, 380.0f, 20500.0f);
                    } else {
                        fc = (5600.0f + 13200.0f * vel_norm) * (0.84f + 0.16f * cc11_norm) * note_bright_var * trans_bright;
                        fc = clampf(fc, 1200.0f, 20500.0f);
                    }
                    lp_a = 1.0f - std::exp(-2.0f * kPiF * fc * inv_out_sr_f);
                }

                if (!std::isfinite(sL)) sL = 0.0f;
                if (!std::isfinite(sR)) sR = 0.0f;

                lp1L = flush_denormal(std::lerp(lp1L, sL, lp_a));
                lp1R = flush_denormal(std::lerp(lp1R, sR, lp_a));
                if (has_sfz_filter && reg.fil_poles >= 2) {
                    lp2L = flush_denormal(std::lerp(lp2L, lp1L, lp_a));
                    lp2R = flush_denormal(std::lerp(lp2R, lp1R, lp_a));
                    sL = lp2L;
                    sR = lp2R;
                } else {
                    sL = lp1L;
                    sR = lp1R;
                }

                const float oL = sL * total_gain * pan_L;
                const float oR = sR * total_gain * pan_R;
                if (std::isfinite(oL) && std::isfinite(oR)) [[likely]] {
                    const auto out_idx = static_cast<std::size_t>(f) * 2u;
                    out_span[out_idx]     += oL;
                    out_span[out_idx + 1] += oR;
                }
            }
        }
    }
}

} // extern "C"
