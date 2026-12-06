import { useCallback, useEffect, useRef, useState } from 'react'
import stats from './data/wrapped_stats.json'
import { musicPlayer } from './utils/music'
import {
  BestServersSlide,
  BestWorstSetSlide,
  CalendarSlide,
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
  TeamPlayTimeSlide,
  TopPointsSlide,
  TotalsSlide,
} from './components/Slides'
import './App.css'

const SLIDE_DEFINITIONS = [
  {
    id: 'intro',
    theme: 'theme-emerald',
    render: (s, _restart, _active, musicEnabled, onToggleMusic) => (
      <IntroSlide stats={s} musicEnabled={musicEnabled} onToggleMusic={onToggleMusic} />
    ),
  },
  { id: 'calendar', theme: 'theme-violet', render: (s) => <CalendarSlide stats={s} /> },
  { id: 'totals', theme: 'theme-sunset', render: (s, _restart, active) => <TotalsSlide stats={s} active={active} /> },
  { id: 'play-time', theme: 'theme-ocean', render: (s, _restart, active) => <TeamPlayTimeSlide stats={s} active={active} /> },
  { id: 'squad', theme: 'theme-indigo', render: (s) => <SquadSlide stats={s} /> },
  { id: 'opponents', theme: 'theme-teal', render: (s) => <OpponentsSlide stats={s} /> },
  { id: 'locations', theme: 'theme-lime', render: (s) => <LocationsSlide stats={s} /> },
  { id: 'top-points', theme: 'theme-sunset', render: (s, _restart, active) => <TopPointsSlide stats={s} active={active} /> },
  { id: 'best-servers', theme: 'theme-indigo', render: (s, _restart, active) => <BestServersSlide stats={s} active={active} /> },
  { id: 'serve-streaks', theme: 'theme-electric', render: (s, _restart, active) => <ServeStreaksSlide stats={s} active={active} /> },
  { id: 'losing-streaks', theme: 'theme-crimson', render: (s, _restart, active) => <LosingStreaksSlide stats={s} active={active} /> },
  { id: 'best-worst', theme: 'theme-amber', render: (s) => <BestWorstSetSlide stats={s} /> },
  { id: 'comeback-choke', theme: 'theme-magenta', render: (s) => <ComebackChokeSlide stats={s} /> },
  { id: 'tempo', theme: 'theme-cyan', render: (s, _restart, active) => <SetTempoSlide stats={s} active={active} /> },
  { id: 'match-duration', theme: 'theme-violet', render: (s, _restart, active) => <MatchDurationSlide stats={s} active={active} /> },
  {
    id: 'outro',
    theme: 'theme-emerald',
    render: (s, restart) => <OutroSlide stats={s} onRestart={restart} />,
  },
]

export default function App() {
  const [activeIndex, setActiveIndex] = useState(0)
  const [musicEnabled, setMusicEnabled] = useState(false)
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

  const toggleMusic = () => {
    if (musicEnabled) {
      musicPlayer.stop()
      setMusicEnabled(false)
    } else {
      musicPlayer.start()
      setMusicEnabled(true)
    }
  }

  useEffect(() => () => musicPlayer.stop(), [])

  // Track currently visible slide for vertical progress indicator
  useEffect(() => {
    const container = containerRef.current
    if (!container) return

    const observer = new IntersectionObserver(
      () => {
        const rootRect = container.getBoundingClientRect()
        let mostVisibleIndex = 0
        let mostVisibleHeight = -1
        let closestTop = Number.POSITIVE_INFINITY

        slideRefs.current.forEach((element, index) => {
          if (!element) return
          const rect = element.getBoundingClientRect()
          const visibleHeight = Math.max(0, Math.min(rect.bottom, rootRect.bottom) - Math.max(rect.top, rootRect.top))
          const topDistance = Math.abs(rect.top - rootRect.top)
          if (visibleHeight > mostVisibleHeight || (visibleHeight === mostVisibleHeight && topDistance < closestTop)) {
            mostVisibleIndex = index
            mostVisibleHeight = visibleHeight
            closestTop = topDistance
          }
        })

        setActiveIndex(mostVisibleIndex)
      },
      { root: container, threshold: 0.01 },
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
            className={`story-slide ${slide.theme} ${idx === activeIndex ? 'is-active' : ''}`}
          >
            <div className="story-card">
              <div className="slide-counter">
                {idx + 1} / {SLIDE_DEFINITIONS.length}
              </div>
              {slide.render(stats, restart, idx === activeIndex, musicEnabled, toggleMusic)}
            </div>
          </section>
        ))}
      </main>
    </div>
  )
}
