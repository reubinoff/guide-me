import { useState, useCallback, useEffect } from 'react'
import type { Coordinates } from '../types'

interface GeolocationState {
  coordinates: Coordinates | null
  isLoading: boolean
  error: GeolocationError | null
  isReady: boolean // True when we have coordinates (cached or fresh)
}

interface GeolocationError {
  code: number
  message: string
}

interface UseGeolocationReturn extends GeolocationState {
  getCurrentPosition: () => Promise<Coordinates>
  refreshPosition: () => Promise<Coordinates>
}

// Default location for development/fallback (Jerusalem Old City)
const DEFAULT_DEV_LOCATION: Coordinates = {
  latitude: 31.775231,
  longitude: 35.231013,
}

// Initial request - less accurate but faster
const INITIAL_GEOLOCATION_OPTIONS: PositionOptions = {
  enableHighAccuracy: false,
  timeout: 10000,
  maximumAge: 600000, // 10 minutes cache
}

// On-demand request - more accurate
const ACCURATE_GEOLOCATION_OPTIONS: PositionOptions = {
  enableHighAccuracy: true,
  timeout: 15000,
  maximumAge: 60000, // 1 minute cache
}

export function useGeolocation(): UseGeolocationReturn {
  const [state, setState] = useState<GeolocationState>({
    coordinates: null,
    isLoading: false,
    error: null,
    isReady: false,
  })

  // Internal function to fetch position
  const fetchPosition = useCallback(
    (options: PositionOptions): Promise<Coordinates> => {
      return new Promise((resolve, reject) => {
        // In development mode, use fallback location immediately
        if (import.meta.env.DEV) {
          console.log('[Geolocation] Dev mode - using fallback location')
          setState({
            coordinates: DEFAULT_DEV_LOCATION,
            isLoading: false,
            error: null,
            isReady: true,
          })
          resolve(DEFAULT_DEV_LOCATION)
          return
        }

        // Production mode - use real geolocation
        if (!navigator.geolocation) {
          console.error('[Geolocation] Not supported by browser')
          const error: GeolocationError = {
            code: 0,
            message: 'Geolocation is not supported by your browser',
          }
          setState((prev) => ({ ...prev, error, isLoading: false }))
          reject(error)
          return
        }

        setState((prev) => ({ ...prev, isLoading: true, error: null }))
        console.log('[Geolocation] Requesting position...')

        navigator.geolocation.getCurrentPosition(
          (position) => {
            console.log('[Geolocation] Success:', position.coords.latitude, position.coords.longitude)
            const coordinates: Coordinates = {
              latitude: position.coords.latitude,
              longitude: position.coords.longitude,
            }
            setState({
              coordinates,
              isLoading: false,
              error: null,
              isReady: true,
            })
            resolve(coordinates)
          },
          (positionError) => {
            console.error('[Geolocation] Error:', positionError.code, positionError.message)
            const error: GeolocationError = {
              code: positionError.code,
              message: getErrorMessage(positionError.code),
            }
            setState((prev) => ({ ...prev, error, isLoading: false }))
            reject(error)
          },
          options
        )
      })
    },
    []
  )

  // Request location on mount (background, non-blocking)
  useEffect(() => {
    fetchPosition(INITIAL_GEOLOCATION_OPTIONS).catch(() => {
      // Silently fail on initial request - user will see error when they press button
      console.log('[Geolocation] Initial request failed - will retry on demand')
    })
  }, [fetchPosition])

  // Get current position - returns cached if available, otherwise fetches
  const getCurrentPosition = useCallback((): Promise<Coordinates> => {
    // If we already have coordinates, return them immediately
    if (state.coordinates) {
      console.log('[Geolocation] Using cached position')
      return Promise.resolve(state.coordinates)
    }
    // Otherwise fetch with accurate options
    return fetchPosition(ACCURATE_GEOLOCATION_OPTIONS)
  }, [state.coordinates, fetchPosition])

  // Force refresh position with high accuracy
  const refreshPosition = useCallback((): Promise<Coordinates> => {
    return fetchPosition(ACCURATE_GEOLOCATION_OPTIONS)
  }, [fetchPosition])

  return {
    ...state,
    getCurrentPosition,
    refreshPosition,
  }
}

function getErrorMessage(code: number): string {
  switch (code) {
    case 1:
      return 'Location permission denied. Please enable location access.'
    case 2:
      return 'Unable to determine your location. Please try again.'
    case 3:
      return 'Location request timed out. Please check your location settings and try again.'
    default:
      return 'An unknown error occurred while getting your location.'
  }
}
