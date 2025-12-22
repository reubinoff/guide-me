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
   * Fade-in duration for each paragraph in milliseconds (default: 300)
   */
  fadeDuration?: number

  /**
   * Whether the typing effect is enabled (default: true)
   */
  enabled?: boolean
}

export interface ParagraphChunk {
  content: string
  isVisible: boolean
  isFadingIn: boolean
}

export interface UseTypingEffectReturn {
  /**
   * Array of paragraph chunks with visibility state
   */
  paragraphs: ParagraphChunk[]

  /**
   * Whether reveal animation is currently in progress
   */
  isTyping: boolean

  /**
   * Skip to the end and display all text immediately
   */
  skip: () => void
}

/**
 * Custom hook that creates a Gemini-style fade-in effect for streaming content.
 * Text appears paragraph by paragraph with smooth fade transitions.
 *
 * @example
 * const { paragraphs, isTyping, skip } = useTypingEffect({
 *   text: fullText,
 *   paragraphDelay: 400,
 *   fadeDuration: 300
 * })
 */
export function useTypingEffect({
  text,
  paragraphDelay = 400,
  fadeDuration = 300,
  enabled = true
}: UseTypingEffectOptions): UseTypingEffectReturn {
  const [paragraphs, setParagraphs] = useState<ParagraphChunk[]>([])
  const [isTyping, setIsTyping] = useState(false)

  const timeoutsRef = useRef<NodeJS.Timeout[]>([])
  const currentIndexRef = useRef(0)

  // Parse text into paragraphs
  const parseParagraphs = useCallback((content: string): string[] => {
    if (!content) return []

    // Split by double newlines (markdown paragraphs) or by single newlines
    // This handles both markdown and plain text
    const chunks = content
      .split(/\n\n+/)
      .map(chunk => chunk.trim())
      .filter(chunk => chunk.length > 0)

    return chunks
  }, [])

  const skip = useCallback(() => {
    // Clear all pending timeouts
    timeoutsRef.current.forEach(timeout => clearTimeout(timeout))
    timeoutsRef.current = []

    // Show all paragraphs immediately
    const allParagraphs = parseParagraphs(text)
    setParagraphs(
      allParagraphs.map(content => ({
        content,
        isVisible: true,
        isFadingIn: false
      }))
    )
    setIsTyping(false)
  }, [text, parseParagraphs])

  useEffect(() => {
    // Clear any existing timeouts
    timeoutsRef.current.forEach(timeout => clearTimeout(timeout))
    timeoutsRef.current = []
    currentIndexRef.current = 0

    // If disabled, show all text immediately
    if (!enabled) {
      const allParagraphs = parseParagraphs(text)
      Promise.resolve().then(() => {
        setParagraphs(
          allParagraphs.map(content => ({
            content,
            isVisible: true,
            isFadingIn: false
          }))
        )
        setIsTyping(false)
      })
      return
    }

    // If text is empty, reset
    if (text.length === 0) {
      Promise.resolve().then(() => {
        setParagraphs([])
        setIsTyping(false)
      })
      return
    }

    // Parse text into paragraphs
    const chunks = parseParagraphs(text)

    if (chunks.length === 0) {
      return
    }

    // Initialize all paragraphs as hidden
    const initialParagraphs: ParagraphChunk[] = chunks.map(content => ({
      content,
      isVisible: false,
      isFadingIn: false
    }))

    // Use microtask to avoid synchronous setState in effect
    Promise.resolve().then(() => {
      setParagraphs(initialParagraphs)
      setIsTyping(true)
    })

    // Reveal paragraphs one by one with fade-in effect
    const revealParagraph = (index: number) => {
      if (index >= chunks.length) {
        setIsTyping(false)
        return
      }

      // Start fade-in
      setParagraphs(prev =>
        prev.map((p, i) =>
          i === index ? { ...p, isVisible: true, isFadingIn: true } : p
        )
      )

      // After fade duration, mark as fully visible
      const fadeTimeout = setTimeout(() => {
        setParagraphs(prev =>
          prev.map((p, i) =>
            i === index ? { ...p, isFadingIn: false } : p
          )
        )
      }, fadeDuration)
      timeoutsRef.current.push(fadeTimeout)

      // Schedule next paragraph
      const nextTimeout = setTimeout(() => {
        currentIndexRef.current = index + 1
        revealParagraph(index + 1)
      }, paragraphDelay)
      timeoutsRef.current.push(nextTimeout)
    }

    // Start revealing from first paragraph
    const startTimeout = setTimeout(() => {
      revealParagraph(0)
    }, 100) // Small delay before starting
    timeoutsRef.current.push(startTimeout)

    // Cleanup
    return () => {
      timeoutsRef.current.forEach(timeout => clearTimeout(timeout))
      timeoutsRef.current = []
    }
  }, [text, paragraphDelay, fadeDuration, enabled, parseParagraphs])

  return {
    paragraphs,
    isTyping,
    skip
  }
}

