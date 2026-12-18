// engine/go/engine.go
// CGO C-ABI shim for Angelic Concerto's native Go SFZ DSP engine (`-buildmode=c-shared`).

package main

/*
#include <stdint.h>

typedef struct {
    const float* data;
    int32_t num_frames;
    int32_t sample_rate;
    int32_t smpl_loop_start;
    int32_t smpl_loop_end;
} SampleBuf;

typedef struct {
    int32_t sample_idx;
    int32_t lokey;
    int32_t hikey;
    int32_t pitch_keycenter;
    int32_t lovel;
    int32_t hivel;
    int32_t seq_pos;
    int32_t seq_len;

    float xfin_lovel;
    float xfin_hivel;
    float xfout_lovel;
    float xfout_hivel;

    float xfin_locc1;
    float xfin_hicc1;
    float xfout_locc1;
    float xfout_hicc1;

    float tune_cents;
    float transpose;
    float volume_db;
    float gain_cc1_db;
    float amp_veltrack;
    float pan;
    int32_t offset;

    float ampeg_attack;
    float ampeg_vel2attack;
    float ampeg_hold;
    float ampeg_decay;
    float ampeg_sustain;
    float ampeg_release;

    int32_t loop_mode;
    int32_t loop_start;
    int32_t loop_end;

    float cutoff_hz;
    float cutoff_cc1_hz;
    float fil_veltrack_hz;
    int32_t fil_keycenter;
    float fil_keytrack;
    int32_t fil_poles;
} RegionDesc;

typedef struct {
    int32_t start_frame;
    int32_t release_frame;
    int32_t midi_note;
    int32_t velocity;
    float desk_detune_cents;
    float desk_pan;
    float desk_gain;
    float vib_rate_hz;
    float vib_depth_cents;
    float vib_delay_sec;
    float vib_phase0;
    int32_t rr_index;
} VoiceEvent;

static inline const char* go_backend_name_cstr(void) {
    return "go";
}
*/
import "C"

import (
	"math"
	"unsafe"
)

//export engine_backend_id
func engine_backend_id() C.int32_t {
	return 3
}

//export engine_backend_name
func engine_backend_name() *C.char {
	return C.go_backend_name_cstr()
}

const (
	maxFFISamples = 65536
	maxFFIRegions = 262144
	maxFFIEvents  = 2000000
)

//export render_sfz_track
func render_sfz_track(
	samples *C.SampleBuf,
	numSamples C.int32_t,
	regions *C.RegionDesc,
	numRegions C.int32_t,
	events *C.VoiceEvent,
	numEvents C.int32_t,
	cc1Blocks *C.float,
	cc11Blocks *C.float,
	numBlocks C.int32_t,
	outStereo *C.float,
	totalFrames C.int32_t,
	outSr C.int32_t,
) {
	if samples == nil || regions == nil || events == nil || outStereo == nil ||
		numSamples <= 0 || int(numSamples) > maxFFISamples ||
		numRegions <= 0 || int(numRegions) > maxFFIRegions ||
		numEvents <= 0 || int(numEvents) > maxFFIEvents ||
		totalFrames <= 0 || int64(totalFrames) > math.MaxInt32/2 ||
		outSr <= 0 || outSr > 384000 {
		return
	}

	cSamples := unsafe.Slice(samples, int(numSamples))
	goSamples := make([]goSampleBuf, len(cSamples))
	for i := range cSamples {
		s := &cSamples[i]
		var dataSlice []float32
		if s.data != nil && s.num_frames > 0 && int64(s.num_frames) <= math.MaxInt32/2 {
			dataSlice = unsafe.Slice((*float32)(unsafe.Pointer(s.data)), int(s.num_frames)*2)
		}
		goSamples[i] = goSampleBuf{
			data:          dataSlice,
			numFrames:     int32(s.num_frames),
			sampleRate:    int32(s.sample_rate),
			smplLoopStart: int32(s.smpl_loop_start),
			smplLoopEnd:   int32(s.smpl_loop_end),
		}
	}

	cRegions := unsafe.Slice(regions, int(numRegions))
	goRegions := make([]goRegionDesc, len(cRegions))
	for i := range cRegions {
		r := &cRegions[i]
		goRegions[i] = goRegionDesc{
			sampleIdx:       int32(r.sample_idx),
			lokey:           int32(r.lokey),
			hikey:           int32(r.hikey),
			pitchKeycenter:  int32(r.pitch_keycenter),
			lovel:           int32(r.lovel),
			hivel:           int32(r.hivel),
			seqPos:          int32(r.seq_pos),
			seqLen:          int32(r.seq_len),
			xfinLovel:       float32(r.xfin_lovel),
			xfinHivel:       float32(r.xfin_hivel),
			xfoutLovel:      float32(r.xfout_lovel),
			xfoutHivel:      float32(r.xfout_hivel),
			xfinLocc1:       float32(r.xfin_locc1),
			xfinHicc1:       float32(r.xfin_hicc1),
			xfoutLocc1:      float32(r.xfout_locc1),
			xfoutHicc1:      float32(r.xfout_hicc1),
			tuneCents:       float32(r.tune_cents),
			transpose:       float32(r.transpose),
			volumeDB:        float32(r.volume_db),
			gainCC1DB:       float32(r.gain_cc1_db),
			ampVeltrack:     float32(r.amp_veltrack),
			pan:             float32(r.pan),
			offset:          int32(r.offset),
			ampegAttack:     float32(r.ampeg_attack),
			ampegVel2Attack: float32(r.ampeg_vel2attack),
			ampegHold:       float32(r.ampeg_hold),
			ampegDecay:      float32(r.ampeg_decay),
			ampegSustain:    float32(r.ampeg_sustain),
			ampegRelease:    float32(r.ampeg_release),
			loopMode:        int32(r.loop_mode),
			loopStart:       int32(r.loop_start),
			loopEnd:         int32(r.loop_end),
			cutoffHz:        float32(r.cutoff_hz),
			cutoffCC1Hz:     float32(r.cutoff_cc1_hz),
			filVeltrack:     float32(r.fil_veltrack_hz),
			filKeycenter:    int32(r.fil_keycenter),
			filKeytrack:     float32(r.fil_keytrack),
			filPoles:        int32(r.fil_poles),
		}
	}

	cEvents := unsafe.Slice(events, int(numEvents))
	goEvents := make([]goVoiceEvent, len(cEvents))
	for i := range cEvents {
		e := &cEvents[i]
		goEvents[i] = goVoiceEvent{
			startFrame:      int32(e.start_frame),
			releaseFrame:    int32(e.release_frame),
			midiNote:        int32(e.midi_note),
			velocity:        int32(e.velocity),
			deskDetuneCents: float32(e.desk_detune_cents),
			deskPan:         float32(e.desk_pan),
			deskGain:        float32(e.desk_gain),
			vibRateHz:       float32(e.vib_rate_hz),
			vibDepthCents:   float32(e.vib_depth_cents),
			vibDelaySec:     float32(e.vib_delay_sec),
			vibPhase0:       float32(e.vib_phase0),
			rrIndex:         int32(e.rr_index),
		}
	}

	maxNeededBlocks := int(int64(totalFrames)>>6 + 2)
	effBlocks := int(numBlocks)
	if effBlocks > maxNeededBlocks {
		effBlocks = maxNeededBlocks
	}
	var cc1Slice, cc11Slice []float32
	if cc1Blocks != nil && effBlocks > 0 {
		cc1Slice = unsafe.Slice((*float32)(unsafe.Pointer(cc1Blocks)), effBlocks)
	}
	if cc11Blocks != nil && effBlocks > 0 {
		cc11Slice = unsafe.Slice((*float32)(unsafe.Pointer(cc11Blocks)), effBlocks)
	}
	outSlice := unsafe.Slice((*float32)(unsafe.Pointer(outStereo)), int(totalFrames)*2)

	renderSFZTrackCore(
		goSamples,
		goRegions,
		goEvents,
		cc1Slice,
		cc11Slice,
		outSlice,
		int32(totalFrames),
		int32(outSr),
	)
}

func main() {}
