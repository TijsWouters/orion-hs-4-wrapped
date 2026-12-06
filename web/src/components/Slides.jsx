import { useEffect, useState } from 'react'
import { PlayerAvatar } from './PlayerAvatar'

const defaultNumberFormat = (value) => Math.round(value).toLocaleString('nl-NL')

function CountUp({ value, active, format = defaultNumberFormat }) {
  const [current, setCurrent] = useState(0)
  const finalValue = format(value)

  useEffect(() => {
    if (!active) {
      setCurrent(value)
      return undefined
    }

    const duration = 1700
    let frameId
    let startTime
    setCurrent(0)

    const tick = (timestamp) => {
      if (startTime === undefined) startTime = timestamp
      const progress = Math.min((timestamp - startTime) / duration, 1)
      const eased = 1 - (1 - progress) ** 4
      setCurrent(value * eased)
      if (progress < 1) frameId = requestAnimationFrame(tick)
    }

    frameId = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(frameId)
  }, [active, value, format])

  return <span className="count-up" aria-label={finalValue}>{format(current)}</span>
}

function formatPlayTime(seconds) {
  const totalSeconds = Math.round(seconds)
  const hours = Math.floor(totalSeconds / 3600)
  const minutes = Math.floor((totalSeconds % 3600) / 60)
  const remainingSeconds = totalSeconds % 60
  const formattedSeconds = String(remainingSeconds).padStart(2, '0')
  if (hours > 0) {
    return `${hours}h ${String(minutes).padStart(2, '0')}m ${formattedSeconds}s`
  }
  return `${minutes}m ${formattedSeconds}s`
}

const formatPercent = (value) => `${Number(value).toLocaleString('nl-NL', { minimumFractionDigits: 1, maximumFractionDigits: 1 })}%`
const formatTempo = (value) => Number(value).toLocaleString('nl-NL', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
const revealStyle = (index) => ({ '--reveal-delay': `${Math.min(index, 12) * 42}ms` })

export function IntroSlide({ stats, musicEnabled, onToggleMusic }) {
  return (
    <div className="slide-content slide-center">
      {stats.team.logo && (
        <img src={stats.team.logo} alt={stats.team.name} className="team-logo-hero" />
      )}
      <span className="pill-badge">SEIZOEN WRAPPED</span>
      <h1 className="hero-title">{stats.team.name}</h1>
      <p className="hero-subtitle">
        {stats.matches_analyzed} wedstrijden, talloze rally&apos;s en één team. Klaar voor jullie terugblik?
      </p>
      <button
        type="button"
        className={`music-toggle${musicEnabled ? ' is-on' : ''}`}
        onClick={onToggleMusic}
        aria-pressed={musicEnabled}
        aria-label={musicEnabled ? 'Muziek uitzetten' : 'Muziek aanzetten'}
      >
        <span className="music-toggle-icon" aria-hidden="true">♫</span>
        <span>Muziek {musicEnabled ? 'uit' : 'aan'}</span>
      </button>
      <div className="scroll-hint" aria-hidden="true">
        <span>Scroll omlaag</span>
        <span className="scroll-arrow">↓</span>
      </div>
    </div>
  )
}

export function CalendarSlide({ stats }) {
  const weekdays = ['ma', 'di', 'wo', 'do', 'vr', 'za', 'zo']
  const matchDates = new Set(stats.match_dates || [])
  const dateParts = [...matchDates]
    .map((date) => date.split('-').map(Number))
    .filter(([year, month, day]) => year && month && day)
    .sort(([yearA, monthA, dayA], [yearB, monthB, dayB]) =>
      yearA - yearB || monthA - monthB || dayA - dayB,
    )

  const startYear = dateParts[0]?.[0]
  const startMonth = dateParts[0]?.[1] - 1
  const months = startYear === undefined
    ? []
    : Array.from({ length: 4 }, (_, index) => {
        const absoluteMonth = startMonth + index
        const year = startYear + Math.floor(absoluteMonth / 12)
        const month = absoluteMonth % 12
        const firstWeekday = (new Date(year, month, 1).getDay() + 6) % 7
        const daysInMonth = new Date(year, month + 1, 0).getDate()
        return { year, month, firstWeekday, daysInMonth }
      })

  return (
    <div className="slide-content">
      <span className="eyebrow">JULLIE SEIZOENSKALENDER</span>
      <h2 className="slide-heading">Elke speeldag heeft z’n moment</h2>
      <div className="calendar-grid">
        {months.map(({ year, month, firstWeekday, daysInMonth }, monthIndex) => {
          const monthName = new Date(year, month, 1).toLocaleDateString('nl-NL', { month: 'long' })
          return (
            <section
              key={`${year}-${month}`}
              className="calendar-month reveal-item"
              style={revealStyle(monthIndex)}
              aria-label={`${monthName} ${year}`}
            >
              <h3 className="calendar-month-title">{monthName} <span>{year}</span></h3>
              <div className="calendar-weekdays" aria-hidden="true">
                {weekdays.map((weekday) => <span key={weekday}>{weekday}</span>)}
              </div>
              <div className="calendar-days">
                {Array.from({ length: firstWeekday }, (_, index) => (
                  <span key={`blank-${index}`} className="calendar-day calendar-day-empty" />
                ))}
                {Array.from({ length: daysInMonth }, (_, index) => {
                  const day = index + 1
                  const date = `${year}-${String(month + 1).padStart(2, '0')}-${String(day).padStart(2, '0')}`
                  const hasMatch = matchDates.has(date)
                  return (
                    <span
                      key={date}
                      className={`calendar-day${hasMatch ? ' calendar-match-day' : ''}`}
                      aria-label={hasMatch ? `Wedstrijd op ${day} ${monthName}` : undefined}
                    >
                      {day}
                    </span>
                  )
                })}
              </div>
            </section>
          )
        })}
      </div>
    </div>
  )
}

export function TotalsSlide({ stats, active }) {
  const matchResults = stats.match_results
  const winPct =
    stats.total_points_played > 0
      ? ((stats.total_points_won / stats.total_points_played) * 100).toFixed(1).replace('.', ',')
      : '0,0'
  const winPctNum =
    stats.total_points_played > 0
      ? (stats.total_points_won / stats.total_points_played) * 100
      : 0

  return (
    <div className="slide-content slide-center">
      <span className="eyebrow">IN HET VELD</span>
      <div className="big-stat">
        <CountUp value={stats.total_points_played} active={active} />
      </div>
      <h2 className="slide-heading">punten hebben jullie samen gespeeld.</h2>
      <p className="story-copy">
        Elke pass, set-up en smash telde mee. Van die rally&apos;s pakten jullie er{' '}
        <strong>{stats.total_points_won.toLocaleString('nl-NL')}</strong> ({winPct}%).
      </p>
      {matchResults?.matches_played > 0 && (
        <p className="match-record-line">
          {matchResults.wins} overwinningen uit {matchResults.matches_played} wedstrijden
          {' · '}{matchResults.sets_won}-{matchResults.sets_lost} in sets
        </p>
      )}

      <div className="split-bar-wrap">
        <div className="split-bar">
          <div className="split-bar-won" style={{ width: `${winPctNum}%` }} />
        </div>
        <div className="split-bar-labels">
          <span>{stats.total_points_won.toLocaleString('nl-NL')} gewonnen</span>
          <span>{stats.total_points_lost.toLocaleString('nl-NL')} verloren</span>
        </div>
      </div>

    </div>
  )
}

export function TeamPlayTimeSlide({ stats, active }) {
  return (
    <div className="slide-content slide-center">
      <span className="eyebrow">SAMEN OP HET VELD</span>
      <div className="big-stat big-stat-time">
        <CountUp value={stats.total_time_on_court.seconds} active={active} format={formatPlayTime} />
      </div>
      <h2 className="slide-heading">aan speeltijd dit seizoen.</h2>
      <p className="story-copy">Elke minuut bracht jullie dichter bij een nieuw punt.</p>
    </div>
  )
}

export function SquadSlide({ stats }) {
  const players = stats.players_played || []
  const sorted = [...players].sort((a, b) => {
    const aHasPhoto = a.pasfoto ? 0 : 1
    const bHasPhoto = b.pasfoto ? 0 : 1
    if (aHasPhoto !== bHasPhoto) return aHasPhoto - bHasPhoto
    return (b.matches_played - a.matches_played) || a.name.localeCompare(b.name, 'nl')
  })

  return (
    <div className="slide-content">
      <span className="eyebrow">DE SELECTIE</span>
      <h2 className="slide-heading">Dit zijn de {players.length} gezichten van dit seizoen.</h2>

      <div className="squad-grid">
        {sorted.map((p, idx) => (
          <div key={p.id} className="squad-card reveal-item" style={revealStyle(idx)}>
            <PlayerAvatar name={p.name} pasfoto={p.pasfoto} size={74} />
            <div className="squad-name">{p.name}</div>
          </div>
        ))}
      </div>
    </div>
  )
}

export function OpponentsSlide({ stats }) {
  const images = stats.opponent_images || []
  const [imageRevealDelays] = useState(() =>
    images.map(() => `${Math.floor(Math.random() * 1400)}ms`),
  )

  return (
    <div className="slide-content">
      <span className="eyebrow">AAN DE OVERKANT</span>
      <h2 className="slide-heading">Iedereen die jullie tegenover je hadden</h2>
      <p className="story-copy">
        Dit seizoen stonden deze spelers en coaches aan de overkant van het net.
      </p>
      <div className="opponents-grid">
        {images.map((url, idx) => (
          <img
            key={`${url}-${idx}`}
            src={url}
            alt=""
            className="opponent-avatar reveal-item"
            style={{ '--reveal-delay': imageRevealDelays[idx] }}
            loading="lazy"
          />
        ))}
      </div>
    </div>
  )
}

export function LocationsSlide({ stats }) {
  const locations = stats.played_locations || []
  const mapped = locations.filter(
    (location) => Number.isFinite(location.latitude) && Number.isFinite(location.longitude),
  )
  const width = 620
  const height = 360
  const padding = 58
  const latitudes = mapped.map((location) => location.latitude)
  const longitudes = mapped.map((location) => location.longitude)
  const minLat = mapped.length ? Math.min(...latitudes) : 0
  const maxLat = mapped.length ? Math.max(...latitudes) : 0
  const minLon = mapped.length ? Math.min(...longitudes) : 0
  const maxLon = mapped.length ? Math.max(...longitudes) : 0
  const centerLat = (minLat + maxLat) / 2
  const centerLon = (minLon + maxLon) / 2
  const longitudeScale = Math.cos((centerLat * Math.PI) / 180)
  const xSpan = Math.max((maxLon - minLon) * longitudeScale, 0.01)
  const ySpan = Math.max(maxLat - minLat, 0.01)
  const scale = Math.min((width - padding * 2) / xSpan, (height - padding * 2) / ySpan)
  const labelOffsets = {
    Aalten: [-14, 22, 'end'],
    Doetinchem: [16, 25, 'start'],
    Eefde: [-14, -14, 'end'],
    Groenlo: [-14, -15, 'end'],
    Lochem: [15, 22, 'start'],
    Winterswijk: [15, 20, 'start'],
  }
  const project = (location) => ({
    x: width / 2 + (location.longitude - centerLon) * longitudeScale * scale,
    y: height / 2 - (location.latitude - centerLat) * scale,
  })

  return (
    <div className="slide-content">
      <span className="eyebrow">OP DE KAART</span>
      <h2 className="slide-heading">Dit seizoen trokken jullie door de regio</h2>
      <p className="story-copy">
        Wedstrijden in {locations.length} verschillende {locations.length === 1 ? 'speelstad' : 'speelsteden'}.
      </p>

      {mapped.length > 0 ? (
        <svg
          className="locations-map"
          viewBox={`0 0 ${width} ${height}`}
          role="img"
          aria-label="Kaart met de steden waar het team wedstrijden speelde"
        >
          <defs>
            <pattern id="map-grid" width="40" height="40" patternUnits="userSpaceOnUse">
              <path d="M 40 0 L 0 0 0 40" className="map-grid-line" />
            </pattern>
          </defs>
          <rect width={width} height={height} rx="20" className="map-background" />
          <rect width={width} height={height} rx="20" fill="url(#map-grid)" />
          <path
            d="M38 278 C145 230 180 295 270 245 S420 200 580 252"
            className="map-river"
          />
          <path
            d="M72 74 C175 132 242 95 330 155 S463 258 552 156"
            className="map-road"
          />
          <text x={width - 22} y="28" textAnchor="end" className="map-region-label">
            ACHTERHOEK &amp; OMGEVING
          </text>
          {mapped.map((location) => {
            const { x, y } = project(location)
            const [dx, dy, anchor] = labelOffsets[location.city] || [14, -12, 'start']
            const radius = Math.min(20, 10 + Math.sqrt(location.match_count) * 2)
            return (
              <g key={`${location.city}-${location.longitude}`}>
                <circle cx={x} cy={y} r={radius + 7} className="map-marker-halo" />
                <circle cx={x} cy={y} r={radius} className="map-marker" />
                <text x={x} y={y + 5} textAnchor="middle" className="map-marker-count">
                  {location.match_count}
                </text>
                <text x={x + dx} y={y + dy} textAnchor={anchor} className="map-city-label">
                  {location.city}
                </text>
              </g>
            )
          })}
        </svg>
      ) : (
        <div className="locations-empty">Geen speelsteden gevonden.</div>
      )}

    </div>
  )
}

export function TopPointsSlide({ stats, active }) {
  const top5 = (stats.most_points_played || []).slice(0, 5)
  const maxPts = top5[0]?.points_played || 1

  return (
    <div className="slide-content">
      <span className="eyebrow">ONVERMOEIBAAR</span>
      <h2 className="slide-heading">Niet van het veld te slaan</h2>
      <p className="story-copy">
        Deze vijf spelers maakten de meeste punten binnen de lijnen mee.
      </p>
      <div className="ranked-list">
        {top5.map((p, idx) => (
          <div key={p.id} className="ranked-row reveal-item" style={revealStyle(idx)}>
            <span className="rank-num">{idx + 1}</span>
            <PlayerAvatar name={p.name} pasfoto={p.pasfoto} size={44} />
            <div className="ranked-body">
              <div className="ranked-top">
                <span className="ranked-name">{p.name}</span>
                <span className="ranked-val"><CountUp value={p.points_played} active={active} /> pnt</span>
              </div>
              <div className="mini-bar">
                <div
                  className="mini-bar-fill"
                  style={{ width: `${(p.points_played / maxPts) * 100}%` }}
                />
              </div>
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}

export function BestServersSlide({ stats, active }) {
  const servers = (stats.best_servers || []).slice(0, 5)

  return (
    <div className="slide-content">
      <span className="eyebrow">SERVICEKANONNEN</span>
      <h2 className="slide-heading">Het geheime wapen vanaf de achterlijn</h2>
      <p className="story-copy">
        Wanneer zij aan serve stonden, viel het punt het vaakst jullie kant op.
      </p>
      <div className="ranked-list">
        {servers.map((s, idx) => (
          <div key={s.id} className="ranked-row reveal-item" style={revealStyle(idx)}>
            <span className="rank-num">{idx + 1}</span>
            <PlayerAvatar name={s.name} pasfoto={s.pasfoto} size={44} />
            <div className="ranked-body">
              <div className="ranked-top">
                <span className="ranked-name">{s.name}</span>
                <span className="streak-pill"><CountUp value={s.win_pct} active={active} format={formatPercent} /></span>
              </div>
              <div className="ranked-sub">
                {s.serves_won} van de {s.serves_total} rally&apos;s gewonnen op eigen service
              </div>
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}

export function ServeStreaksSlide({ stats, active }) {
  const streaks = stats.top_5_longest_serve_streaks || []

  return (
    <div className="slide-content">
      <span className="eyebrow">IN DE FLOW</span>
      <h2 className="slide-heading">De langste servicereeksen</h2>
      <p className="story-copy">
        Momenten waarop de tegenstander geen antwoord had en de punten bleven binnenstromen.
      </p>
      <div className="ranked-list">
        {streaks.map((s, idx) => (
          <div key={`${s.match_id}-${s.set_number}-${s.score_from}-${idx}`} className="ranked-row reveal-item" style={revealStyle(idx)}>
            <span className="rank-num">{idx + 1}</span>
            <PlayerAvatar name={s.player?.name} pasfoto={s.player?.pasfoto} size={44} />
            <div className="ranked-body">
              <div className="ranked-top">
                <span className="ranked-name">{s.player?.name}</span>
                <span className="streak-pill"><CountUp value={s.streak} active={active} /> op rij</span>
              </div>
              <div className="ranked-sub">Tegen {s.opponent} · set {s.set_number}</div>
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}

export function LosingStreaksSlide({ stats, active }) {
  const streaks = stats.top_5_longest_losing_streaks || []

  return (
    <div className="slide-content">
      <span className="eyebrow">EVEN SLIKKEN</span>
      <h2 className="slide-heading">De momenten dat alles tegenzat</h2>
      <p className="story-copy">
        Elk seizoen kent z&apos;n dipjes — dit waren de langste series tegenpunten op een rij.
      </p>
      <div className="ranked-list">
        {streaks.map((s, idx) => (
          <div key={`${s.match_id}-${s.set_number}-${s.score_from}-${idx}`} className="ranked-row reveal-item" style={revealStyle(idx)}>
            <span className="rank-num">{idx + 1}</span>
            <div className="ranked-body">
              <div className="ranked-top">
                <span className="ranked-name">tegen {s.opponent}</span>
                <span className="streak-pill streak-pill-bad">-<CountUp value={s.streak} active={active} /> pnt</span>
              </div>
              <div className="ranked-sub">Set {s.set_number}</div>
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}

export function BestWorstSetSlide({ stats }) {
  const best = stats.best_set_of_season
  const worst = stats.worst_set_of_season

  return (
    <div className="slide-content">
      <span className="eyebrow">HOOGTE- &amp; DIEPTEPUNT</span>
      <h2 className="slide-heading">Jullie beste en minste set</h2>
      <div className="versus-cards">
        {best && (
          <div className="highlight-card card-good reveal-item" style={revealStyle(0)}>
            <span className="card-tag">BESTE SET (+{best.point_diff})</span>
            <div className="card-big-score">{best.score}</div>
            <div className="card-meta">
              Tegen {best.opponent} · set {best.set_number}
            </div>
          </div>
        )}
        {worst && (
          <div className="highlight-card card-bad reveal-item" style={revealStyle(1)}>
            <span className="card-tag">MINSTE SET ({worst.point_diff})</span>
            <div className="card-big-score">{worst.score}</div>
            <div className="card-meta">
              Tegen {worst.opponent} · set {worst.set_number}
            </div>
          </div>
        )}
      </div>
    </div>
  )
}

export function ComebackChokeSlide({ stats }) {
  const comeback = stats.biggest_comeback
  const choke = stats.biggest_choke

  return (
    <div className="slide-content">
      <span className="eyebrow">ACHTBAAN VAN EMOTIES</span>
      <h2 className="slide-heading">Van diep dal naar winst — en andersom</h2>
      <div className="versus-cards">
        {comeback && (
          <div className="highlight-card card-good reveal-item" style={revealStyle(0)}>
            <span className="card-tag">GROOTSTE COMEBACK</span>
            <div className="card-big-score">-{comeback.max_deficit} → +{comeback.point_diff}</div>
            <div className="card-meta">
              Van achterstand naar setwinst tegen {comeback.opponent} · {comeback.score}
            </div>
          </div>
        )}
        {choke && (
          <div className="highlight-card card-bad reveal-item" style={revealStyle(1)}>
            <span className="card-tag">PIJNLIJKSTE OMMESLAG</span>
            <div className="card-big-score">+{choke.max_lead} → {choke.point_diff}</div>
            <div className="card-meta">
              De voorsprong glipte weg tegen {choke.opponent} · {choke.score}
            </div>
          </div>
        )}
      </div>
    </div>
  )
}

export function SetTempoSlide({ stats, active }) {
  const fastest = stats.highest_tempo_set
  const slowest = stats.lowest_tempo_set

  return (
    <div className="slide-content">
      <span className="eyebrow">TEMPO</span>
      <h2 className="slide-heading">In de hoogste of laagste versnelling</h2>
      <p className="story-copy">
        Welke sets vlogen voorbij en welke vroegen om geduld?
      </p>
      <div className="versus-cards">
        {fastest && (
          <div className="highlight-card card-good reveal-item" style={revealStyle(0)}>
            <span className="card-tag">HOOGSTE SETTEMPO</span>
            <div className="card-big-score"><CountUp value={fastest.points_per_minute} active={active} format={formatTempo} /> pnt/min</div>
            <div className="card-meta">
              Tegen {fastest.opponent} · set {fastest.set_number} · {fastest.score}
            </div>
          </div>
        )}
        {slowest && (
          <div className="highlight-card card-bad reveal-item" style={revealStyle(1)}>
            <span className="card-tag">LAAGSTE SETTEMPO</span>
            <div className="card-big-score"><CountUp value={slowest.points_per_minute} active={active} format={formatTempo} /> pnt/min</div>
            <div className="card-meta">
              Tegen {slowest.opponent} · set {slowest.set_number} · {slowest.score}
            </div>
          </div>
        )}
      </div>
    </div>
  )
}

export function MatchDurationSlide({ stats, active }) {
  const longest = stats.longest_match
  const shortest = stats.shortest_match

  return (
    <div className="slide-content">
      <span className="eyebrow">WEDSTRIJDTIJD</span>
      <h2 className="slide-heading">De langste en kortste wedstrijd</h2>
      <div className="versus-cards">
        {longest ? (
          <div className="highlight-card card-good reveal-item" style={revealStyle(0)}>
            <span className="card-tag">LANGSTE WEDSTRIJD</span>
            <div className="card-big-score"><CountUp value={longest.duration_seconds} active={active} format={formatPlayTime} /></div>
            <div className="card-meta">
              Tegen {longest.opponent}{longest.score ? ` · ${longest.score}` : ''}
            </div>
          </div>
        ) : (
          <div className="highlight-card reveal-item" style={revealStyle(0)}>
            <span className="card-tag">LANGSTE WEDSTRIJD</span>
            <div className="card-meta">Geen gegevens beschikbaar.</div>
          </div>
        )}
        {shortest ? (
          <div className="highlight-card reveal-item" style={revealStyle(1)}>
            <span className="card-tag">KORTSTE WEDSTRIJD</span>
            <div className="card-big-score"><CountUp value={shortest.duration_seconds} active={active} format={formatPlayTime} /></div>
            <div className="card-meta">
              Tegen {shortest.opponent}{shortest.score ? ` · ${shortest.score}` : ''}
            </div>
          </div>
        ) : (
          <div className="highlight-card reveal-item" style={revealStyle(1)}>
            <span className="card-tag">KORTSTE WEDSTRIJD</span>
            <div className="card-meta">Geen gegevens beschikbaar.</div>
          </div>
        )}
      </div>
    </div>
  )
}

export function OutroSlide({ stats, onRestart }) {
  return (
    <div className="slide-content slide-center">
      {stats.team.logo && (
        <img src={stats.team.logo} alt={stats.team.name} className="team-logo-small" />
      )}
      <span className="pill-badge">EERSTE SEIZOENSHELFT</span>
      <h2 className="hero-title">{stats.team.name}</h2>
      <p className="story-copy">
        Dit was pas de eerste helft van het seizoen — op naar nog veel meer mooie punten, reeksen en overwinningen in de tweede helft!
      </p>
      <button type="button" className="restart-btn" onClick={onRestart}>
        ↑ Terug naar het begin
      </button>
    </div>
  )
}
