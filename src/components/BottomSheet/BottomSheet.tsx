import { motion, useMotionValue, useDragControls } from 'framer-motion'
import type { PanInfo } from 'framer-motion'
import { useEffect, useRef } from 'react'
import type { ReactNode } from 'react'
import styles from './BottomSheet.module.css'

interface BottomSheetProps {
  children: ReactNode
  title?: string
  subtitle?: string
  isOpen: boolean
  onClose?: () => void
}

const SNAP_POINTS = {
  peek: 0.25,  // 25% of viewport
  half: 0.55,  // 55% of viewport
  full: 0.90,  // 90% of viewport
}

export function BottomSheet({ children, title, subtitle, isOpen, onClose }: BottomSheetProps) {
  const sheetRef = useRef<HTMLDivElement>(null)
  const dragControls = useDragControls()
  const y = useMotionValue(0)
  
  // Calculate snap point based on drag distance
  const getSnapPoint = (dragOffset: number, velocity: number) => {
    const windowHeight = window.innerHeight
    
    // Strong swipe down
    if (velocity > 500 && dragOffset > 50) {
      return windowHeight // Close
    }
    
    // Snap to closest point
    if (dragOffset > windowHeight * 0.3) {
      return windowHeight // Close
    } else if (dragOffset > windowHeight * 0.1) {
      return windowHeight * (1 - SNAP_POINTS.peek)
    } else if (dragOffset < -windowHeight * 0.1) {
      return windowHeight * (1 - SNAP_POINTS.full)
    }
    
    return windowHeight * (1 - SNAP_POINTS.half) // Default to half
  }
  
  const handleDragEnd = (_: unknown, info: PanInfo) => {
    const snapPoint = getSnapPoint(info.offset.y, info.velocity.y)
    
    if (snapPoint === window.innerHeight) {
      onClose?.()
    } else {
      y.set(0)
    }
  }
  
  // Close on overlay click
  const handleOverlayClick = (e: React.MouseEvent) => {
    if (e.target === e.currentTarget) {
      onClose?.()
    }
  }
  
  // Prevent body scroll when open
  useEffect(() => {
    if (isOpen) {
      document.body.style.overflow = 'hidden'
    } else {
      document.body.style.overflow = ''
    }
    
    return () => {
      document.body.style.overflow = ''
    }
  }, [isOpen])
  
  if (!isOpen) return null
  
  return (
    <motion.div
      className={styles.overlay}
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      transition={{ duration: 0.2 }}
      onClick={handleOverlayClick}
    >
      <motion.div
        ref={sheetRef}
        className={styles.sheet}
        drag="y"
        dragControls={dragControls}
        dragConstraints={{ top: 0, bottom: 0 }}
        dragElastic={{ top: 0, bottom: 0.2 }}
        onDragEnd={handleDragEnd}
        style={{ y, x: '-50%' }}
        initial={{ y: '100%' }}
        animate={{ y: 0 }}
        exit={{ y: '100%' }}
        transition={{ 
          type: 'spring', 
          damping: 30, 
          stiffness: 300,
        }}
      >
        {/* Drag handle */}
        <div
          className={styles.dragHandle}
          onPointerDown={(e) => dragControls.start(e)}
        >
          <div className={styles.handle} />
        </div>
        
        {/* Header */}
        {(title || subtitle) && (
          <div className={styles.header}>
            {title && <h2 className={styles.title}>{title}</h2>}
            {subtitle && <p className={styles.subtitle}>{subtitle}</p>}
          </div>
        )}
        
        {/* Content */}
        <div className={styles.content}>
          {children}
        </div>
      </motion.div>
    </motion.div>
  )
}

