import { useState, useEffect, useRef, useCallback } from 'react'

export interface UseTypingEffectOptions {
  /**
   * The full text to reveal
   */
  text: string

  /**
   * Delay between paragraphs in milliseconds (default: 400)
   */
  paragraphDelay?: number

  /**
   * Whether the typing effect is enabled (default: true)
   */
  enabled?: boolean
}

export interface ParagraphChunk {
  id: number
  content: string
  isVisible: boolean
}

export interface UseTypingEffectReturn {
  paragraphs: ParagraphChunk[]
  isRevealing: boolean
  skipTransition: boolean
  skip: () => void
}

/**
 * Custom hook that creates a Gemini-style fade-in effect for streaming content.
 */
export function useTypingEffect({
  text,
  paragraphDelay = 400,
  enabled = true
}: UseTypingEffectOptions): UseTypingEffectReturn {
  const [paragraphs, setParagraphs] = useState<ParagraphChunk[]>([])
  const [isRevealing, setIsRevealing] = useState(false)
  const [skipTransition, setSkipTransition] = useState(false)

  const timeoutsRef = useRef<ReturnType<typeof setTimeout>[]>([])
  const isSkippedRef = useRef(false)
  const revealedIdsRef = useRef<Set<number>>(new Set())

  const clearTimeouts = useCallback(() => {
    timeoutsRef.current.forEach(t => clearTimeout(t))
    timeoutsRef.current = []
  }, [])

  // Parse text into chunks
  const parseChunks = useCallback((content: string): string[] => {
    if (!content) return []
    return content
      .split(/\n\n+/)
      .map(c => c.trim())
      .filter(c => c.length > 0)
  }, [])

  // Skip - show all immediately
  const skip = useCallback(() => {
    clearTimeouts()
    isSkippedRef.current = true
    setSkipTransition(true)
    setIsRevealing(false)

    setParagraphs(prev => {
      prev.forEach(p => revealedIdsRef.current.add(p.id))
      return prev.map(p => ({ ...p, isVisible: true }))
    })

    requestAnimationFrame(() => {
      requestAnimationFrame(() => {
        setSkipTransition(false)
      })
    })
  }, [clearTimeouts])

  useEffect(() => {
    const chunks = parseChunks(text)

    // Disabled - show all
    if (!enabled) {
      Promise.resolve().then(() => {
        setParagraphs(chunks.map((content, i) => ({ id: i, content, isVisible: true })))
        setIsRevealing(false)
      })
      chunks.forEach((_, i) => revealedIdsRef.current.add(i))
      return
    }

    // Empty - reset
    if (chunks.length === 0) {
      revealedIdsRef.current.clear()
      isSkippedRef.current = false
      clearTimeouts()
      Promise.resolve().then(() => {
        setParagraphs([])
        setIsRevealing(false)
      })
      return
    }

    // If skipped, show all immediately
    if (isSkippedRef.current) {
      chunks.forEach((_, i) => revealedIdsRef.current.add(i))
      Promise.resolve().then(() => {
        setParagraphs(chunks.map((content, i) => ({ id: i, content, isVisible: true })))
      })
      return
    }

    // Find new paragraph indices (not yet revealed)
    const newIndices: number[] = []
    for (let i = 0; i < chunks.length; i++) {
      if (!revealedIdsRef.current.has(i)) {
        newIndices.push(i)
      }
    }

    // Schedule all state updates via setTimeout to avoid ESLint warning
    // and ensure proper timing for fade animation
    const initTimeout = setTimeout(() => {
      // Update paragraphs - new ones start hidden, existing ones keep their state
      setParagraphs(prev => {
        return chunks.map((content, i) => {
          const existing = prev.find(p => p.id === i)
          if (existing) {
            return { ...existing, content }
          }
          return { id: i, content, isVisible: false }
        })
      })

      // Schedule fade-in for new paragraphs
      if (newIndices.length > 0) {
        setIsRevealing(true)

        newIndices.forEach((idx, order) => {
          // Stagger delay to ensure DOM has painted hidden state first
          const delay = order * paragraphDelay + 200

          const fadeTimeout = setTimeout(() => {
            revealedIdsRef.current.add(idx)
            setParagraphs(prev =>
              prev.map(p => (p.id === idx ? { ...p, isVisible: true } : p))
            )

            if (idx === newIndices[newIndices.length - 1]) {
              setTimeout(() => setIsRevealing(false), 500)
            }
          }, delay)

          timeoutsRef.current.push(fadeTimeout)
        })
      }
    }, 0)

    timeoutsRef.current.push(initTimeout)

    return () => clearTimeouts()
  }, [text, enabled, paragraphDelay, parseChunks, clearTimeouts])

  return { paragraphs, isRevealing, skipTransition, skip }
}
