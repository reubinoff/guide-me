import styles from './Alert.module.css'

interface AlertProps {
  title: string
  message: string
  buttonText?: string
  onClose: () => void
}

export function Alert({
  title,
  message,
  buttonText = 'OK',
  onClose,
}: AlertProps) {
  return (
    <div className={styles.overlay} role="alertdialog" aria-modal="true">
      <div className={styles.card}>
        <div className={styles.icon} aria-hidden="true">
          <svg
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="2"
            strokeLinecap="round"
            strokeLinejoin="round"
          >
            <circle cx="12" cy="12" r="10" />
            <line x1="12" y1="8" x2="12" y2="12" />
            <line x1="12" y1="16" x2="12.01" y2="16" />
          </svg>
        </div>
        <h2 className={styles.title}>{title}</h2>
        <p className={styles.message}>{message}</p>
        <button className={styles.button} onClick={onClose} type="button">
          {buttonText}
        </button>
      </div>
    </div>
  )
}






