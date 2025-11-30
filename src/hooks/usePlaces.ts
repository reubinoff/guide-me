import { useState, useCallback } from 'react'
import type { PlacesResponse } from '../types'
import { fetchPlaces } from '../api'
import { useGeolocation } from './useGeolocation'

interface UsePlacesState {
  data: PlacesResponse | null
  isLoading: boolean
  error: string | null
}

interface UsePlacesReturn extends UsePlacesState {
  fetchData: () => Promise<void>
  reset: () => void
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
  })

  const fetchData = useCallback(async () => {
    setState((prev) => ({ ...prev, isLoading: true, error: null }))

    try {
      // First, get user's current location
      const coordinates = await getCurrentPosition()

      // Then fetch places near that location
      const response = await fetchPlaces({ coordinates })
      setState({ data: response, isLoading: false, error: null })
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
    setState({ data: null, isLoading: false, error: null })
  }, [])

  return {
    ...state,
    fetchData,
    reset,
  }
}
