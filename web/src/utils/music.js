/**
 * Lightweight Web Audio API background synth loop for Wrapped.
 * Requires no external audio files and works cleanly on GitHub Pages.
 */

class WrappedMusicPlayer {
  constructor() {
    this.ctx = null
    this.masterGain = null
    this.timerId = null
    this.isPlaying = false
    this.startRequest = 0
    this.step = 0
  }

  _ensureContext() {
    if (!this.ctx) {
      const AudioCtx = window.AudioContext || window.webkitAudioContext
      if (!AudioCtx) return false
      this.ctx = new AudioCtx()
      this.masterGain = this.ctx.createGain()
      this.masterGain.gain.value = 0.14
      this.masterGain.connect(this.ctx.destination)
    }
    return true
  }

  _playNote(freq, duration, type = 'triangle', volume = 0.25) {
    if (!this.ctx || !this.masterGain) return
    const now = this.ctx.currentTime
    const osc = this.ctx.createOscillator()
    const gain = this.ctx.createGain()

    osc.type = type
    osc.frequency.setValueAtTime(freq, now)

    gain.gain.setValueAtTime(0.0001, now)
    gain.gain.exponentialRampToValueAtTime(volume, now + 0.03)
    gain.gain.exponentialRampToValueAtTime(0.0001, now + duration)

    osc.connect(gain)
    gain.connect(this.masterGain)

    osc.start(now)
    osc.stop(now + duration + 0.02)
  }

  start() {
    if (!this._ensureContext()) return
    if (this.isPlaying) {
      if (this.ctx.state !== 'running') this.ctx.resume().catch(() => {})
      return
    }

    const request = ++this.startRequest
    const beginPlayback = () => {
      if (request !== this.startRequest || this.isPlaying || this.ctx?.state !== 'running') return

      // Upbeat 4-bar chord progression (C - G - Am - F) in Hz
      const chords = [
        [261.63, 329.63, 392.0], // C
        [196.0, 246.94, 293.66], // G
        [220.0, 261.63, 329.63], // Am
        [174.61, 220.0, 261.63], // F
      ]
      const arpPattern = [0, 1, 2, 1, 2, 1, 0, 2]

      this.isPlaying = true
      const tick = () => {
        if (!this.isPlaying) return
        const chordIdx = Math.floor(this.step / 8) % chords.length
        const noteIdx = arpPattern[this.step % 8]
        const chord = chords[chordIdx]

        // Warm bass/pad on the downbeat of each bar
        if (this.step % 8 === 0) {
          this._playNote(chord[0] / 2, 1.45, 'sine', 0.35)
          this._playNote(chord[1], 1.2, 'sine', 0.12)
        }

        // Gentle upbeat plucky synth
        this._playNote(chord[noteIdx] * 2, 0.28, 'triangle', 0.14)
        this.step += 1
      }

      tick()
      this.timerId = window.setInterval(tick, 220)
    }

    if (this.ctx.state === 'running') {
      beginPlayback()
    } else {
      this.ctx.resume().then(beginPlayback).catch(() => {})
    }
  }

  stop() {
    this.startRequest += 1
    this.isPlaying = false
    if (this.timerId !== null) {
      window.clearInterval(this.timerId)
      this.timerId = null
    }
  }
}

export const musicPlayer = new WrappedMusicPlayer()
