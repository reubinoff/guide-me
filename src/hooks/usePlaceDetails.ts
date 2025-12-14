import { useState, useCallback, useRef } from 'react'
import type { PlaceDetails } from '../types'
import { streamPlaceDetails } from '../api'

interface UsePlaceDetailsReturn {
  details: Record<string, PlaceDetails>
  fetchDetails: (placeId: string) => Promise<void>
  cancelStream: (placeId: string) => void
  reset: () => void
}

export function usePlaceDetails(): UsePlaceDetailsReturn {
  const [details, setDetails] = useState<Record<string, PlaceDetails>>({})
  const abortControllersRef = useRef<Record<string, AbortController>>({})

  const fetchDetails = useCallback(async (placeId: string) => {
    // Check if we already have completed details for this place (in-memory cache)
    if (details[placeId] && !details[placeId].isStreaming) {
      return
    }

    // Cancel any existing stream for this place
    if (abortControllersRef.current[placeId]) {
      abortControllersRef.current[placeId].abort()
    }

    // Create new abort controller for this stream
    const abortController = new AbortController()
    abortControllersRef.current[placeId] = abortController

    // Initialize streaming state
    setDetails(prev => ({
      ...prev,
      [placeId]: { markdown: '', isStreaming: true }
    }))

    try {
      for await (const chunk of streamPlaceDetails(
        { googlePlaceId: placeId },
        abortController.signal
      )) {
        // Check if aborted
        if (abortController.signal.aborted) {
          break
        }

        setDetails(prev => ({
          ...prev,
          [placeId]: {
            markdown: prev[placeId].markdown + chunk,
            isStreaming: true
          }
        }))
      }

      // Mark streaming as complete (only if not aborted)
      if (!abortController.signal.aborted) {
        setDetails(prev => ({
          ...prev,
          [placeId]: { ...prev[placeId], isStreaming: false }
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
        [placeId]: { markdown: '', isStreaming: false }
      }))

      throw error
    } finally {
      // Clean up abort controller reference
      delete abortControllersRef.current[placeId]
    }
  }, [details])

  const cancelStream = useCallback((placeId: string) => {
    if (abortControllersRef.current[placeId]) {
      abortControllersRef.current[placeId].abort()
      delete abortControllersRef.current[placeId]
    }

    // Mark as not streaming but keep any partial content
    setDetails(prev => {
      if (prev[placeId]) {
        return {
          ...prev,
          [placeId]: { ...prev[placeId], isStreaming: false }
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
