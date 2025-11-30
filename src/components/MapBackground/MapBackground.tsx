import styles from './MapBackground.module.css'

interface MapBackgroundProps {
  imageSrc?: string
}

export function MapBackground({ imageSrc }: MapBackgroundProps) {
  // If an image source is provided, use it; otherwise, render the placeholder SVG
  if (imageSrc) {
    return (
      <div className={styles.background}>
        <img src={imageSrc} alt="" className={styles.image} />
      </div>
    )
  }

  return (
    <div className={styles.background}>
      <div className={styles.placeholder}>
        <svg viewBox="0 0 400 800" className={styles.svg} aria-hidden="true">
          {/* Stylized map pattern */}
          <defs>
            <pattern
              id="mapGrid"
              width="40"
              height="40"
              patternUnits="userSpaceOnUse"
            >
              <path
                d="M 40 0 L 0 0 0 40"
                fill="none"
                stroke="rgba(100,100,100,0.3)"
                strokeWidth="1"
              />
            </pattern>
          </defs>
          <rect width="100%" height="100%" fill="#2a3d4f" />
          <rect width="100%" height="100%" fill="url(#mapGrid)" />
          {/* Roads */}
          <path
            d="M 0 200 Q 100 180 200 220 T 400 200"
            stroke="rgba(255,255,255,0.4)"
            strokeWidth="8"
            fill="none"
          />
          <path
            d="M 0 400 Q 150 380 200 420 T 400 400"
            stroke="rgba(255,255,255,0.4)"
            strokeWidth="6"
            fill="none"
          />
          <path
            d="M 0 600 Q 100 580 250 620 T 400 600"
            stroke="rgba(255,255,255,0.4)"
            strokeWidth="8"
            fill="none"
          />
          <path
            d="M 200 0 Q 180 200 220 400 T 200 800"
            stroke="rgba(255,255,255,0.4)"
            strokeWidth="6"
            fill="none"
          />
          {/* Location markers */}
          <circle cx="120" cy="150" r="8" fill="#e74c3c" opacity="0.7" />
          <circle cx="280" cy="350" r="8" fill="#e74c3c" opacity="0.7" />
          <circle cx="100" cy="550" r="8" fill="#e74c3c" opacity="0.7" />
          <circle cx="320" cy="650" r="8" fill="#e74c3c" opacity="0.7" />
          {/* Buildings/blocks */}
          <rect
            x="50"
            y="240"
            width="60"
            height="80"
            rx="4"
            fill="rgba(60,80,100,0.6)"
          />
          <rect
            x="280"
            y="450"
            width="70"
            height="60"
            rx="4"
            fill="rgba(60,80,100,0.6)"
          />
          <rect
            x="150"
            y="500"
            width="50"
            height="70"
            rx="4"
            fill="rgba(60,80,100,0.6)"
          />
          <rect
            x="60"
            y="680"
            width="80"
            height="50"
            rx="4"
            fill="rgba(60,80,100,0.6)"
          />
        </svg>
      </div>
    </div>
  )
}

