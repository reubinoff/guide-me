import { useState, useEffect, useRef, useCallback } from 'react'

export interface UseTypingEffectOptions {
  /**
   * The full text to type out
   */
  text: string

  /**
   * Characters per second (default: 40)
   */
  speed?: number

  /**
   * Whether the typing effect is enabled (default: true)
   */
  enabled?: boolean
}

export interface UseTypingEffectReturn {
  /**
   * The currently displayed text (progressively typed)
   */
  displayedText: string

  /**
   * Whether typing is currently in progress
   */
  isTyping: boolean

  /**
   * Skip to the end and display all text immediately
   */
  skip: () => void
}

/**
 * Custom hook that creates a smooth typing effect for streaming content.
 * Uses requestAnimationFrame for 60fps performance.
 *
 * @example
 * const { displayedText, isTyping, skip } = useTypingEffect({
 *   text: fullText,
 *   speed: 100 // characters per second
 * })
 */
export function useTypingEffect({
  text,
  speed = 100,
  enabled = true
}: UseTypingEffectOptions): UseTypingEffectReturn {
  const [displayedText, setDisplayedText] = useState('')
  const [isTyping, setIsTyping] = useState(false)

  const displayIndexRef = useRef(0)
  const lastUpdateTimeRef = useRef<number>(0)
  const rafIdRef = useRef<number | null>(null)
  const targetTextRef = useRef(text)

  // Update target text when it changes
  useEffect(() => {
    targetTextRef.current = text
  }, [text])

  const skip = useCallback(() => {
    if (rafIdRef.current !== null) {
      cancelAnimationFrame(rafIdRef.current)
      rafIdRef.current = null
    }
    setDisplayedText(targetTextRef.current)
    displayIndexRef.current = targetTextRef.current.length
    setIsTyping(false)
  }, [])

  useEffect(() => {
    // If typing is disabled, show the full text immediately
    if (!enabled) {
      // Use microtask to avoid synchronous setState in effect
      Promise.resolve().then(() => {
        setDisplayedText(text)
        setIsTyping(false)
      })
      return
    }

    // If text is empty, reset everything
    if (text.length === 0) {
      displayIndexRef.current = 0
      // Use microtask to avoid synchronous setState in effect
      Promise.resolve().then(() => {
        setDisplayedText('')
        setIsTyping(false)
      })
      return
    }

    // Calculate milliseconds per character
    const msPerChar = 1000 / speed

    // Start typing animation
    lastUpdateTimeRef.current = performance.now()
    let isFirstFrame = true

    const animate = (currentTime: number) => {
      // Set typing state on first frame (inside RAF to avoid ESLint warning)
      if (isFirstFrame) {
        setIsTyping(true)
        isFirstFrame = false
      }

      const elapsed = currentTime - lastUpdateTimeRef.current
      const target = targetTextRef.current

      // Calculate how many characters should be displayed based on elapsed time
      const charsToAdd = Math.floor(elapsed / msPerChar)

      if (charsToAdd > 0) {
        lastUpdateTimeRef.current = currentTime
        displayIndexRef.current = Math.min(
          displayIndexRef.current + charsToAdd,
          target.length
        )

        setDisplayedText(target.slice(0, displayIndexRef.current))
      }

      // Continue animation if we haven't reached the end
      if (displayIndexRef.current < target.length) {
        rafIdRef.current = requestAnimationFrame(animate)
      } else {
        setIsTyping(false)
        rafIdRef.current = null
      }
    }

    // Start animation
    rafIdRef.current = requestAnimationFrame(animate)

    // Cleanup function
    return () => {
      if (rafIdRef.current !== null) {
        cancelAnimationFrame(rafIdRef.current)
        rafIdRef.current = null
      }
    }
  }, [text, speed, enabled])

  return {
    displayedText,
    isTyping,
    skip
  }
}

