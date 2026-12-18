package main

import (
	"math"
	"testing"
)

func TestHashesAndCrossfade(t *testing.T) {
	for s := uint32(0); s < 512; s++ {
		hs := hashSigned(s)
		hu := hashUnit(s)
		if hs < -1.0 || hs > 1.0 {
			t.Fatalf("hashSigned(%d) out of range: %v", s, hs)
		}
		if hu < 0.0 || hu > 1.0 {
			t.Fatalf("hashUnit(%d) out of range: %v", s, hu)
		}
	}
	if got := calcXF(10.0, 20.0, 40.0, -1.0, -1.0); got != 0.0 {
		t.Fatalf("expected 0.0, got %v", got)
	}
	if got := calcXF(30.0, 20.0, 40.0, -1.0, -1.0); math.Abs(float64(got-0.5)) > 1e-6 {
		t.Fatalf("expected 0.5, got %v", got)
	}
	if got := calcXF(50.0, 20.0, 40.0, -1.0, -1.0); got != 1.0 {
		t.Fatalf("expected 1.0, got %v", got)
	}
	if got := calcXF(90.0, -1.0, -1.0, 80.0, 100.0); math.Abs(float64(got-0.5)) > 1e-6 {
		t.Fatalf("expected 0.5, got %v", got)
	}
}

func TestSampleCubicPreservesDC(t *testing.T) {
	dc := make([]float32, 64)
	for i := range dc {
		dc[i] = 0.42
	}
	l, r := sampleCubic(dc, 32, 10.37)
	if math.Abs(float64(l-0.42)) > 1e-5 || math.Abs(float64(r-0.42)) > 1e-5 {
		t.Fatalf("expected (0.42, 0.42), got (%v, %v)", l, r)
	}
}

func TestRenderSFZTrackCoreSynthesizesFiniteAudio(t *testing.T) {
	const sr int32 = 48000
	wav := make([]float32, int(sr)*2)
	for i := 0; i < int(sr); i++ {
		sec := float64(i) / float64(sr)
		v := float32(0.5 * math.Sin(2.0*math.Pi*440.0*sec))
		wav[i*2] = v
		wav[i*2+1] = v * 0.95
	}

	samples := []goSampleBuf{{
		data:          wav,
		numFrames:     sr,
		sampleRate:    sr,
		smplLoopStart: -1,
		smplLoopEnd:   -1,
	}}
	regions := []goRegionDesc{{
		sampleIdx:      0,
		lokey:          0,
		hikey:          127,
		pitchKeycenter: 69,
		lovel:          0,
		hivel:          127,
		xfinLovel:      -1,
		xfinHivel:      -1,
		xfoutLovel:     -1,
		xfoutHivel:     -1,
		xfinLocc1:      -1,
		xfinHicc1:      -1,
		xfoutLocc1:     -1,
		xfoutHicc1:     -1,
		ampVeltrack:    100,
		ampegAttack:    0.01,
		ampegDecay:     0.1,
		ampegSustain:   1.0,
		ampegRelease:   0.2,
		loopMode:       2,
		loopStart:      -1,
		loopEnd:        -1,
		cutoffHz:       6000,
		cutoffCC1Hz:    4000,
		filVeltrack:    1500,
		filKeycenter:   60,
		filKeytrack:    50,
		filPoles:       2,
	}}
	events := []goVoiceEvent{{
		startFrame:      4800,
		releaseFrame:    28800,
		midiNote:        69,
		velocity:        108,
		deskDetuneCents: 1.5,
		deskPan:         -0.15,
		deskGain:        0.6,
		vibRateHz:       5.2,
		vibDepthCents:   10.0,
		vibDelaySec:     0.15,
		vibPhase0:       0.3,
		rrIndex:         0,
	}}

	numBlocks := int((sr + 63) / 64)
	cc1 := make([]float32, numBlocks)
	cc11 := make([]float32, numBlocks)
	for i := 0; i < numBlocks; i++ {
		cc1[i] = 100
		cc11[i] = 118
	}
	out := make([]float32, int(sr)*2)
	renderSFZTrackCore(samples, regions, events, cc1, cc11, out, sr, sr)

	var peak float32
	for i, v := range out {
		if !isFinite32(v) {
			t.Fatalf("non-finite sample at %d: %v", i, v)
		}
		if i < 4800*2 && v != 0.0 {
			t.Fatalf("expected silence before note onset at %d, got %v", i, v)
		}
		av := float32(math.Abs(float64(v)))
		if av > peak {
			peak = av
		}
	}
	if peak <= 0.05 || peak >= 1.5 {
		t.Fatalf("unexpected peak=%v", peak)
	}
}

func TestAsymmetricCCBuffersAndNonFiniteParamsSafe(t *testing.T) {
	const sr int32 = 48000
	wav := make([]float32, int(sr)*2)
	for i := range wav {
		wav[i] = 0.25
	}
	samples := []goSampleBuf{{
		data:          wav,
		numFrames:     sr,
		sampleRate:    sr,
		smplLoopStart: -1,
		smplLoopEnd:   -1,
	}}
	regions := []goRegionDesc{{
		sampleIdx:      0,
		lokey:          0,
		hikey:          127,
		pitchKeycenter: 69,
		lovel:          0,
		hivel:          127,
		xfinLovel:      -1,
		xfinHivel:      -1,
		xfoutLovel:     -1,
		xfoutHivel:     -1,
		xfinLocc1:      -1,
		xfinHicc1:      -1,
		xfoutLocc1:     -1,
		xfoutHicc1:     -1,
		ampVeltrack:    100,
		ampegAttack:    float32(math.Inf(1)),
		ampegHold:      float32(math.NaN()),
		ampegDecay:     1e12,
		ampegSustain:   1.0,
		ampegRelease:   1e12,
		loopMode:       2,
		loopStart:      -1,
		loopEnd:        -1,
		cutoffHz:       6000,
		filKeycenter:   60,
		filPoles:       1,
	}}
	events := []goVoiceEvent{{
		startFrame:    128,
		releaseFrame:  2048,
		midiNote:      69,
		velocity:      100,
		deskGain:      1.0,
		vibRateHz:     float32(math.Inf(1)),
		vibDepthCents: 15.0,
		vibDelaySec:   0.0,
		vibPhase0:     float32(math.NaN()),
	}}

	numBlocks := int((sr + 63) / 64)
	cc1 := make([]float32, numBlocks)
	for i := range cc1 {
		cc1[i] = 96
	}
	out := make([]float32, int(sr)*2)
	renderSFZTrackCore(samples, regions, events, cc1, nil, out, sr, sr)
	for i, v := range out {
		if !isFinite32(v) {
			t.Fatalf("non-finite sample at %d with nil cc11: %v", i, v)
		}
	}

	out = make([]float32, int(sr)*2)
	renderSFZTrackCore(samples, regions, events, nil, cc1, out, sr, sr)
	for i, v := range out {
		if !isFinite32(v) {
			t.Fatalf("non-finite sample at %d with nil cc1: %v", i, v)
		}
	}
}

func TestLoopOverflowNaNSampleAndNaNCCSafety(t *testing.T) {
	const sr int32 = 48000
	wav := make([]float32, int(sr)*2)
	for i := range wav {
		wav[i] = 0.4
	}
	wav[200] = float32(math.NaN())
	wav[201] = float32(math.Inf(1))

	samples := []goSampleBuf{{
		data:          wav,
		numFrames:     sr,
		sampleRate:    sr,
		smplLoopStart: math.MaxInt32 - 10,
		smplLoopEnd:   1000,
	}}
	regions := []goRegionDesc{{
		sampleIdx:      0,
		lokey:          0,
		hikey:          127,
		pitchKeycenter: 69,
		lovel:          0,
		hivel:          127,
		xfinLovel:      -1,
		xfinHivel:      -1,
		xfoutLovel:     -1,
		xfoutHivel:     -1,
		xfinLocc1:      20,
		xfinHicc1:      80,
		xfoutLocc1:     -1,
		xfoutHicc1:     -1,
		ampVeltrack:    0,
		ampegAttack:    0.005,
		ampegDecay:     1.0,
		ampegSustain:   1.0,
		ampegRelease:   0.1,
		loopMode:       2,
		loopStart:      math.MaxInt32 - 50,
		loopEnd:        1000,
		cutoffHz:       6000,
		filKeycenter:   60,
		filPoles:       2,
	}}
	events := []goVoiceEvent{{
		startFrame:   0,
		releaseFrame: 20000,
		midiNote:     69,
		velocity:     100,
		deskGain:     1.0,
		vibDelaySec:  10.0,
		rrIndex:      math.MaxInt32,
	}}

	numBlocks := int((sr + 63) / 64)
	cc1NaN := make([]float32, numBlocks)
	for i := range cc1NaN {
		cc1NaN[i] = float32(math.NaN())
	}
	out := make([]float32, int(sr)*2)
	renderSFZTrackCore(samples, regions, events, cc1NaN, nil, out, sr, sr)
	for i, v := range out {
		if v != 0.0 {
			t.Fatalf("expected silence on NaN CC1 with xfin_locc1=20..80, got %v at %d", v, i)
		}
	}

	regions[0].xfinLocc1 = -1
	regions[0].xfinHicc1 = -1
	out = make([]float32, int(sr)*2)
	renderSFZTrackCore(samples, regions, events, nil, nil, out, sr, sr)
	var latePeak float32
	for i, v := range out {
		if !isFinite32(v) {
			t.Fatalf("non-finite sample at %d: %v", i, v)
		}
		if i >= 2000 && i < 10000 {
			av := float32(math.Abs(float64(v)))
			if av > latePeak {
				latePeak = av
			}
		}
	}
	if latePeak <= 0.1 {
		t.Fatalf("IIR filter stayed poisoned after NaN sample: latePeak=%v", latePeak)
	}
}
