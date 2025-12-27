import { useState, useCallback, useRef } from 'react'
import type { PlaceDetails } from '../types'
import { streamPlaceDetails } from '../api'

interface UsePlaceDetailsReturn {
  details: Record<string, PlaceDetails>
  fetchDetails: (placeId: number) => Promise<void>
  cancelStream: (placeId: number) => void
  reset: () => void
}

export function usePlaceDetails(): UsePlaceDetailsReturn {
  const [details, setDetails] = useState<Record<string, PlaceDetails>>({})
  const abortControllersRef = useRef<Record<string, AbortController>>({})

  const fetchDetails = useCallback(async (placeId: number) => {
    const placeKey = String(placeId)

    // Check if we already have completed details for this place (in-memory cache)
    if (details[placeKey] && !details[placeKey].isStreaming) {
      return
    }

    // Cancel any existing stream for this place
    if (abortControllersRef.current[placeKey]) {
      abortControllersRef.current[placeKey].abort()
    }

    // Create new abort controller for this stream
    const abortController = new AbortController()
    abortControllersRef.current[placeKey] = abortController

    // Initialize streaming state
    setDetails(prev => ({
      ...prev,
      [placeKey]: { markdown: '', isStreaming: true }
    }))

    try {
      for await (const chunk of streamPlaceDetails(
        { placeId },
        abortController.signal
      )) {
        // Check if aborted
        if (abortController.signal.aborted) {
          break
        }

      setDetails(prev => ({
        ...prev,
        [placeKey]: {
          markdown: chunk,
          isStreaming: true
        }
      }))
      }

      // Mark streaming as complete (only if not aborted)
      if (!abortController.signal.aborted) {
        setDetails(prev => ({
          ...prev,
          [placeKey]: { ...prev[placeKey], isStreaming: false }
        }))
      }
    } catch (error) {
      // Ignore abort errors
      if (error instanceof Error && error.name === 'AbortError') {
        return
      }

      // On error, mark as not streaming and clear content
      setDetails(prev => ({
        ...prev,
        [placeKey]: { markdown: '', isStreaming: false }
      }))

      throw error
    } finally {
      // Clean up abort controller reference
      delete abortControllersRef.current[placeKey]
    }
  }, [details])

  const cancelStream = useCallback((placeId: number) => {
    const placeKey = String(placeId)

    if (abortControllersRef.current[placeKey]) {
      abortControllersRef.current[placeKey].abort()
      delete abortControllersRef.current[placeKey]
    }

    // Mark as not streaming but keep any partial content
    setDetails(prev => {
      if (prev[placeKey]) {
        return {
          ...prev,
          [placeKey]: { ...prev[placeKey], isStreaming: false }
        }
      }
      return prev
    })
  }, [])

  const reset = useCallback(() => {
    // Cancel all active streams
    Object.values(abortControllersRef.current).forEach(controller => {
      controller.abort()
    })
    abortControllersRef.current = {}
    setDetails({})
  }, [])

  return {
    details,
    fetchDetails,
    cancelStream,
    reset
  }
}
