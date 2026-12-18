// engine/go/dsp.go
// Angelic Concerto - Native Go Multi-Desk Symphonic SFZ DSP Engine (48 kHz Stereo Float32)
//
// Zero-dependency Go implementation matching the exact C ABI and DSP mathematics of
// `engine/rust/src/lib.rs` and `engine/orchestra_engine.cpp`:
//   - Catmull-Rom 4-point cubic resampling
//   - Equal-power sine/cosine crossfade looping (SFZ loops, WAV RIFF smpl chunks, & auto-sustain)
//   - Velocity & live CC1 dynamics crossfading + round-robin cycling
//   - Deterministic anti-machine-gun per-note micro-variation & multi-desk phase decorrelation
//   - Dynamic 1-pole / 2-pole acoustic brightness filter modulated by CC1, CC11, velocity & keytrack
//   - Delayed organic vibrato LFO bloom & concert stage balance panning

package main

import "math"

const (
	kPi     float64 = math.Pi
	kPiF    float32 = float32(math.Pi)
	kHalfPi float32 = float32(math.Pi * 0.5)
)

type goSampleBuf struct {
	data          []float32
	numFrames     int32
	sampleRate    int32
	smplLoopStart int32
	smplLoopEnd   int32
}

type goRegionDesc struct {
	sampleIdx      int32
	lokey          int32
	hikey          int32
	pitchKeycenter int32
	lovel          int32
	hivel          int32
	seqPos         int32
	seqLen         int32

	xfinLovel  float32
	xfinHivel  float32
	xfoutLovel float32
	xfoutHivel float32

	xfinLocc1  float32
	xfinHicc1  float32
	xfoutLocc1 float32
	xfoutHicc1 float32

	tuneCents   float32
	transpose   float32
	volumeDB    float32
	gainCC1DB   float32
	ampVeltrack float32
	pan         float32
	offset      int32

	ampegAttack     float32
	ampegVel2Attack float32
	ampegHold       float32
	ampegDecay      float32
	ampegSustain    float32
	ampegRelease    float32

	loopMode  int32
	loopStart int32
	loopEnd   int32

	cutoffHz     float32
	cutoffCC1Hz  float32
	filVeltrack  float32
	filKeycenter int32
	filKeytrack  float32
	filPoles     int32
}

type goVoiceEvent struct {
	startFrame      int32
	releaseFrame    int32
	midiNote        int32
	velocity        int32
	deskDetuneCents float32
	deskPan         float32
	deskGain        float32
	vibRateHz       float32
	vibDepthCents   float32
	vibDelaySec     float32
	vibPhase0       float32
	rrIndex         int32
}

func clampf(v, lo, hi float32) float32 {
	if !isFinite32(v) {
		return lo
	}
	if v < lo {
		return lo
	}
	if v > hi {
		return hi
	}
	return v
}

func sanitizeTime(v, lo, hi float32) float32 {
	if !isFinite32(v) {
		return lo
	}
	if v < lo {
		return lo
	}
	if v > hi {
		return hi
	}
	return v
}

func clampi32(v, lo, hi int32) int32 {
	if v < lo {
		return lo
	}
	if v > hi {
		return hi
	}
	return v
}

func lerpf(a, b, t float32) float32 {
	return a + t*(b-a)
}

func hashU32(x uint32) uint32 {
	x += 0x9e3779b9
	x = (x ^ (x >> 16)) * 0x85ebca6b
	x = (x ^ (x >> 13)) * 0xc2b2ae35
	return x ^ (x >> 16)
}

func hashSigned(seed uint32) float32 {
	h := hashU32(seed)
	return (float32(h&0x00FFFFFF) * (1.0 / 8388607.5)) - 1.0
}

func hashUnit(seed uint32) float32 {
	h := hashU32(seed)
	return float32(h&0x00FFFFFF) * (1.0 / 16777215.0)
}

func flushDenormal(x float32) float32 {
	if x > -1e-20 && x < 1e-20 {
		return 0.0
	}
	return x
}

func isFinite32(x float32) bool {
	f := float64(x)
	return !math.IsNaN(f) && !math.IsInf(f, 0)
}

func isFinite64(x float64) bool {
	return !math.IsNaN(x) && !math.IsInf(x, 0)
}

func sampleCubic(stereoData []float32, n int32, pos float64) (float32, float32) {
	if !isFinite64(pos) || n <= 0 || len(stereoData) < int(n)*2 {
		return 0.0, 0.0
	}
	last := n - 1
	clampedPos := pos
	if clampedPos < 0.0 {
		clampedPos = 0.0
	} else if clampedPos > float64(last) {
		clampedPos = float64(last)
	}
	i1 := int32(math.Floor(clampedPos))
	frac := float32(clampedPos - float64(i1))
	i0 := int(clampi32(i1-1, 0, last))
	ia := int(clampi32(i1, 0, last))
	i2 := int(clampi32(i1+1, 0, last))
	i3 := int(clampi32(i1+2, 0, last))

	y0L, y0R := stereoData[i0*2], stereoData[i0*2+1]
	y1L, y1R := stereoData[ia*2], stereoData[ia*2+1]
	y2L, y2R := stereoData[i2*2], stereoData[i2*2+1]
	y3L, y3R := stereoData[i3*2], stereoData[i3*2+1]

	a0L := -0.5*y0L + 1.5*y1L - 1.5*y2L + 0.5*y3L
	a1L := y0L - 2.5*y1L + 2.0*y2L - 0.5*y3L
	a2L := -0.5*y0L + 0.5*y2L
	outL := ((a0L*frac+a1L)*frac+a2L)*frac + y1L

	a0R := -0.5*y0R + 1.5*y1R - 1.5*y2R + 0.5*y3R
	a1R := y0R - 2.5*y1R + 2.0*y2R - 0.5*y3R
	a2R := -0.5*y0R + 0.5*y2R
	outR := ((a0R*frac+a1R)*frac+a2R)*frac + y1R

	return outL, outR
}

func calcXF(val, inLo, inHi, outLo, outHi float32) float32 {
	if !isFinite32(val) {
		return 0.0
	}
	g := float32(1.0)
	if isFinite32(inLo) && isFinite32(inHi) && inLo >= 0.0 && inHi > inLo {
		if val <= inLo {
			return 0.0
		}
		if val < inHi {
			g *= (val - inLo) / (inHi - inLo)
		}
	}
	if isFinite32(outLo) && isFinite32(outHi) && outLo >= 0.0 && outHi > outLo {
		if val >= outHi {
			return 0.0
		}
		if val > outLo {
			g *= (outHi - val) / (outHi - outLo)
		}
	}
	return g
}

func renderSFZTrackCore(
	samples []goSampleBuf,
	regions []goRegionDesc,
	events []goVoiceEvent,
	cc1Blocks []float32,
	cc11Blocks []float32,
	outStereo []float32,
	totalFrames int32,
	outSr int32,
) {
	numSamples := int32(len(samples))
	numCC1 := int32(len(cc1Blocks))
	numCC11 := int32(len(cc11Blocks))
	if numSamples <= 0 || len(regions) == 0 || len(events) == 0 ||
		totalFrames <= 0 || int64(totalFrames) > math.MaxInt32/2 ||
		len(outStereo) < int(totalFrames)*2 ||
		outSr <= 0 || outSr > 384000 {
		return
	}

	invOutSr := 1.0 / float64(outSr)
	invOutSrF := float32(invOutSr)
	hasCC1 := numCC1 > 0
	hasCC11 := numCC11 > 0

	for ei := range events {
		ev := &events[ei]
		if ev.startFrame >= totalFrames || ev.startFrame < 0 {
			continue
		}
		velNorm := clampf(float32(ev.velocity)/127.0, 0.01, 1.0)
		softness := (1.0 - velNorm) * (1.0 - velNorm)

		vseed := hashU32(
			uint32(ei)*73856093 ^
				uint32(ev.startFrame)*19349663 ^
				(uint32(ev.midiNote)+17)*83492791 ^
				(uint32(ev.rrIndex)+3)*2654435761,
		)
		uAtk := hashSigned(vseed ^ 0x11)
		uFlt := hashSigned(vseed ^ 0x22)
		uGain := hashSigned(vseed ^ 0x33)
		uPitch := hashSigned(vseed ^ 0x44)
		uOff := hashUnit(vseed ^ 0x55)
		uScoop := hashSigned(vseed ^ 0x66)

		isMultiDesk := ev.deskGain < 0.95

		for ri := range regions {
			reg := &regions[ri]
			if ev.midiNote < reg.lokey || ev.midiNote > reg.hikey {
				continue
			}
			if ev.velocity < reg.lovel || ev.velocity > reg.hivel {
				continue
			}
			if reg.seqLen > 1 && reg.seqPos > 0 {
				rrMod := ev.rrIndex % reg.seqLen
				if rrMod < 0 {
					rrMod += reg.seqLen
				}
				if rrMod+1 != reg.seqPos {
					continue
				}
			}
			if reg.sampleIdx < 0 || reg.sampleIdx >= numSamples {
				continue
			}
			sb := &samples[reg.sampleIdx]
			if sb.numFrames < 16 || int64(sb.numFrames) > math.MaxInt32/2 ||
				len(sb.data) < int(sb.numFrames)*2 || sb.sampleRate <= 0 || sb.sampleRate > 384000 {
				continue
			}

			velXF := calcXF(float32(ev.velocity), reg.xfinLovel, reg.xfinHivel, reg.xfoutLovel, reg.xfoutHivel)
			if velXF <= 1e-5 {
				continue
			}

			var lStart, lEnd int32 = -1, -1
			doLoop := false
			if reg.loopMode == 2 {
				if reg.loopStart >= 0 && reg.loopEnd < sb.numFrames && reg.loopEnd > reg.loopStart && (reg.loopEnd-reg.loopStart) > 512 {
					lStart = reg.loopStart
					lEnd = reg.loopEnd
					doLoop = true
				} else if sb.smplLoopStart >= 0 && sb.smplLoopEnd < sb.numFrames && sb.smplLoopEnd > sb.smplLoopStart && (sb.smplLoopEnd-sb.smplLoopStart) > 512 {
					lStart = sb.smplLoopStart
					lEnd = sb.smplLoopEnd
					doLoop = true
				}
			}
			if !doLoop && (reg.loopMode == 2 || reg.loopMode == 3) && sb.numFrames > 44100 {
				lStart = int32(float64(sb.numFrames) * 0.36)
				lEnd = int32(float64(sb.numFrames) * 0.78)
				if lEnd > lStart+8192 {
					doLoop = true
				}
			}
			var xfadeLen int32
			if doLoop {
				xfadeLen = (lEnd - lStart) / 4
				if xfadeLen > 3072 {
					xfadeLen = 3072
				}
			}

			oneShot := reg.loopMode == 1
			isSustained := !oneShot && (doLoop || reg.ampegSustain > 0.35)

			microPitchCents := float32(0.0)
			if !oneShot || math.Abs(float64(ev.deskDetuneCents)) > 1e-4 {
				if isSustained {
					microPitchCents = 1.15 * uPitch
				} else {
					microPitchCents = 0.75 * uPitch
				}
			}
			semitones := float64(int64(ev.midiNote)-int64(reg.pitchKeycenter)) +
				float64(reg.transpose) +
				float64(reg.tuneCents+ev.deskDetuneCents+microPitchCents)/100.0
			baseRatio := math.Pow(2.0, semitones/12.0) * (float64(sb.sampleRate) * invOutSr)
			if !isFinite64(baseRatio) || baseRatio <= 1e-4 || baseRatio > 32.0 {
				continue
			}

			baseOffset := clampi32(reg.offset, 0, sb.numFrames-2)
			var deskOff int32
			if isSustained && isMultiDesk {
				safeEnd := sb.numFrames - 8192
				if doLoop {
					safeEnd = lEnd - xfadeLen - 2048
				}
				if safeEnd < baseOffset {
					safeEnd = baseOffset
				}
				avail := safeEnd - baseOffset
				if avail > 4096 {
					maxOffSec := float32(0.012)
					if doLoop {
						maxOffSec = 0.055
					}
					deskSlot := ev.rrIndex % 3
					if deskSlot < 0 {
						deskSlot += 3
					}
					fracOff := float32(0.22) + 0.78*uOff
					if deskSlot == 0 {
						fracOff = 0.08 * uOff
					}
					desired := int32(fracOff * maxOffSec * float32(sb.sampleRate))
					deskOff = clampi32(desired, 0, avail/4)
				}
			}
			startPos := baseOffset + deskOff
			if startPos > sb.numFrames-2 {
				startPos = sb.numFrames - 2
			}
			pos := float64(startPos)

			rawAtk := sanitizeTime(reg.ampegAttack+reg.ampegVel2Attack*velNorm, 0.002, 60.0)
			var atkS float32
			if isSustained {
				atkS = sanitizeTime((rawAtk+softness*0.042)*(1.0+0.14*uAtk), 0.004, 60.0)
			} else {
				atkS = sanitizeTime((rawAtk+softness*0.009)*(1.0+0.10*uAtk), 0.002, 60.0)
			}
			if deskOff > 64 && atkS < 0.014 {
				atkS = 0.014
			}
			holdS := sanitizeTime(reg.ampegHold, 0.0, 60.0)
			decS := sanitizeTime(reg.ampegDecay, 0.005, 120.0)
			susLvl := clampf(reg.ampegSustain, 0.0, 1.0)
			relS := sanitizeTime(reg.ampegRelease, 0.02, 120.0)

			atkFrames := int32(float64(atkS) * float64(outSr))
			if atkFrames < 1 {
				atkFrames = 1
			}
			holdFrames := int32(float64(holdS) * float64(outSr))
			if holdFrames < 0 {
				holdFrames = 0
			}
			decFrames := int32(float64(decS) * float64(outSr))
			if decFrames < 1 {
				decFrames = 1
			}
			relFrames := int32(float64(relS) * float64(outSr))
			if relFrames < 1 {
				relFrames = 1
			}
			atkCurveBlend := clampf(0.65*softness, 0.0, 0.85)
			if isSustained {
				atkCurveBlend = clampf(0.25+0.75*softness, 0.0, 1.0)
			}

			veltrackFrac := clampf(reg.ampVeltrack/100.0, 0.0, 1.0)
			velAmp := lerpf(1.0, velNorm*velNorm, veltrackFrac)
			touchVar := 1.0 + 0.035*uGain
			baseGain := float32(math.Pow(10.0, float64(reg.volumeDB)/20.0)) * velAmp * velXF * ev.deskGain * touchVar
			if !isFinite32(baseGain) || baseGain <= 1e-8 {
				continue
			}

			totalPan := clampf(reg.pan+ev.deskPan, -1.0, 1.0)
			panL := float32(1.0)
			if totalPan > 0.0 {
				panL = 1.0 - 0.62*totalPan
			}
			panR := float32(1.0)
			if totalPan < 0.0 {
				panR = 1.0 + 0.62*totalPan
			}
			panNorm := float32(1.0 / math.Sqrt(float64(0.5*(panL*panL+panR*panR))))
			panL *= panNorm
			panR *= panNorm

			hasSFZFilter := reg.cutoffHz > 10.0
			var lp1L, lp1R, lp2L, lp2R float32
			keytrackMult := float32(1.0)
			if hasSFZFilter && reg.filKeytrack != 0.0 {
				ktSemi := float64(int64(ev.midiNote)-int64(reg.filKeycenter)) * (float64(reg.filKeytrack) / 100.0)
				keytrackMult = clampf(float32(math.Pow(2.0, ktSemi/12.0)), 0.125, 8.0)
			}
			noteBrightVar := float32(1.0) + 0.11*uFlt
			if hasSFZFilter {
				noteBrightVar = 1.0 + 0.09*uFlt
			}
			transTilt := (velNorm - 0.62) * 0.24
			if isSustained {
				transTilt = (velNorm - 0.62) * 0.34
			}
			onsetScoopCents := 0.0
			if isSustained && ev.vibDepthCents >= 8.0 {
				onsetScoopCents = float64(uScoop) * 2.0
			}

			relFrame64 := int64(totalFrames)
			if !oneShot {
				relFrame64 = int64(ev.releaseFrame)
				if relFrame64 < int64(ev.startFrame)+1 {
					relFrame64 = int64(ev.startFrame) + 1
				}
			}
			relFrame := totalFrames
			if relFrame64 < int64(totalFrames) {
				relFrame = int32(relFrame64)
			}
			inRelease := false
			var relAge int32
			env := float32(0.0)
			relStartEnv := float32(1.0)

			maxEnd := totalFrames
			if !oneShot {
				endCand := relFrame64 + int64(relFrames) + 64
				if endCand < int64(maxEnd) {
					maxEnd = int32(endCand)
				}
			}
			atkPlusHold := int64(atkFrames) + int64(holdFrames)

			var lastBlk int32 = -1
			cc1Norm := float32(0.75)
			cc11Norm := float32(0.90)
			cc1XF := float32(1.0)
			cc1Gain := float32(1.0)
			exprGain := float32(1.0)
			lpA := float32(1.0)

			for f := ev.startFrame; f < maxEnd; f++ {
				age := f - ev.startFrame

				if !oneShot && !inRelease && f >= relFrame {
					inRelease = true
					relAge = 0
					relStartEnv = env
				}

				if !inRelease {
					if age < atkFrames {
						t := float32(age) / float32(atkFrames)
						convex := t * (2.0 - t)
						sCurve := t * t * (3.0 - 2.0*t)
						env = lerpf(convex, sCurve, atkCurveBlend)
					} else if int64(age) < atkPlusHold {
						env = 1.0
					} else if susLvl < 0.999 {
						td := float32(int64(age)-atkPlusHold) / float32(decFrames)
						env = lerpf(susLvl, 1.0, float32(math.Exp(float64(-3.5*td))))
					} else {
						env = 1.0
					}
				} else {
					tr := float32(relAge) / float32(relFrames)
					if tr >= 1.0 {
						break
					}
					env = relStartEnv * float32(math.Exp(float64(-5.0*tr))) * (1.0 - tr*tr*tr)
					relAge++
					if env < 1e-5 {
						break
					}
				}

				blk := int32(0)
				if hasCC1 || hasCC11 {
					blk = f >> 6
				}
				if blk != lastBlk {
					lastBlk = blk
					rawCC1 := float32(96.0)
					if hasCC1 {
						rawCC1 = cc1Blocks[clampi32(blk, 0, numCC1-1)]
					}
					rawCC11 := float32(116.0)
					if hasCC11 {
						rawCC11 = cc11Blocks[clampi32(blk, 0, numCC11-1)]
					}
					cc1Val := clampf(rawCC1, 0.0, 127.0)
					cc11Val := clampf(rawCC11, 0.0, 127.0)
					cc1Norm = cc1Val / 127.0
					cc11Norm = cc11Val / 127.0
					cc1XF = calcXF(cc1Val, reg.xfinLocc1, reg.xfinHicc1, reg.xfoutLocc1, reg.xfoutHicc1)
					safeGainCC1DB := clampf(reg.gainCC1DB, -144.0, 48.0)
					if safeGainCC1DB != 0.0 {
						cc1Gain = float32(math.Pow(10.0, float64(safeGainCC1DB*cc1Norm)/20.0))
					} else {
						cc1Gain = 1.0
					}
					exprGain = 0.15 + 0.85*float32(math.Pow(float64(cc11Norm), 1.25))
				}

				totalGain := baseGain * env * cc1XF * cc1Gain * exprGain

				curRatio := baseRatio
				tSec := float64(age) * invOutSr
				if onsetScoopCents != 0.0 && tSec < 0.16 {
					scoopC := onsetScoopCents * math.Exp(-tSec*28.0)
					curRatio *= math.Pow(2.0, scoopC/1200.0)
				}
				if ev.vibDepthCents > 0.01 && tSec > float64(ev.vibDelaySec) {
					ramp := (tSec - float64(ev.vibDelaySec)) / 0.45
					if ramp > 1.0 {
						ramp = 1.0
					}
					vibC := float64(ev.vibDepthCents) * ramp * (0.65 + 0.35*float64(cc1Norm)) *
						math.Sin(2.0*kPi*float64(ev.vibRateHz)*tSec+float64(ev.vibPhase0))
					curRatio *= math.Pow(2.0, vibC/1200.0)
				}

				if !isFinite64(curRatio) || curRatio < 0.0 {
					curRatio = baseRatio
				}

				if doLoop && isFinite64(pos) && pos >= float64(lEnd) {
					wrapStart := float64(lStart + xfadeLen)
					loopLen := float64(lEnd - (lStart + xfadeLen))
					if loopLen > 1.0 {
						pos = wrapStart + math.Mod(pos-wrapStart, loopLen)
					} else {
						pos = float64(lStart) + math.Mod(pos-float64(lStart), float64(lEnd-lStart))
					}
				}
				if !isFinite64(pos) || pos >= float64(sb.numFrames-2) || pos < 0.0 {
					break
				}

				sL, sR := sampleCubic(sb.data, sb.numFrames, pos)

				if doLoop && xfadeLen > 0 && pos >= float64(lEnd-xfadeLen) {
					alpha := clampf(float32((pos-float64(lEnd-xfadeLen))/float64(xfadeLen)), 0.0, 1.0)
					wOut := float32(math.Cos(float64(alpha * kHalfPi)))
					wIn := float32(math.Sin(float64(alpha * kHalfPi)))
					posIn := float64(lStart) + (pos - float64(lEnd-xfadeLen))
					iL, iR := sampleCubic(sb.data, sb.numFrames, posIn)
					sL = sL*wOut + iL*wIn
					sR = sR*wOut + iR*wIn
				} else if !doLoop && pos > float64(sb.numFrames-130) {
					rem := float32(float64(sb.numFrames-2)-pos) * (1.0 / 128.0)
					endFade := clampf(rem, 0.0, 1.0)
					sL *= endFade
					sR *= endFade
				}

				pos += curRatio

				if (age & 7) == 0 {
					transEnv := float32(0.0)
					if age < 12000 {
						transEnv = float32(math.Exp(float64(-float32(age) * invOutSrF * 22.0)))
					}
					transBright := 1.0 + transEnv*transTilt
					var fc float32
					if hasSFZFilter {
						baseFC := (reg.cutoffHz + reg.cutoffCC1Hz*cc1Norm + reg.filVeltrack*velNorm) * keytrackMult
						fc = clampf(baseFC*(0.72+0.28*cc11Norm)*noteBrightVar*transBright, 380.0, 20500.0)
					} else {
						fc = clampf((5600.0+13200.0*velNorm)*(0.84+0.16*cc11Norm)*noteBrightVar*transBright, 1200.0, 20500.0)
					}
					lpA = 1.0 - float32(math.Exp(float64(-2.0*kPiF*fc*invOutSrF)))
				}

				if !isFinite32(sL) {
					sL = 0.0
				}
				if !isFinite32(sR) {
					sR = 0.0
				}

				lp1L = flushDenormal(lerpf(lp1L, sL, lpA))
				lp1R = flushDenormal(lerpf(lp1R, sR, lpA))
				if hasSFZFilter && reg.filPoles >= 2 {
					lp2L = flushDenormal(lerpf(lp2L, lp1L, lpA))
					lp2R = flushDenormal(lerpf(lp2R, lp1R, lpA))
					sL = lp2L
					sR = lp2R
				} else {
					sL = lp1L
					sR = lp1R
				}

				oL := sL * totalGain * panL
				oR := sR * totalGain * panR
				if isFinite32(oL) && isFinite32(oR) {
					idx := int(f) * 2
					outStereo[idx] += oL
					outStereo[idx+1] += oR
				}
			}
		}
	}
}
