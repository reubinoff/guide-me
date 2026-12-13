import { useState, useCallback, useRef } from 'react'
import type { PlaceDetails } from '../types'
import { streamPlaceDetails } from '../api'

type GuideStatus = 'idle' | 'loading' | 'complete' | 'cancelled' | 'failed'

interface GuideEntry extends PlaceDetails {
  status: GuideStatus
  language?: string
  requestId: number
}

interface UsePlaceDetailsReturn {
  details: Record<string, PlaceDetails>
  fetchDetails: (placeId: number, language?: string) => Promise<void>
  cancelStream: (placeId: number) => void
  reset: () => void
}

export function usePlaceDetails(): UsePlaceDetailsReturn {
  const [details, setDetails] = useState<Record<string, GuideEntry>>({})
  const abortControllersRef = useRef<Record<string, AbortController>>({})
  const requestIdsRef = useRef<Record<string, number>>({})

  const fetchDetails = useCallback(async (placeId: number, language?: string) => {
    const placeKey = String(placeId)
    const existing = details[placeKey]
    if (existing?.status === 'complete' && !existing.isStreaming && existing.language === language) {
      return
    }

    if (abortControllersRef.current[placeKey]) {
      abortControllersRef.current[placeKey].abort()
    }

    const requestId = (requestIdsRef.current[placeKey] ?? 0) + 1
    requestIdsRef.current[placeKey] = requestId
    const abortController = new AbortController()
    abortControllersRef.current[placeKey] = abortController

    setDetails(prev => ({
      ...prev,
      [placeKey]: { markdown: '', isStreaming: true, status: 'loading', language, requestId },
    }))

    try {
      let latest = ''
      for await (const chunk of streamPlaceDetails({ placeId }, abortController.signal)) {
        if (abortController.signal.aborted || requestIdsRef.current[placeKey] !== requestId) {
          break
        }
        latest = chunk
        setDetails(prev => {
          const current = prev[placeKey]
          if (!current || current.requestId !== requestId) {
            return prev
          }
          return {
            ...prev,
            [placeKey]: {
              ...current,
              markdown: chunk,
              isStreaming: true,
              status: 'loading',
              language,
            },
          }
        })
      }

      if (abortController.signal.aborted || requestIdsRef.current[placeKey] !== requestId) {
        setDetails(prev => {
          const current = prev[placeKey]
          if (!current || current.requestId !== requestId) {
            return prev
          }
          return {
            ...prev,
            [placeKey]: {
              ...current,
              markdown: '',
              isStreaming: false,
              status: 'cancelled',
            },
          }
        })
        return
      }

      setDetails(prev => {
        const current = prev[placeKey]
        if (!current || current.requestId !== requestId) {
          return prev
        }
        return {
          ...prev,
          [placeKey]: {
            ...current,
            markdown: latest,
            isStreaming: false,
            status: 'complete',
            language,
          },
        }
      })
    } catch (error) {
      if (error instanceof Error && error.name === 'AbortError') {
        return
      }
      setDetails(prev => {
        const current = prev[placeKey]
        if (!current || current.requestId !== requestId) {
          return prev
        }
        return {
          ...prev,
          [placeKey]: {
            ...current,
            markdown: '',
            isStreaming: false,
            status: 'failed',
          },
        }
      })
      throw error
    } finally {
      if (abortControllersRef.current[placeKey] === abortController) {
        delete abortControllersRef.current[placeKey]
      }
    }
  }, [details])

  const cancelStream = useCallback((placeId: number) => {
    const placeKey = String(placeId)
    const controller = abortControllersRef.current[placeKey]
    if (controller) {
      controller.abort()
      delete abortControllersRef.current[placeKey]
    }
    setDetails(prev => {
      if (!prev[placeKey]) {
        return prev
      }
      return {
        ...prev,
        [placeKey]: {
          ...prev[placeKey],
          markdown: '',
          isStreaming: false,
          status: 'cancelled',
        },
      }
    })
  }, [])

  const reset = useCallback(() => {
    Object.values(abortControllersRef.current).forEach(controller => {
      controller.abort()
    })
    abortControllersRef.current = {}
    requestIdsRef.current = {}
    setDetails({})
  }, [])

  const publicDetails: Record<string, PlaceDetails> = Object.fromEntries(
    Object.entries(details).map(([key, value]) => [
      key,
      { markdown: value.markdown, isStreaming: value.isStreaming },
    ]),
  )

  return {
    details: publicDetails,
    fetchDetails,
    cancelStream,
    reset,
  }
}
