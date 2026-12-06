import { PlayerAvatar } from './PlayerAvatar'

function formatDateNL(iso) {
  if (!iso) return ''
  try {
    return new Date(iso).toLocaleDateString('nl-NL', {
      day: 'numeric',
      month: 'short',
    })
  } catch {
    return ''
  }
}

export function IntroSlide({ stats }) {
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
      <div className="scroll-hint" aria-hidden="true">
        <span>Scroll omlaag</span>
        <span className="scroll-arrow">↓</span>
      </div>
    </div>
  )
}

export function TotalsSlide({ stats }) {
  const scoreCoverage = stats.score_data_coverage
  const matchResults = stats.match_results
  const fallbackMatches = scoreCoverage?.matches_with_fallback_scores || 0
  const unavailableMatches = scoreCoverage?.matches_without_point_scores || 0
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
      <div className="big-stat">{stats.total_points_played.toLocaleString('nl-NL')}</div>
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

      {(fallbackMatches > 0 || unavailableMatches > 0) && (
        <p className="score-coverage-note">
          {fallbackMatches > 0 && (
            <>
              Van {fallbackMatches} wedstrijd(en) zonder rallylog zijn bekende setstanden meegenomen
              en toegekend aan iedere speler die als gespeeld staat geregistreerd.
            </>
          )}
          {fallbackMatches > 0 && unavailableMatches > 0 ? ' ' : ''}
          {unavailableMatches > 0 && (
            <>{unavailableMatches} wedstrijd(en) hadden geen puntenscore beschikbaar.</>
          )}
        </p>
      )}

      <div className="stat-callout">
        <div className="callout-label">Zuivere tijd tussen eerste en laatste punt</div>
        <div className="callout-value">{stats.total_time_on_court.formatted}</div>
      </div>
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
      <p className="story-copy">
        Inclusief onze libero&apos;s en met alle rugnummers waarin jullie dit seizoen hebben geschitterd.
      </p>

      <div className="squad-grid">
        {sorted.map((p) => (
          <div key={p.id} className="squad-card">
            <PlayerAvatar name={p.name} pasfoto={p.pasfoto} size={74} />
            <div className="squad-name">{p.name}</div>
            <div className="squad-meta">
              {p.numbers?.length > 0 ? `#${p.numbers.join(', #')}` : 'Nr. —'}
              {p.is_libero ? ' • Libero' : ''}
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}

export function OpponentsSlide({ stats }) {
  const images = stats.opponent_images || []

  return (
    <div className="slide-content">
      <span className="eyebrow">AAN DE OVERKANT</span>
      <h2 className="slide-heading">Iedereen die jullie tegenover je hadden</h2>
      <p className="story-copy">
        Al deze {images.length} spelers en coaches probeerden jullie dit seizoen te stoppen.
      </p>
      <div className="opponents-grid">
        {images.map((url, idx) => (
          <img
            key={`${url}-${idx}`}
            src={url}
            alt=""
            className="opponent-avatar"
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
        {locations.length} {locations.length === 1 ? 'speelstad' : 'speelsteden'} bezocht.
        De cijfers op de kaart geven het aantal wedstrijden per stad aan.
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
                <title>
                  {location.city}: {location.match_count} {location.match_count === 1 ? 'wedstrijd' : 'wedstrijden'}
                  {location.venues?.length ? ` — ${location.venues.join(', ')}` : ''}
                </title>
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
        <div className="locations-empty">Er zijn geen steden met kaartcoördinaten beschikbaar.</div>
      )}

      <div className="locations-list">
        {locations.map((location) => (
          <div className="location-chip" key={location.city}>
            <span className="location-dot" />
            <span>{location.city}</span>
            <strong>{location.match_count}×</strong>
          </div>
        ))}
      </div>
      <p className="map-footnote">Markers staan bij benaderde stadscentra, niet bij de exacte sporthal.</p>
    </div>
  )
}

export function TopPointsSlide({ stats }) {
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
          <div key={p.id} className="ranked-row">
            <span className="rank-num">{idx + 1}</span>
            <PlayerAvatar name={p.name} pasfoto={p.pasfoto} size={44} />
            <div className="ranked-body">
              <div className="ranked-top">
                <span className="ranked-name">{p.name}</span>
                <span className="ranked-val">{p.points_played.toLocaleString('nl-NL')} pnt</span>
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

export function BestServersSlide({ stats }) {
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
          <div key={s.id} className="ranked-row">
            <span className="rank-num">{idx + 1}</span>
            <PlayerAvatar name={s.name} pasfoto={s.pasfoto} size={44} />
            <div className="ranked-body">
              <div className="ranked-top">
                <span className="ranked-name">{s.name}</span>
                <span className="streak-pill">{String(s.win_pct).replace('.', ',')}%</span>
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

export function ServeStreaksSlide({ stats }) {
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
          <div key={`${s.match_id}-${s.set_number}-${s.score_from}-${idx}`} className="ranked-row">
            <span className="rank-num">{idx + 1}</span>
            <PlayerAvatar name={s.player?.name} pasfoto={s.player?.pasfoto} size={44} />
            <div className="ranked-body">
              <div className="ranked-top">
                <span className="ranked-name">{s.player?.name}</span>
                <span className="streak-pill">{s.streak} op rij</span>
              </div>
              <div className="ranked-sub">
                tegen {s.opponent} &bull; Set {s.set_number} ({s.score_from} → {s.score_to}) &bull; {formatDateNL(s.date)}
              </div>
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}

export function LosingStreaksSlide({ stats }) {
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
          <div key={`${s.match_id}-${s.set_number}-${s.score_from}-${idx}`} className="ranked-row">
            <span className="rank-num">{idx + 1}</span>
            <div className="ranked-body">
              <div className="ranked-top">
                <span className="ranked-name">tegen {s.opponent}</span>
                <span className="streak-pill streak-pill-bad">-{s.streak} pnt</span>
              </div>
              <div className="ranked-sub">
                Set {s.set_number} &bull; van {s.score_from} naar {s.score_to} &bull; {formatDateNL(s.date)}
              </div>
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}

function SetPlayersChips({ players }) {
  if (!players || players.length === 0) return null
  return (
    <div className="set-players-row">
      {players.map((p) => (
        <span key={p.id} className="set-player-chip">
          <PlayerAvatar name={p.name} pasfoto={p.pasfoto} size={22} />
          <span>{p.name}</span>
        </span>
      ))}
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
          <div className="highlight-card card-good">
            <span className="card-tag">BESTE SET (+{best.point_diff})</span>
            <div className="card-big-score">{best.score}</div>
            <div className="card-meta">
              Een walk-over tegen {best.opponent} in set {best.set_number} ({formatDateNL(best.date)})
            </div>
            <SetPlayersChips players={best.players} />
          </div>
        )}
        {worst && (
          <div className="highlight-card card-bad">
            <span className="card-tag">MINSTE SET ({worst.point_diff})</span>
            <div className="card-big-score">{worst.score}</div>
            <div className="card-meta">
              Snel vergeten tegen {worst.opponent} in set {worst.set_number} ({formatDateNL(worst.date)})
            </div>
            <SetPlayersChips players={worst.players} />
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
          <div className="highlight-card card-good">
            <span className="card-tag">GROOTSTE COMEBACK</span>
            <div className="card-big-score">-{comeback.max_deficit} → +{comeback.point_diff}</div>
            <div className="card-meta">
              Jullie stonden {comeback.max_deficit_score} achter tegen {comeback.opponent} (set {comeback.set_number}), maar pakten &apos;m alsnog met {comeback.score}!
            </div>
          </div>
        )}
        {choke && (
          <div className="highlight-card card-bad">
            <span className="card-tag">PIJNLIJKSTE OMMESLAG</span>
            <div className="card-big-score">+{choke.max_lead} → {choke.point_diff}</div>
            <div className="card-meta">
              Een {choke.max_lead_score} voorsprong tegen {choke.opponent} (set {choke.set_number}) glipte uiteindelijk uit handen ({choke.score}).
            </div>
          </div>
        )}
      </div>
    </div>
  )
}

export function SetTempoSlide({ stats }) {
  const fastest = stats.highest_tempo_set
  const slowest = stats.lowest_tempo_set

  return (
    <div className="slide-content">
      <span className="eyebrow">TEMPO</span>
      <h2 className="slide-heading">In de hoogste of laagste versnelling</h2>
      <p className="story-copy">
        Settempo op basis van punten per minuut, gemeten tussen het eerste en laatste gelogde punt.
      </p>
      <div className="versus-cards">
        {fastest && (
          <div className="highlight-card card-good">
            <span className="card-tag">HOOGSTE SETTEMPO</span>
            <div className="card-big-score">{fastest.points_per_minute.toLocaleString('nl-NL')} pnt/min</div>
            <div className="card-meta">
              {fastest.points_played} punten in {fastest.duration_formatted} tegen {fastest.opponent} (set {fastest.set_number}, {formatDateNL(fastest.date)})
            </div>
          </div>
        )}
        {slowest && (
          <div className="highlight-card card-bad">
            <span className="card-tag">LAAGSTE SETTEMPO</span>
            <div className="card-big-score">{slowest.points_per_minute.toLocaleString('nl-NL')} pnt/min</div>
            <div className="card-meta">
              {slowest.points_played} punten in {slowest.duration_formatted} tegen {slowest.opponent} (set {slowest.set_number}, {formatDateNL(slowest.date)})
            </div>
          </div>
        )}
      </div>
    </div>
  )
}

export function MatchDurationSlide({ stats }) {
  const longest = stats.longest_match
  const shortest = stats.shortest_match

  return (
    <div className="slide-content">
      <span className="eyebrow">WEDSTRIJDTIJD</span>
      <h2 className="slide-heading">De langste en kortste wedstrijd</h2>
      <p className="story-copy">
        Gemeten van het eerste tot het laatste punt, zonder pauzes voor of na de wedstrijd.
      </p>
      <div className="versus-cards">
        {longest ? (
          <div className="highlight-card card-good">
            <span className="card-tag">LANGSTE WEDSTRIJD</span>
            <div className="card-big-score">{longest.duration_formatted}</div>
            <div className="card-meta">
              Tegen {longest.opponent}{longest.score ? ` (${longest.score})` : ''} · {formatDateNL(longest.date)}
            </div>
          </div>
        ) : (
          <div className="highlight-card">
            <span className="card-tag">LANGSTE WEDSTRIJD</span>
            <div className="card-meta">Geen wedstrijd met bruikbare puntentijden beschikbaar.</div>
          </div>
        )}
        {shortest ? (
          <div className="highlight-card">
            <span className="card-tag">KORTSTE WEDSTRIJD</span>
            <div className="card-big-score">{shortest.duration_formatted}</div>
            <div className="card-meta">
              Tegen {shortest.opponent}{shortest.score ? ` (${shortest.score})` : ''} · {formatDateNL(shortest.date)}
            </div>
          </div>
        ) : (
          <div className="highlight-card">
            <span className="card-tag">KORTSTE WEDSTRIJD</span>
            <div className="card-meta">Geen wedstrijd met bruikbare puntentijden beschikbaar.</div>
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
      <div className="recap-grid">
        <div className="recap-item">
          <div className="recap-val">{stats.matches_analyzed}</div>
          <div className="recap-lbl">Wedstrijden</div>
        </div>
        <div className="recap-item">
          <div className="recap-val">{stats.total_points_played.toLocaleString('nl-NL')}</div>
          <div className="recap-lbl">Punten</div>
        </div>
        <div className="recap-item">
          <div className="recap-val">{stats.total_time_on_court.formatted}</div>
          <div className="recap-lbl">Speeltijd</div>
        </div>
        <div className="recap-item">
          <div className="recap-val">{stats.top_5_longest_serve_streaks?.[0]?.streak ?? 0}</div>
          <div className="recap-lbl">Langste reeks</div>
        </div>
      </div>
      <button type="button" className="restart-btn" onClick={onRestart}>
        ↑ Terug naar het begin
      </button>
    </div>
  )
}
