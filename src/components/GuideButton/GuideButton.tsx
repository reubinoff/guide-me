import guideButtonBg from '../../assets/guide-button-bg.png'
import styles from './GuideButton.module.css'

interface GuideButtonProps {
  onClick?: () => void
  label?: string
  isLoading?: boolean
  disabled?: boolean
}

export function GuideButton({
  onClick,
  label = 'Guide-me',
  isLoading = false,
  disabled = false,
}: GuideButtonProps) {
  return (
    <div className={styles.wrapper}>
      {/* Blurred background image */}
      <div className={styles.backgroundImage}>
        <img src={guideButtonBg} alt="" aria-hidden="true" />
      </div>

      {/* The actual button */}
      <button
        className={`${styles.button} ${isLoading ? styles.loading : ''}`}
        onClick={onClick}
        type="button"
        disabled={disabled || isLoading}
      >
        {isLoading ? (
          <span className={styles.spinner} aria-label="Loading" />
        ) : (
          <>
            <span className={styles.text}>{label}</span>
            <span className={styles.glow} aria-hidden="true" />
          </>
        )}
      </button>
    </div>
  )
}
