import { useCallback, useEffect, useRef, useState } from 'react'
import stats from './data/wrapped_stats.json'
import { musicPlayer } from './utils/music'
import {
  BestServersSlide,
  BestWorstSetSlide,
  ComebackChokeSlide,
  IntroSlide,
  LocationsSlide,
  LosingStreaksSlide,
  MatchDurationSlide,
  OpponentsSlide,
  OutroSlide,
  ServeStreaksSlide,
  SetTempoSlide,
  SquadSlide,
  TopPointsSlide,
  TotalsSlide,
} from './components/Slides'
import './App.css'

const SLIDE_DEFINITIONS = [
  { id: 'intro', theme: 'theme-emerald', render: (s) => <IntroSlide stats={s} /> },
  { id: 'totals', theme: 'theme-violet', render: (s) => <TotalsSlide stats={s} /> },
  { id: 'squad', theme: 'theme-ocean', render: (s) => <SquadSlide stats={s} /> },
  { id: 'opponents', theme: 'theme-teal', render: (s) => <OpponentsSlide stats={s} /> },
  { id: 'locations', theme: 'theme-lime', render: (s) => <LocationsSlide stats={s} /> },
  { id: 'top-points', theme: 'theme-sunset', render: (s) => <TopPointsSlide stats={s} /> },
  { id: 'best-servers', theme: 'theme-indigo', render: (s) => <BestServersSlide stats={s} /> },
  { id: 'serve-streaks', theme: 'theme-electric', render: (s) => <ServeStreaksSlide stats={s} /> },
  { id: 'losing-streaks', theme: 'theme-crimson', render: (s) => <LosingStreaksSlide stats={s} /> },
  { id: 'best-worst', theme: 'theme-amber', render: (s) => <BestWorstSetSlide stats={s} /> },
  { id: 'comeback-choke', theme: 'theme-magenta', render: (s) => <ComebackChokeSlide stats={s} /> },
  { id: 'tempo', theme: 'theme-cyan', render: (s) => <SetTempoSlide stats={s} /> },
  { id: 'match-duration', theme: 'theme-violet', render: (s) => <MatchDurationSlide stats={s} /> },
  {
    id: 'outro',
    theme: 'theme-emerald',
    render: (s, restart) => <OutroSlide stats={s} onRestart={restart} />,
  },
]

export default function App() {
  const [activeIndex, setActiveIndex] = useState(0)
  const containerRef = useRef(null)
  const slideRefs = useRef([])

  const scrollToSlide = useCallback((idx) => {
    const el = slideRefs.current[idx]
    if (el) {
      el.scrollIntoView({ behavior: 'smooth', block: 'start' })
    }
  }, [])

  const restart = useCallback(() => {
    scrollToSlide(0)
  }, [scrollToSlide])

  // Start background music on first user interaction (browser autoplay policy)
  useEffect(() => {
    const startOnGesture = () => {
      if (!musicPlayer.isPlaying) {
        musicPlayer.start()
      }
      window.removeEventListener('pointerdown', startOnGesture)
      window.removeEventListener('keydown', startOnGesture)
    }
    window.addEventListener('pointerdown', startOnGesture, { passive: true })
    window.addEventListener('keydown', startOnGesture, { passive: true })
    return () => {
      window.removeEventListener('pointerdown', startOnGesture)
      window.removeEventListener('keydown', startOnGesture)
      musicPlayer.stop()
    }
  }, [])

  // Track currently visible slide for vertical progress indicator
  useEffect(() => {
    const container = containerRef.current
    if (!container) return

    const observer = new IntersectionObserver(
      (entries) => {
        for (const entry of entries) {
          if (entry.isIntersecting) {
            const idx = Number(entry.target.dataset.slideIndex)
            if (!Number.isNaN(idx)) {
              setActiveIndex(idx)
            }
          }
        }
      },
      { root: container, threshold: 0.6 },
    )

    slideRefs.current.forEach((el) => {
      if (el) observer.observe(el)
    })

    return () => observer.disconnect()
  }, [])

  // Keyboard navigation
  useEffect(() => {
    const onKeyDown = (e) => {
      if (e.key === 'ArrowDown' || e.key === ' ') {
        e.preventDefault()
        scrollToSlide(Math.min(SLIDE_DEFINITIONS.length - 1, activeIndex + 1))
      } else if (e.key === 'ArrowUp') {
        e.preventDefault()
        scrollToSlide(Math.max(0, activeIndex - 1))
      }
    }
    window.addEventListener('keydown', onKeyDown)
    return () => window.removeEventListener('keydown', onKeyDown)
  }, [activeIndex, scrollToSlide])

  return (
    <div className="wrapped-root">
      {/* Vertical progress dots */}
      <nav className="progress-dots" aria-label="Voortgang verhaal">
        {SLIDE_DEFINITIONS.map((s, idx) => (
          <button
            key={s.id}
            type="button"
            className={`progress-dot ${idx === activeIndex ? 'active' : ''}`}
            onClick={() => scrollToSlide(idx)}
            aria-label={`Ga naar onderdeel ${idx + 1}`}
          />
        ))}
      </nav>

      {/* Vertical scroll-snap story */}
      <main ref={containerRef} className="story-scroll-container">
        {SLIDE_DEFINITIONS.map((slide, idx) => (
          <section
            key={slide.id}
            ref={(el) => {
              slideRefs.current[idx] = el
            }}
            data-slide-index={idx}
            className={`story-slide ${slide.theme}`}
          >
            <div className="story-card">
              <div className="slide-counter">
                {idx + 1} / {SLIDE_DEFINITIONS.length}
              </div>
              {slide.render(stats, restart)}
            </div>
          </section>
        ))}
      </main>
    </div>
  )
}
