import { useState } from 'react'

export function PlayerAvatar({ name, pasfoto, size = 56, className = '' }) {
  const [imgError, setImgError] = useState(false)

  const initials = (name || '?')
    .split(' ')
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase() || '')
    .join('')

  if (pasfoto && !imgError) {
    return (
      <img
        src={pasfoto}
        alt={name}
        width={size}
        height={size}
        onError={() => setImgError(true)}
        className={`player-avatar ${className}`}
        style={{ width: size, height: size }}
      />
    )
  }

  return (
    <div
      className={`player-avatar player-avatar-fallback ${className}`}
      style={{ width: size, height: size, fontSize: Math.max(13, Math.round(size * 0.34)) }}
      aria-label={name}
    >
      {initials || '?'}
    </div>
  )
}
