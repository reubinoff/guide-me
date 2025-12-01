import { useState, useCallback } from 'react'
import type { PlacesResponse } from '../types'
import { fetchPlaces } from '../api'
import { useGeolocation } from './useGeolocation'
import { getCachedPlaces, setCachedPlaces, clearPlacesCache } from '../utils'

interface UsePlacesState {
  data: PlacesResponse | null
  isLoading: boolean
  error: string | null
  fromCache: boolean
}

interface UsePlacesReturn extends UsePlacesState {
  fetchData: (radius?: number) => Promise<void>
  reset: () => void
  clearCache: () => void
}

// Type guard for geolocation error
interface GeolocationErrorLike {
  message: string
  code?: number
}

function isGeolocationError(err: unknown): err is GeolocationErrorLike {
  return (
    typeof err === 'object' &&
    err !== null &&
    'message' in err &&
    typeof (err as GeolocationErrorLike).message === 'string'
  )
}

export function usePlaces(): UsePlacesReturn {
  const { getCurrentPosition } = useGeolocation()
  const [state, setState] = useState<UsePlacesState>({
    data: null,
    isLoading: false,
    error: null,
    fromCache: false,
  })

  const fetchData = useCallback(async (radius?: number) => {
    setState((prev) => ({ ...prev, isLoading: true, error: null }))

    try {
      // First, get user's current location
      const coordinates = await getCurrentPosition()

      // Check cache first (only if using default radius)
      if (radius === undefined) {
        const cachedData = getCachedPlaces(coordinates)
        if (cachedData) {
          setState({ data: cachedData, isLoading: false, error: null, fromCache: true })
          return
        }
      }

      // Cache miss or custom radius - fetch from API
      const response = await fetchPlaces({ coordinates, radius })
      
      // Store in cache for future requests (only for default radius)
      if (radius === undefined) {
        setCachedPlaces(coordinates, response)
      }
      
      setState({ data: response, isLoading: false, error: null, fromCache: false })
    } catch (err) {
      let errorMessage = 'An unknown error occurred'

      if (err instanceof Error) {
        errorMessage = err.message
      } else if (isGeolocationError(err)) {
        errorMessage = err.message
      }

      setState((prev) => ({ ...prev, isLoading: false, error: errorMessage }))
    }
  }, [getCurrentPosition])

  const reset = useCallback(() => {
    setState({ data: null, isLoading: false, error: null, fromCache: false })
  }, [])

  const clearCache = useCallback(() => {
    clearPlacesCache()
  }, [])

  return {
    ...state,
    fetchData,
    reset,
    clearCache,
  }
}
