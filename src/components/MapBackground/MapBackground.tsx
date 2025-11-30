import defaultMapImage from '../../assets/guide-button-bg.png'
import styles from './MapBackground.module.css'

interface MapBackgroundProps {
  imageSrc?: string
}

export function MapBackground({ imageSrc }: MapBackgroundProps) {
  const imageToUse = imageSrc || defaultMapImage

  return (
    <div className={styles.background}>
      <img
        src={imageToUse}
        alt=""
        className={styles.image}
        aria-hidden="true"
      />
    </div>
  )
}
