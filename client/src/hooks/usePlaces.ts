import { useState, useCallback, useEffect } from 'react'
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
  const { refreshPosition } = useGeolocation()
  const [state, setState] = useState<UsePlacesState>({
    data: null,
    isLoading: false,
    error: null,
    fromCache: false,
  })

  useEffect(() => {
    const invalidate = () => {
      clearPlacesCache()
      setState({ data: null, isLoading: false, error: null, fromCache: false })
    }
    window.addEventListener('guide-me:language-changed', invalidate)
    return () => window.removeEventListener('guide-me:language-changed', invalidate)
  }, [])

  const fetchData = useCallback(async (radius?: number) => {
    setState((prev) => ({ ...prev, isLoading: true, error: null }))

    try {
      const coordinates = await refreshPosition()
      const language = navigator.language || 'en'
      const cachedData = getCachedPlaces(coordinates, { radius, language })
      if (cachedData) {
        setState({ data: cachedData, isLoading: false, error: null, fromCache: true })
        return
      }

      const response = await fetchPlaces({ coordinates, radius })
      setCachedPlaces(coordinates, response, { radius, language })
      setState({ data: response, isLoading: false, error: null, fromCache: false })
    } catch (err) {
      let errorMessage = 'errors.searchFailed'

      if (isGeolocationError(err)) {
        if (err.code === 1) {
          errorMessage = 'errors.locationDenied'
        } else {
          errorMessage = 'errors.locationUnavailable'
        }
      } else if (err instanceof Error) {
        if (/unavailable|503|502|provider/i.test(err.message)) {
          errorMessage = 'errors.providerOutage'
        } else {
          errorMessage = 'errors.searchFailed'
        }
      }

      setState((prev) => ({ ...prev, isLoading: false, error: errorMessage }))
    }
  }, [refreshPosition])

  const reset = useCallback(() => {
    clearPlacesCache()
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
