//! engine/rust/src/lib.rs
//! Angelic Concerto - Native Rust Multi-Desk Symphonic SFZ DSP Engine (48 kHz Stereo Float32)
//!
//! Zero-dependency, memory-safe Rust drop-in backend matching the exact C ABI and DSP
//! mathematics of `engine/orchestra_engine.cpp`:
//!   - Catmull-Rom 4-point cubic resampling (low-aliasing pitch shifting & 44.1k -> 48k conversion)
//!   - Equal-power sine/cosine crossfade looping (honors SFZ loop points, WAV RIFF smpl chunks, & auto-sustain)
//!   - Full SFZ velocity & live CC1 dynamics crossfading (xfin/xfout lovel & locc1) + round-robin cycling
//!   - Deterministic anti-machine-gun per-note micro-variation (velocity-coupled attack bloom,
//!     per-note brightness/cutoff variance, bow/breath transient realism, & multi-desk phase decorrelation)
//!   - Dynamic 1-pole / 2-pole acoustic brightness filter modulated by CC1, CC11, velocity & keytrack
//!   - Organic delayed vibrato LFO bloom per acoustic player desk
//!   - Stereo-width-preserving concert stage balance panning

use std::f32::consts::{FRAC_PI_2 as HALF_PI_F, PI as PI_F};
use std::f64::consts::PI;
use std::ffi::c_char;
use std::mem::align_of;
use std::slice;

const MAX_FFI_SAMPLES: i32 = 65_536;
const MAX_FFI_REGIONS: i32 = 262_144;
const MAX_FFI_EVENTS: i32 = 2_000_000;

#[repr(C)]
#[derive(Clone, Copy)]
pub struct SampleBuf {
    pub data: *const f32, // interleaved stereo [L0, R0, L1, R1, ...]
    pub num_frames: i32,
    pub sample_rate: i32,
    pub smpl_loop_start: i32,
    pub smpl_loop_end: i32,
}

#[repr(C)]
#[derive(Clone, Copy)]
pub struct RegionDesc {
    pub sample_idx: i32,
    pub lokey: i32,
    pub hikey: i32,
    pub pitch_keycenter: i32,
    pub lovel: i32,
    pub hivel: i32,
    pub seq_pos: i32, // 1-based; 0 = ignore
    pub seq_len: i32, // 0 or 1 = ignore

    pub xfin_lovel: f32, // -1 if unused
    pub xfin_hivel: f32,
    pub xfout_lovel: f32, // -1 if unused
    pub xfout_hivel: f32,

    pub xfin_locc1: f32, // -1 if unused
    pub xfin_hicc1: f32,
    pub xfout_locc1: f32, // -1 if unused
    pub xfout_hicc1: f32,

    pub tune_cents: f32,
    pub transpose: f32,
    pub volume_db: f32,    // base SFZ volume + group_volume
    pub gain_cc1_db: f32,  // dB added as CC1 goes 0 -> 1
    pub amp_veltrack: f32, // 0..100
    pub pan: f32,          // -1..+1
    pub offset: i32,       // sample start offset

    pub ampeg_attack: f32,
    pub ampeg_vel2attack: f32,
    pub ampeg_hold: f32,
    pub ampeg_decay: f32,
    pub ampeg_sustain: f32, // 0..1
    pub ampeg_release: f32,

    pub loop_mode: i32,  // 0=no_loop, 1=one_shot, 2=loop_continuous, 3=auto_sustain_loop
    pub loop_start: i32, // -1 if not set in SFZ
    pub loop_end: i32,   // -1 if not set in SFZ

    pub cutoff_hz: f32,       // <= 0 means no explicit SFZ filter
    pub cutoff_cc1_hz: f32,   // additional Hz at CC1=127
    pub fil_veltrack_hz: f32, // additional Hz at Vel=127
    pub fil_keycenter: i32,
    pub fil_keytrack: f32, // cents per key (100 = tracks pitch)
    pub fil_poles: i32,    // 1 or 2
}

#[repr(C)]
#[derive(Clone, Copy)]
pub struct VoiceEvent {
    pub start_frame: i32,
    pub release_frame: i32,
    pub midi_note: i32,
    pub velocity: i32,
    pub desk_detune_cents: f32,
    pub desk_pan: f32,  // -1..+1
    pub desk_gain: f32, // linear gain multiplier
    pub vib_rate_hz: f32,
    pub vib_depth_cents: f32,
    pub vib_delay_sec: f32,
    pub vib_phase0: f32,
    pub rr_index: i32, // 0-based round-robin counter
}

#[inline(always)]
fn is_aligned<T>(ptr: *const T) -> bool {
    (ptr as usize) & (align_of::<T>() - 1) == 0
}

#[inline(always)]
fn clampf(v: f32, lo: f32, hi: f32) -> f32 {
    if !v.is_finite() {
        return lo;
    }
    v.clamp(lo, hi)
}

#[inline(always)]
fn sanitize_time(v: f32, lo: f32, hi: f32) -> f32 {
    if !v.is_finite() {
        return lo;
    }
    v.clamp(lo, hi)
}

#[inline(always)]
fn lerpf(a: f32, b: f32, t: f32) -> f32 {
    a + t * (b - a)
}

#[inline(always)]
const fn hash_u32(mut x: u32) -> u32 {
    x = x.wrapping_add(0x9e37_79b9);
    x = (x ^ (x >> 16)).wrapping_mul(0x85eb_ca6b);
    x = (x ^ (x >> 13)).wrapping_mul(0xc2b2_ae35);
    x ^ (x >> 16)
}

/// Deterministic thread-safe float in [-1.0, +1.0].
#[inline(always)]
fn hash_signed(seed: u32) -> f32 {
    let h = hash_u32(seed);
    ((h & 0x00FF_FFFF) as f32 * (1.0f32 / 8_388_607.5f32)) - 1.0f32
}

/// Deterministic thread-safe float in [0.0, 1.0].
#[inline(always)]
fn hash_unit(seed: u32) -> f32 {
    let h = hash_u32(seed);
    (h & 0x00FF_FFFF) as f32 * (1.0f32 / 16_777_215.0f32)
}

#[inline(always)]
fn flush_denormal(x: f32) -> f32 {
    if x.abs() < 1e-20f32 {
        0.0f32
    } else {
        x
    }
}

#[inline(always)]
fn sample_cubic(stereo_data: &[f32], n: i32, pos: f64) -> (f32, f32) {
    if !pos.is_finite() || n <= 0 || stereo_data.len() < (n as usize) * 2 {
        return (0.0f32, 0.0f32);
    }
    let last = n - 1;
    let clamped_pos = pos.clamp(0.0f64, last as f64);
    let i1 = clamped_pos.floor() as i32;
    let frac = (clamped_pos - (i1 as f64)) as f32;
    let i0 = (i1 - 1).clamp(0, last) as usize;
    let ia = i1.clamp(0, last) as usize;
    let i2 = (i1 + 1).clamp(0, last) as usize;
    let i3 = (i1 + 2).clamp(0, last) as usize;

    let (y0_l, y0_r) = (stereo_data[i0 * 2], stereo_data[i0 * 2 + 1]);
    let (y1_l, y1_r) = (stereo_data[ia * 2], stereo_data[ia * 2 + 1]);
    let (y2_l, y2_r) = (stereo_data[i2 * 2], stereo_data[i2 * 2 + 1]);
    let (y3_l, y3_r) = (stereo_data[i3 * 2], stereo_data[i3 * 2 + 1]);

    let a0_l = -0.5f32 * y0_l + 1.5f32 * y1_l - 1.5f32 * y2_l + 0.5f32 * y3_l;
    let a1_l = y0_l - 2.5f32 * y1_l + 2.0f32 * y2_l - 0.5f32 * y3_l;
    let a2_l = -0.5f32 * y0_l + 0.5f32 * y2_l;
    let out_l = ((a0_l * frac + a1_l) * frac + a2_l) * frac + y1_l;

    let a0_r = -0.5f32 * y0_r + 1.5f32 * y1_r - 1.5f32 * y2_r + 0.5f32 * y3_r;
    let a1_r = y0_r - 2.5f32 * y1_r + 2.0f32 * y2_r - 0.5f32 * y3_r;
    let a2_r = -0.5f32 * y0_r + 0.5f32 * y2_r;
    let out_r = ((a0_r * frac + a1_r) * frac + a2_r) * frac + y1_r;

    (out_l, out_r)
}

#[inline(always)]
fn calc_xf(val: f32, in_lo: f32, in_hi: f32, out_lo: f32, out_hi: f32) -> f32 {
    if !val.is_finite() {
        return 0.0f32;
    }
    let mut g = 1.0f32;
    if in_lo.is_finite() && in_hi.is_finite() && in_lo >= 0.0f32 && in_hi > in_lo {
        if val <= in_lo {
            return 0.0f32;
        }
        if val < in_hi {
            g *= (val - in_lo) / (in_hi - in_lo);
        }
    }
    if out_lo.is_finite() && out_hi.is_finite() && out_lo >= 0.0f32 && out_hi > out_lo {
        if val >= out_hi {
            return 0.0f32;
        }
        if val > out_lo {
            g *= (out_hi - val) / (out_hi - out_lo);
        }
    }
    g
}

static BACKEND_NAME: &[u8] = b"rust\0";

/// Returns 2 to identify the native Rust backend (1 = C++20, 2 = Rust, 3 = Go).
#[no_mangle]
pub extern "C" fn engine_backend_id() -> i32 {
    2
}

/// Returns a static NUL-terminated backend identifier string (`"rust"`).
#[no_mangle]
pub extern "C" fn engine_backend_name() -> *const c_char {
    BACKEND_NAME.as_ptr() as *const c_char
}

/// Core safe Rust SFZ multi-desk DSP renderer invoked by `render_sfz_track`.
#[allow(clippy::too_many_arguments)]
fn render_sfz_track_safe(
    samples: &[SampleBuf],
    regions: &[RegionDesc],
    events: &[VoiceEvent],
    cc1_blocks: &[f32],
    cc11_blocks: &[f32],
    out_stereo: &mut [f32],
    total_frames: i32,
    out_sr: i32,
) {
    let num_samples = samples.len() as i32;
    let num_cc1 = cc1_blocks.len() as i32;
    let num_cc11 = cc11_blocks.len() as i32;
    let inv_out_sr = 1.0f64 / (out_sr as f64);
    let inv_out_sr_f = inv_out_sr as f32;
    let has_cc1 = num_cc1 > 0;
    let has_cc11 = num_cc11 > 0;

    for (ei_usize, ev) in events.iter().enumerate() {
        if ev.start_frame >= total_frames || ev.start_frame < 0 {
            continue;
        }
        let vel_norm = clampf((ev.velocity as f32) / 127.0f32, 0.01f32, 1.0f32);
        let softness = (1.0f32 - vel_norm) * (1.0f32 - vel_norm);

        // Deterministic per-note micro-variation shared across velocity/rank layers of the same voice
        let vseed = hash_u32(
            (ei_usize as u32).wrapping_mul(73_856_093u32)
                ^ (ev.start_frame as u32).wrapping_mul(19_349_663u32)
                ^ ((ev.midi_note.wrapping_add(17)) as u32).wrapping_mul(83_492_791u32)
                ^ ((ev.rr_index.wrapping_add(3)) as u32).wrapping_mul(2_654_435_761u32),
        );
        let u_atk = hash_signed(vseed ^ 0x11u32);
        let u_flt = hash_signed(vseed ^ 0x22u32);
        let u_gain = hash_signed(vseed ^ 0x33u32);
        let u_pitch = hash_signed(vseed ^ 0x44u32);
        let u_off = hash_unit(vseed ^ 0x55u32);
        let u_scoop = hash_signed(vseed ^ 0x66u32);

        let is_multi_desk = ev.desk_gain < 0.95f32;

        for reg in regions {
            if ev.midi_note < reg.lokey || ev.midi_note > reg.hikey {
                continue;
            }
            if ev.velocity < reg.lovel || ev.velocity > reg.hivel {
                continue;
            }
            if reg.seq_len > 1 && reg.seq_pos > 0 {
                let mut rr_mod = ev.rr_index % reg.seq_len;
                if rr_mod < 0 {
                    rr_mod += reg.seq_len;
                }
                if rr_mod + 1 != reg.seq_pos {
                    continue;
                }
            }
            if reg.sample_idx < 0 || reg.sample_idx >= num_samples {
                continue;
            }
            let sb = &samples[reg.sample_idx as usize];
            if sb.num_frames < 16
                || sb.num_frames > i32::MAX / 2
                || sb.data.is_null()
                || !is_aligned(sb.data)
                || sb.sample_rate <= 0
                || sb.sample_rate > 384_000
            {
                continue;
            }

            // SAFETY: caller guarantees `sb.data` points to `sb.num_frames * 2` valid f32 samples.
            let sb_data =
                unsafe { slice::from_raw_parts(sb.data, (sb.num_frames as usize) * 2) };

            let vel_xf = calc_xf(
                ev.velocity as f32,
                reg.xfin_lovel,
                reg.xfin_hivel,
                reg.xfout_lovel,
                reg.xfout_hivel,
            );
            if vel_xf <= 1e-5f32 {
                continue;
            }

            // Loop configuration
            let mut l_start: i32 = -1;
            let mut l_end: i32 = -1;
            let mut do_loop = false;
            if reg.loop_mode == 2 {
                if reg.loop_start >= 0
                    && reg.loop_end < sb.num_frames
                    && reg.loop_end > reg.loop_start
                    && (reg.loop_end - reg.loop_start) > 512
                {
                    l_start = reg.loop_start;
                    l_end = reg.loop_end;
                    do_loop = true;
                } else if sb.smpl_loop_start >= 0
                    && sb.smpl_loop_end < sb.num_frames
                    && sb.smpl_loop_end > sb.smpl_loop_start
                    && (sb.smpl_loop_end - sb.smpl_loop_start) > 512
                {
                    l_start = sb.smpl_loop_start;
                    l_end = sb.smpl_loop_end;
                    do_loop = true;
                }
            }
            if !do_loop && (reg.loop_mode == 2 || reg.loop_mode == 3) && sb.num_frames > 44_100 {
                l_start = ((sb.num_frames as f64) * 0.36) as i32;
                l_end = ((sb.num_frames as f64) * 0.78) as i32;
                if l_end > l_start + 8192 {
                    do_loop = true;
                }
            }
            let xfade_len: i32 = if do_loop {
                3072.min((l_end - l_start) / 4)
            } else {
                0
            };

            let one_shot = reg.loop_mode == 1;
            let is_sustained = !one_shot && (do_loop || reg.ampeg_sustain > 0.35f32);

            // Subtle per-note intonation micro-variation (avoid detuning zero-detune unpitched drums)
            let micro_pitch_cents = if !one_shot || ev.desk_detune_cents.abs() > 1e-4f32 {
                (if is_sustained { 1.15f32 } else { 0.75f32 }) * u_pitch
            } else {
                0.0f32
            };
            let semitones = ((ev.midi_note as i64 - reg.pitch_keycenter as i64) as f64)
                + (reg.transpose as f64)
                + ((reg.tune_cents + ev.desk_detune_cents + micro_pitch_cents) as f64) / 100.0f64;
            let base_ratio =
                2.0f64.powf(semitones / 12.0f64) * ((sb.sample_rate as f64) * inv_out_sr);
            if !base_ratio.is_finite() || base_ratio <= 1e-4f64 || base_ratio > 32.0f64 {
                continue;
            }

            // Safe multi-desk sample-start decorrelation on sustained patches
            let base_offset = reg.offset.clamp(0, sb.num_frames - 2);
            let mut desk_off: i32 = 0;
            if is_sustained && is_multi_desk {
                let safe_end = if do_loop {
                    base_offset.max(l_end - xfade_len - 2048)
                } else {
                    base_offset.max(sb.num_frames - 8192)
                };
                let avail = safe_end - base_offset;
                if avail > 4096 {
                    let max_off_sec = if do_loop { 0.055f32 } else { 0.012f32 };
                    let mut desk_slot = ev.rr_index % 3;
                    if desk_slot < 0 {
                        desk_slot += 3;
                    }
                    let frac_off = if desk_slot == 0 {
                        0.08f32 * u_off
                    } else {
                        0.22f32 + 0.78f32 * u_off
                    };
                    let desired = (frac_off * max_off_sec * (sb.sample_rate as f32)) as i32;
                    desk_off = desired.clamp(0, avail / 4);
                }
            }
            let mut pos = (sb.num_frames - 2).min(base_offset + desk_off) as f64;

            // Velocity-coupled attack softening + deterministic micro-variation
            let raw_atk = sanitize_time(reg.ampeg_attack + reg.ampeg_vel2attack * vel_norm, 0.002f32, 60.0f32);
            let mut atk_s = if is_sustained {
                sanitize_time((raw_atk + softness * 0.042f32) * (1.0f32 + 0.14f32 * u_atk), 0.004f32, 60.0f32)
            } else {
                sanitize_time((raw_atk + softness * 0.009f32) * (1.0f32 + 0.10f32 * u_atk), 0.002f32, 60.0f32)
            };
            if desk_off > 64 {
                atk_s = atk_s.max(0.014f32);
            }
            let hold_s = sanitize_time(reg.ampeg_hold, 0.0f32, 60.0f32);
            let dec_s = sanitize_time(reg.ampeg_decay, 0.005f32, 120.0f32);
            let sus_lvl = clampf(reg.ampeg_sustain, 0.0f32, 1.0f32);
            let rel_s = sanitize_time(reg.ampeg_release, 0.02f32, 120.0f32);

            let atk_frames = ((atk_s as f64 * (out_sr as f64)) as i32).max(1);
            let hold_frames = ((hold_s as f64 * (out_sr as f64)) as i32).max(0);
            let dec_frames = ((dec_s as f64 * (out_sr as f64)) as i32).max(1);
            let rel_frames = ((rel_s as f64 * (out_sr as f64)) as i32).max(1);
            let atk_curve_blend = if is_sustained {
                clampf(0.25f32 + 0.75f32 * softness, 0.0f32, 1.0f32)
            } else {
                clampf(0.65f32 * softness, 0.0f32, 0.85f32)
            };

            let veltrack_frac = clampf(reg.amp_veltrack / 100.0f32, 0.0f32, 1.0f32);
            let vel_amp = lerpf(1.0f32, vel_norm * vel_norm, veltrack_frac);
            let touch_var = 1.0f32 + 0.035f32 * u_gain;
            let base_gain = 10.0f32.powf(reg.volume_db / 20.0f32)
                * vel_amp
                * vel_xf
                * ev.desk_gain
                * touch_var;
            if !base_gain.is_finite() || base_gain <= 1e-8f32 {
                continue;
            }

            // Width-preserving concert stage balance panning
            let total_pan = clampf(reg.pan + ev.desk_pan, -1.0f32, 1.0f32);
            let mut pan_l = if total_pan <= 0.0f32 {
                1.0f32
            } else {
                1.0f32 - 0.62f32 * total_pan
            };
            let mut pan_r = if total_pan >= 0.0f32 {
                1.0f32
            } else {
                1.0f32 + 0.62f32 * total_pan
            };
            let pan_norm = 1.0f32 / (0.5f32 * (pan_l * pan_l + pan_r * pan_r)).sqrt();
            pan_l *= pan_norm;
            pan_r *= pan_norm;

            // Acoustic tone & anti-machine-gun brightness variation
            let has_sfz_filter = reg.cutoff_hz > 10.0f32;
            let mut lp1_l = 0.0f32;
            let mut lp1_r = 0.0f32;
            let mut lp2_l = 0.0f32;
            let mut lp2_r = 0.0f32;
            let mut keytrack_mult = 1.0f32;
            if has_sfz_filter && reg.fil_keytrack != 0.0f32 {
                let kt_semi = ((ev.midi_note as i64 - reg.fil_keycenter as i64) as f64)
                    * ((reg.fil_keytrack as f64) / 100.0f64);
                keytrack_mult = clampf(2.0f64.powf(kt_semi / 12.0f64) as f32, 0.125f32, 8.0f32);
            }
            let note_bright_var =
                1.0f32 + (if has_sfz_filter { 0.09f32 } else { 0.11f32 }) * u_flt;
            let trans_tilt = (vel_norm - 0.62f32) * (if is_sustained { 0.34f32 } else { 0.24f32 });
            let onset_scoop_cents = if is_sustained && ev.vib_depth_cents >= 8.0f32 {
                (u_scoop as f64) * 2.0f64
            } else {
                0.0f64
            };

            let rel_frame = if one_shot {
                total_frames
            } else {
                ev.start_frame.saturating_add(1).max(ev.release_frame)
            };
            let mut in_release = false;
            let mut rel_age: i32 = 0;
            let mut env = 0.0f32;
            let mut rel_start_env = 1.0f32;

            let max_end = if one_shot {
                total_frames
            } else {
                total_frames.min(rel_frame.saturating_add(rel_frames).saturating_add(64))
            };

            let mut last_blk: i32 = -1;
            let mut cc1_norm = 0.75f32;
            let mut cc11_norm = 0.90f32;
            let mut cc1_xf = 1.0f32;
            let mut cc1_gain = 1.0f32;
            let mut expr_gain = 1.0f32;
            let mut lp_a = 1.0f32;

            for f in ev.start_frame..max_end {
                let age = f - ev.start_frame;

                if !one_shot && !in_release && f >= rel_frame {
                    in_release = true;
                    rel_age = 0;
                    rel_start_env = env;
                }

                if !in_release {
                    if age < atk_frames {
                        let t = (age as f32) / (atk_frames as f32);
                        let convex = t * (2.0f32 - t);
                        let s_curve = t * t * (3.0f32 - 2.0f32 * t);
                        env = lerpf(convex, s_curve, atk_curve_blend);
                    } else if age < atk_frames.saturating_add(hold_frames) {
                        env = 1.0f32;
                    } else if sus_lvl < 0.999f32 {
                        let td = (age.saturating_sub(atk_frames).saturating_sub(hold_frames) as f32) / (dec_frames as f32);
                        env = lerpf(sus_lvl, 1.0f32, (-3.5f32 * td).exp());
                    } else {
                        env = 1.0f32;
                    }
                } else {
                    let tr = (rel_age as f32) / (rel_frames as f32);
                    if tr >= 1.0f32 {
                        break;
                    }
                    env = rel_start_env * (-5.0f32 * tr).exp() * (1.0f32 - tr * tr * tr);
                    rel_age += 1;
                    if env < 1e-5f32 {
                        break;
                    }
                }

                let blk = if has_cc1 || has_cc11 { f >> 6 } else { 0 };
                if blk != last_blk {
                    last_blk = blk;
                    let raw_cc1 = if has_cc1 {
                        cc1_blocks[blk.clamp(0, num_cc1 - 1) as usize]
                    } else {
                        96.0f32
                    };
                    let raw_cc11 = if has_cc11 {
                        cc11_blocks[blk.clamp(0, num_cc11 - 1) as usize]
                    } else {
                        116.0f32
                    };
                    let cc1_val = clampf(raw_cc1, 0.0f32, 127.0f32);
                    let cc11_val = clampf(raw_cc11, 0.0f32, 127.0f32);
                    cc1_norm = cc1_val / 127.0f32;
                    cc11_norm = cc11_val / 127.0f32;
                    cc1_xf = calc_xf(
                        cc1_val,
                        reg.xfin_locc1,
                        reg.xfin_hicc1,
                        reg.xfout_locc1,
                        reg.xfout_hicc1,
                    );
                    let safe_gain_cc1_db = clampf(reg.gain_cc1_db, -144.0f32, 48.0f32);
                    cc1_gain = if safe_gain_cc1_db != 0.0f32 {
                        10.0f32.powf((safe_gain_cc1_db * cc1_norm) / 20.0f32)
                    } else {
                        1.0f32
                    };
                    expr_gain = 0.15f32 + 0.85f32 * cc11_norm.powf(1.25f32);
                }

                let total_gain = base_gain * env * cc1_xf * cc1_gain * expr_gain;

                let mut cur_ratio = base_ratio;
                let t_sec = (age as f64) * inv_out_sr;
                if onset_scoop_cents != 0.0f64 && t_sec < 0.16f64 {
                    let scoop_c = onset_scoop_cents * (-t_sec * 28.0f64).exp();
                    cur_ratio *= 2.0f64.powf(scoop_c / 1200.0f64);
                }
                if ev.vib_depth_cents > 0.01f32 && t_sec > (ev.vib_delay_sec as f64) {
                    let ramp = ((t_sec - (ev.vib_delay_sec as f64)) / 0.45f64).min(1.0f64);
                    let vib_c = (ev.vib_depth_cents as f64)
                        * ramp
                        * (0.65f64 + 0.35f64 * (cc1_norm as f64))
                        * (2.0f64 * PI * (ev.vib_rate_hz as f64) * t_sec + (ev.vib_phase0 as f64))
                            .sin();
                    cur_ratio *= 2.0f64.powf(vib_c / 1200.0f64);
                }

                if !cur_ratio.is_finite() || cur_ratio < 0.0f64 {
                    cur_ratio = base_ratio;
                }

                if do_loop && pos.is_finite() && pos >= (l_end as f64) {
                    let wrap_start = (l_start + xfade_len) as f64;
                    let loop_len = (l_end - (l_start + xfade_len)) as f64;
                    if loop_len > 1.0f64 {
                        pos = wrap_start + ((pos - wrap_start) % loop_len);
                    } else {
                        pos = (l_start as f64) + ((pos - (l_start as f64)) % ((l_end - l_start) as f64));
                    }
                }
                if !pos.is_finite() || pos >= ((sb.num_frames - 2) as f64) || pos < 0.0f64 {
                    break;
                }

                let (mut s_l, mut s_r) = sample_cubic(sb_data, sb.num_frames, pos);

                if do_loop && xfade_len > 0 && pos >= ((l_end - xfade_len) as f64) {
                    let alpha = clampf(
                        ((pos - ((l_end - xfade_len) as f64)) / (xfade_len as f64)) as f32,
                        0.0f32,
                        1.0f32,
                    );
                    let w_out = (alpha * HALF_PI_F).cos();
                    let w_in = (alpha * HALF_PI_F).sin();
                    let pos_in = (l_start as f64) + (pos - ((l_end - xfade_len) as f64));
                    let (i_l, i_r) = sample_cubic(sb_data, sb.num_frames, pos_in);
                    s_l = s_l * w_out + i_l * w_in;
                    s_r = s_r * w_out + i_r * w_in;
                } else if !do_loop && pos > ((sb.num_frames - 130) as f64) {
                    let rem = (((sb.num_frames - 2) as f64) - pos) as f32 * (1.0f32 / 128.0f32);
                    let end_fade = clampf(rem, 0.0f32, 1.0f32);
                    s_l *= end_fade;
                    s_r *= end_fade;
                }

                pos += cur_ratio;

                // Update dynamic brightness filter every 8 samples (~0.167 ms)
                if (age & 7) == 0 {
                    let trans_env = if age < 12_000 {
                        (-(age as f32) * inv_out_sr_f * 22.0f32).exp()
                    } else {
                        0.0f32
                    };
                    let trans_bright = 1.0f32 + trans_env * trans_tilt;
                    let fc = if has_sfz_filter {
                        let base_fc = (reg.cutoff_hz
                            + reg.cutoff_cc1_hz * cc1_norm
                            + reg.fil_veltrack_hz * vel_norm)
                            * keytrack_mult;
                        clampf(
                            base_fc * (0.72f32 + 0.28f32 * cc11_norm) * note_bright_var * trans_bright,
                            380.0f32,
                            20_500.0f32,
                        )
                    } else {
                        clampf(
                            (5600.0f32 + 13_200.0f32 * vel_norm)
                                * (0.84f32 + 0.16f32 * cc11_norm)
                                * note_bright_var
                                * trans_bright,
                            1200.0f32,
                            20_500.0f32,
                        )
                    };
                    lp_a = 1.0f32 - (-2.0f32 * PI_F * fc * inv_out_sr_f).exp();
                }

                if !s_l.is_finite() {
                    s_l = 0.0f32;
                }
                if !s_r.is_finite() {
                    s_r = 0.0f32;
                }

                lp1_l = flush_denormal(lerpf(lp1_l, s_l, lp_a));
                lp1_r = flush_denormal(lerpf(lp1_r, s_r, lp_a));
                if has_sfz_filter && reg.fil_poles >= 2 {
                    lp2_l = flush_denormal(lerpf(lp2_l, lp1_l, lp_a));
                    lp2_r = flush_denormal(lerpf(lp2_r, lp1_r, lp_a));
                    s_l = lp2_l;
                    s_r = lp2_r;
                } else {
                    s_l = lp1_l;
                    s_r = lp1_r;
                }

                let o_l = s_l * total_gain * pan_l;
                let o_r = s_r * total_gain * pan_r;
                if o_l.is_finite() && o_r.is_finite() {
                    let out_idx = (f as usize) * 2;
                    out_stereo[out_idx] += o_l;
                    out_stereo[out_idx + 1] += o_r;
                }
            }
        }
    }
}

/// C-ABI entry point called via Python `ctypes` (`renderer.py`).
///
/// # Safety
/// Caller must pass valid non-null pointers covering at least the specified element counts,
/// with `out_stereo` writable for `total_frames * 2` floats and each referenced `SampleBuf::data`
/// valid for `SampleBuf::num_frames * 2` floats.
#[no_mangle]
pub unsafe extern "C" fn render_sfz_track(
    samples: *const SampleBuf,
    num_samples: i32,
    regions: *const RegionDesc,
    num_regions: i32,
    events: *const VoiceEvent,
    num_events: i32,
    cc1_blocks: *const f32,
    cc11_blocks: *const f32,
    num_blocks: i32,
    out_stereo: *mut f32,
    total_frames: i32,
    out_sr: i32,
) {
    if samples.is_null()
        || regions.is_null()
        || events.is_null()
        || out_stereo.is_null()
        || !is_aligned(samples)
        || !is_aligned(regions)
        || !is_aligned(events)
        || !is_aligned(out_stereo)
        || num_samples <= 0
        || num_samples > MAX_FFI_SAMPLES
        || num_regions <= 0
        || num_regions > MAX_FFI_REGIONS
        || num_events <= 0
        || num_events > MAX_FFI_EVENTS
        || total_frames <= 0
        || total_frames > i32::MAX / 2
        || out_sr <= 0
        || out_sr > 384_000
    {
        return;
    }

    let max_needed_blocks = (total_frames >> 6).saturating_add(2);
    let eff_blocks = if num_blocks > 0 {
        num_blocks.min(max_needed_blocks) as usize
    } else {
        0
    };

    let sample_slice = slice::from_raw_parts(samples, num_samples as usize);
    let region_slice = slice::from_raw_parts(regions, num_regions as usize);
    let event_slice = slice::from_raw_parts(events, num_events as usize);
    let cc1_slice = if !cc1_blocks.is_null() && eff_blocks > 0 && is_aligned(cc1_blocks) {
        slice::from_raw_parts(cc1_blocks, eff_blocks)
    } else {
        &[]
    };
    let cc11_slice = if !cc11_blocks.is_null() && eff_blocks > 0 && is_aligned(cc11_blocks) {
        slice::from_raw_parts(cc11_blocks, eff_blocks)
    } else {
        &[]
    };
    let out_slice = slice::from_raw_parts_mut(out_stereo, (total_frames as usize) * 2);

    render_sfz_track_safe(
        sample_slice,
        region_slice,
        event_slice,
        cc1_slice,
        cc11_slice,
        out_slice,
        total_frames,
        out_sr,
    );
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::ffi::CStr;

    #[test]
    fn test_backend_metadata() {
        assert_eq!(engine_backend_id(), 2);
        let name = unsafe { CStr::from_ptr(engine_backend_name()) }
            .to_str()
            .unwrap();
        assert_eq!(name, "rust");
    }

    #[test]
    fn test_hashes_and_crossfade() {
        for s in 0u32..512 {
            let hs = hash_signed(s);
            let hu = hash_unit(s);
            assert!((-1.0..=1.0).contains(&hs));
            assert!((0.0..=1.0).contains(&hu));
        }
        assert_eq!(calc_xf(10.0, 20.0, 40.0, -1.0, -1.0), 0.0);
        assert!((calc_xf(30.0, 20.0, 40.0, -1.0, -1.0) - 0.5).abs() < 1e-6);
        assert_eq!(calc_xf(50.0, 20.0, 40.0, -1.0, -1.0), 1.0);
        assert!((calc_xf(90.0, -1.0, -1.0, 80.0, 100.0) - 0.5).abs() < 1e-6);
    }

    #[test]
    fn test_sample_cubic_preserves_dc() {
        let dc = vec![0.42f32; 64];
        let (l, r) = sample_cubic(&dc, 32, 10.37);
        assert!((l - 0.42).abs() < 1e-5);
        assert!((r - 0.42).abs() < 1e-5);
    }

    #[test]
    fn test_render_sfz_track_synthesizes_finite_audio() {
        let sr = 48_000i32;
        let sample_frames = sr as usize;
        let mut wav = vec![0.0f32; sample_frames * 2];
        for i in 0..sample_frames {
            let t = (i as f32) / (sr as f32);
            let v = 0.5f32 * (2.0 * PI_F * 440.0 * t).sin();
            wav[i * 2] = v;
            wav[i * 2 + 1] = v * 0.95;
        }

        let sb = SampleBuf {
            data: wav.as_ptr(),
            num_frames: sr,
            sample_rate: sr,
            smpl_loop_start: -1,
            smpl_loop_end: -1,
        };
        let reg = RegionDesc {
            sample_idx: 0,
            lokey: 0,
            hikey: 127,
            pitch_keycenter: 69,
            lovel: 0,
            hivel: 127,
            seq_pos: 0,
            seq_len: 0,
            xfin_lovel: -1.0,
            xfin_hivel: -1.0,
            xfout_lovel: -1.0,
            xfout_hivel: -1.0,
            xfin_locc1: -1.0,
            xfin_hicc1: -1.0,
            xfout_locc1: -1.0,
            xfout_hicc1: -1.0,
            tune_cents: 0.0,
            transpose: 0.0,
            volume_db: 0.0,
            gain_cc1_db: 0.0,
            amp_veltrack: 100.0,
            pan: 0.0,
            offset: 0,
            ampeg_attack: 0.01,
            ampeg_vel2attack: 0.0,
            ampeg_hold: 0.0,
            ampeg_decay: 0.1,
            ampeg_sustain: 1.0,
            ampeg_release: 0.2,
            loop_mode: 2,
            loop_start: -1,
            loop_end: -1,
            cutoff_hz: 6000.0,
            cutoff_cc1_hz: 4000.0,
            fil_veltrack_hz: 1500.0,
            fil_keycenter: 60,
            fil_keytrack: 50.0,
            fil_poles: 2,
        };
        let ev = VoiceEvent {
            start_frame: 4800,
            release_frame: 28_800,
            midi_note: 69,
            velocity: 108,
            desk_detune_cents: 1.5,
            desk_pan: -0.15,
            desk_gain: 0.6,
            vib_rate_hz: 5.2,
            vib_depth_cents: 10.0,
            vib_delay_sec: 0.15,
            vib_phase0: 0.3,
            rr_index: 0,
        };

        let total_frames = sr;
        let num_blocks = ((total_frames + 63) / 64) as usize;
        let cc1 = vec![100.0f32; num_blocks];
        let cc11 = vec![118.0f32; num_blocks];
        let mut out = vec![0.0f32; (total_frames as usize) * 2];

        unsafe {
            render_sfz_track(
                &sb,
                1,
                &reg,
                1,
                &ev,
                1,
                cc1.as_ptr(),
                cc11.as_ptr(),
                num_blocks as i32,
                out.as_mut_ptr(),
                total_frames,
                sr,
            );
        }

        assert!(out.iter().all(|v| v.is_finite()));
        // Silence before note start
        assert!(out[..4800 * 2].iter().all(|&v| v == 0.0));
        let peak = out.iter().fold(0.0f32, |m, &v| m.max(v.abs()));
        assert!(peak > 0.05 && peak < 1.5, "unexpected peak={peak}");
    }

    #[test]
    fn test_asymmetric_cc_buffers_and_non_finite_params_safe() {
        let sr = 48_000i32;
        let wav = vec![0.25f32; (sr as usize) * 2];
        let sb = SampleBuf {
            data: wav.as_ptr(),
            num_frames: sr,
            sample_rate: sr,
            smpl_loop_start: -1,
            smpl_loop_end: -1,
        };
        let mut reg = RegionDesc {
            sample_idx: 0,
            lokey: 0,
            hikey: 127,
            pitch_keycenter: 69,
            lovel: 0,
            hivel: 127,
            seq_pos: 0,
            seq_len: 0,
            xfin_lovel: -1.0,
            xfin_hivel: -1.0,
            xfout_lovel: -1.0,
            xfout_hivel: -1.0,
            xfin_locc1: -1.0,
            xfin_hicc1: -1.0,
            xfout_locc1: -1.0,
            xfout_hicc1: -1.0,
            tune_cents: 0.0,
            transpose: 0.0,
            volume_db: 0.0,
            gain_cc1_db: 0.0,
            amp_veltrack: 100.0,
            pan: 0.0,
            offset: 0,
            ampeg_attack: f32::INFINITY,
            ampeg_vel2attack: 0.0,
            ampeg_hold: f32::NAN,
            ampeg_decay: 1e12,
            ampeg_sustain: 1.0,
            ampeg_release: 1e12,
            loop_mode: 2,
            loop_start: -1,
            loop_end: -1,
            cutoff_hz: 6000.0,
            cutoff_cc1_hz: 0.0,
            fil_veltrack_hz: 0.0,
            fil_keycenter: 60,
            fil_keytrack: 0.0,
            fil_poles: 1,
        };
        let ev = VoiceEvent {
            start_frame: 128,
            release_frame: 2048,
            midi_note: 69,
            velocity: 100,
            desk_detune_cents: 0.0,
            desk_pan: 0.0,
            desk_gain: 1.0,
            vib_rate_hz: f32::INFINITY,
            vib_depth_cents: 15.0,
            vib_delay_sec: 0.0,
            vib_phase0: f32::NAN,
            rr_index: 0,
        };
        let num_blocks = ((sr + 63) / 64) as usize;
        let cc1 = vec![96.0f32; num_blocks];
        let mut out = vec![0.0f32; (sr as usize) * 2];

        // Non-null cc1 with null cc11 must not panic or abort
        unsafe {
            render_sfz_track(
                &sb,
                1,
                &reg,
                1,
                &ev,
                1,
                cc1.as_ptr(),
                std::ptr::null(),
                num_blocks as i32,
                out.as_mut_ptr(),
                sr,
                sr,
            );
        }
        assert!(out.iter().all(|v| v.is_finite()));

        // Null cc1 with non-null cc11 and extreme loop/release
        reg.ampeg_attack = 0.01;
        out.fill(0.0);
        unsafe {
            render_sfz_track(
                &sb,
                1,
                &reg,
                1,
                &ev,
                1,
                std::ptr::null(),
                cc1.as_ptr(),
                num_blocks as i32,
                out.as_mut_ptr(),
                sr,
                sr,
            );
        }
        assert!(out.iter().all(|v| v.is_finite()));
    }

    #[test]
    fn test_loop_overflow_nan_sample_and_nan_cc_safety() {
        let sr = 48_000i32;
        let mut wav = vec![0.4f32; (sr as usize) * 2];
        // Inject a NaN sample early in the buffer to verify IIR filter state is not permanently poisoned
        wav[200] = f32::NAN;
        wav[201] = f32::INFINITY;

        let sb = SampleBuf {
            data: wav.as_ptr(),
            num_frames: sr,
            sample_rate: sr,
            smpl_loop_start: i32::MAX - 10,
            smpl_loop_end: 1000,
        };
        let mut reg = RegionDesc {
            sample_idx: 0,
            lokey: 0,
            hikey: 127,
            pitch_keycenter: 69,
            lovel: 0,
            hivel: 127,
            seq_pos: 0,
            seq_len: 0,
            xfin_lovel: -1.0,
            xfin_hivel: -1.0,
            xfout_lovel: -1.0,
            xfout_hivel: -1.0,
            xfin_locc1: 20.0,
            xfin_hicc1: 80.0,
            xfout_locc1: -1.0,
            xfout_hicc1: -1.0,
            tune_cents: 0.0,
            transpose: 0.0,
            volume_db: 0.0,
            gain_cc1_db: 0.0,
            amp_veltrack: 0.0,
            pan: 0.0,
            offset: 0,
            ampeg_attack: 0.005,
            ampeg_vel2attack: 0.0,
            ampeg_hold: 0.0,
            ampeg_decay: 1.0,
            ampeg_sustain: 1.0,
            ampeg_release: 0.1,
            loop_mode: 2,
            loop_start: i32::MAX - 50,
            loop_end: 1000,
            cutoff_hz: 6000.0,
            cutoff_cc1_hz: 0.0,
            fil_veltrack_hz: 0.0,
            fil_keycenter: 60,
            fil_keytrack: 0.0,
            fil_poles: 2,
        };
        let ev = VoiceEvent {
            start_frame: 0,
            release_frame: 20_000,
            midi_note: 69,
            velocity: 100,
            desk_detune_cents: 0.0,
            desk_pan: 0.0,
            desk_gain: 1.0,
            vib_rate_hz: 0.0,
            vib_depth_cents: 0.0,
            vib_delay_sec: 10.0,
            vib_phase0: 0.0,
            rr_index: i32::MAX,
        };
        let num_blocks = ((sr + 63) / 64) as usize;
        // NaN CC1 must clamp to 0.0 and produce silence under xfin_locc1=20..80
        let cc1_nan = vec![f32::NAN; num_blocks];
        let mut out = vec![0.0f32; (sr as usize) * 2];
        unsafe {
            render_sfz_track(
                &sb,
                1,
                &reg,
                1,
                &ev,
                1,
                cc1_nan.as_ptr(),
                std::ptr::null(),
                num_blocks as i32,
                out.as_mut_ptr(),
                sr,
                sr,
            );
        }
        assert!(out.iter().all(|&v| v == 0.0));

        // Valid CC1 with NaN sample must recover cleanly (non-zero finite audio after frame 400)
        reg.xfin_locc1 = -1.0;
        reg.xfin_hicc1 = -1.0;
        out.fill(0.0);
        unsafe {
            render_sfz_track(
                &sb,
                1,
                &reg,
                1,
                &ev,
                1,
                std::ptr::null(),
                std::ptr::null(),
                0,
                out.as_mut_ptr(),
                sr,
                sr,
            );
        }
        assert!(out.iter().all(|v| v.is_finite()));
        let late_peak = out[2000..10000].iter().fold(0.0f32, |m, &v| m.max(v.abs()));
        assert!(late_peak > 0.1, "IIR filter stayed poisoned after NaN sample: late_peak={late_peak}");
    }
}
