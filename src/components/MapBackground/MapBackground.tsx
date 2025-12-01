import defaultMapImage from '../../assets/guide-button-bg.png'
import styles from './MapBackground.module.css'

interface MapBackgroundProps {
  imageSrc?: string
  blur?: number
  brightness?: number
}

export function MapBackground({ imageSrc, blur = 3, brightness = 0.4 }: MapBackgroundProps) {
  const imageToUse = imageSrc || defaultMapImage

  return (
    <div className={styles.background}>
      <img
        src={imageToUse}
        alt=""
        className={styles.image}
        style={{
          filter: `blur(${blur}px) brightness(${brightness})`
        }}
        aria-hidden="true"
      />
    </div>
  )
}
