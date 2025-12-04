import { useState, useCallback, useRef, useEffect } from 'react'

interface UseSpeechReturn {
  speak: (text: string, lang?: string) => void
  stop: () => void
  pause: () => void
  resume: () => void
  isSpeaking: boolean
  isPaused: boolean
  isSupported: boolean
}

// Map app language codes to speech synthesis language codes
const getSpeechLang = (lang: string): string => {
  const langMap: Record<string, string> = {
    'he': 'he-IL',
    'en': 'en-US',
  }
  return langMap[lang] || 'en-US'
}

export function useSpeech(): UseSpeechReturn {
  const [isSpeaking, setIsSpeaking] = useState(false)
  const [isPaused, setIsPaused] = useState(false)
  const [voices, setVoices] = useState<SpeechSynthesisVoice[]>([])
  const utteranceRef = useRef<SpeechSynthesisUtterance | null>(null)

  // Check if Web Speech API is supported
  const isSupported = typeof window !== 'undefined' && 'speechSynthesis' in window

  // Load available voices
  useEffect(() => {
    if (!isSupported) return

    const loadVoices = () => {
      const availableVoices = speechSynthesis.getVoices()
      setVoices(availableVoices)
    }

    // Load voices immediately (Chrome)
    loadVoices()

    // Handle async voice loading (Safari, Firefox)
    speechSynthesis.onvoiceschanged = loadVoices

    // Cleanup on unmount
    return () => {
      speechSynthesis.cancel()
    }
  }, [isSupported])

  // Find the best voice for the given language
  const findVoice = useCallback((lang: string): SpeechSynthesisVoice | null => {
    if (voices.length === 0) return null

    const speechLang = getSpeechLang(lang)
    const baseLang = lang.split('-')[0]

    // Priority 1: Exact match
    const exactMatch = voices.find(v => v.lang === speechLang)
    if (exactMatch) return exactMatch

    // Priority 2: Match base language (e.g., 'he' matches 'he-IL')
    const baseMatch = voices.find(v => v.lang.startsWith(baseLang))
    if (baseMatch) return baseMatch

    // Priority 3: Match by language code in lang attribute
    const partialMatch = voices.find(v => v.lang.split('-')[0] === baseLang)
    if (partialMatch) return partialMatch

    // Fallback: return null (will use browser default)
    return null
  }, [voices])

  const speak = useCallback((text: string, lang: string = 'en') => {
    if (!isSupported) {
      console.warn('Web Speech API is not supported in this browser')
      return
    }

    // Cancel any ongoing speech
    speechSynthesis.cancel()

    const utterance = new SpeechSynthesisUtterance(text)
    const speechLang = getSpeechLang(lang)

    utterance.lang = speechLang
    utterance.rate = 1
    utterance.pitch = 1

    // Set voice for the language
    const voice = findVoice(lang)
    if (voice) {
      utterance.voice = voice
    }

    utterance.onstart = () => {
      setIsSpeaking(true)
      setIsPaused(false)
    }

    utterance.onend = () => {
      setIsSpeaking(false)
      setIsPaused(false)
    }

    utterance.onerror = (event) => {
      // Don't log 'interrupted' errors as they're expected when stopping
      if (event.error !== 'interrupted') {
        console.error('Speech synthesis error:', event.error)
      }
      setIsSpeaking(false)
      setIsPaused(false)
    }

    utteranceRef.current = utterance

    // Set speaking state immediately to prevent race conditions
    // The onstart event may fire too late
    setIsSpeaking(true)
    setIsPaused(false)

    speechSynthesis.speak(utterance)
  }, [isSupported, findVoice])

  const stop = useCallback(() => {
    if (!isSupported) return
    speechSynthesis.cancel()
    setIsSpeaking(false)
    setIsPaused(false)
  }, [isSupported])

  const pause = useCallback(() => {
    if (!isSupported) return
    speechSynthesis.pause()
    setIsPaused(true)
  }, [isSupported])

  const resume = useCallback(() => {
    if (!isSupported) return
    speechSynthesis.resume()
    setIsPaused(false)
  }, [isSupported])

  return {
    speak,
    stop,
    pause,
    resume,
    isSpeaking,
    isPaused,
    isSupported,
  }
}
