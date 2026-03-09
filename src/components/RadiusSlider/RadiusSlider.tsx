import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import styles from './RadiusSlider.module.css'

interface RadiusSliderProps {
  value: number
  onChange: (value: number) => void
  min?: number
  max?: number
  disabled?: boolean
}

export function RadiusSlider({
  value,
  onChange,
  min = 5,
  max = 300,
  disabled = false,
}: RadiusSliderProps) {
  const { t } = useTranslation()
  const [isActive, setIsActive] = useState(false)

  const handleChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    onChange(Number(e.target.value))
  }

  // Calculate percentage for gradient background
  const percentage = ((value - min) / (max - min)) * 100

  return (
    <div className={styles.container}>
      <div className={`${styles.valueDisplay} ${isActive ? styles.active : ''}`}>
        <span className={styles.value}>{value}</span>
        <span className={styles.unit}>{t('radius.meters')}</span>
      </div>

      <div className={styles.sliderWrapper}>
        <div className={styles.trackBackground}>
          <div
            className={styles.trackFill}
            style={{ width: `${percentage}%` }}
          />
        </div>
        <input
          type="range"
          min={min}
          max={max}
          value={value}
          onChange={handleChange}
          onMouseDown={() => setIsActive(true)}
          onMouseUp={() => setIsActive(false)}
          onTouchStart={() => setIsActive(true)}
          onTouchEnd={() => setIsActive(false)}
          disabled={disabled}
          className={styles.slider}
        />
      </div>

      <div className={styles.range}>
        <span>{min}{t('radius.meters')}</span>
        <span>{max}{t('radius.meters')}</span>
      </div>
    </div>
  )
}
