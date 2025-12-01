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

// Initial request - less accurate but faster
// Very generous timeout and cache for initial load
const INITIAL_GEOLOCATION_OPTIONS: PositionOptions = {
  enableHighAccuracy: false,
  timeout: 45000, // 45 seconds - very generous for slow GPS/network
  maximumAge: 900000, // 15 minutes cache - accept older cached positions
}

// On-demand request - more accurate but still generous
// Generous timeout for devices with poor GPS reception
const ACCURATE_GEOLOCATION_OPTIONS: PositionOptions = {
  enableHighAccuracy: true,
  timeout: 60000, // 60 seconds - allow time for GPS lock even in poor conditions
  maximumAge: 120000, // 2 minutes cache
}

// Check if geolocation is available and secure context
const isGeolocationAvailable = (): boolean => {
  // Check if geolocation API exists
  if (!navigator.geolocation) {
    console.error('[Geolocation] API not supported by browser')
    return false
  }

  // Check if we're in a secure context (HTTPS or localhost)
  // Note: isSecureContext is undefined in some older browsers
  if (typeof window.isSecureContext !== 'undefined' && !window.isSecureContext) {
    console.error('[Geolocation] Not in secure context (HTTPS required)')
    return false
  }

  return true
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
        // Check if geolocation is available
        if (!isGeolocationAvailable()) {
          const error: GeolocationError = {
            code: 0,
            message: 'Location services are not available. This may be because you are not using HTTPS.',
          }
          setState((prev) => ({ ...prev, error, isLoading: false }))
          reject(error)
          return
        }

        setState((prev) => ({ ...prev, isLoading: true, error: null }))
        console.log('[Geolocation] Requesting position with options:', {
          enableHighAccuracy: options.enableHighAccuracy,
          timeout: options.timeout,
          maximumAge: options.maximumAge,
        })

        navigator.geolocation.getCurrentPosition(
          (position) => {
            console.log(
              '[Geolocation] Success:',
              position.coords.latitude,
              position.coords.longitude,
              'accuracy:',
              position.coords.accuracy,
              'm'
            )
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
            console.error(
              '[Geolocation] Error:',
              positionError.code,
              positionError.message,
              'PERMISSION_DENIED=1, POSITION_UNAVAILABLE=2, TIMEOUT=3'
            )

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
      console.log('[Geolocation] Initial request failed - user will be prompted when they click Guide Me')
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
      return 'Location permission denied. Please enable location access in your browser settings.'
    case 2:
      return 'Unable to determine your location. Please ensure location services are enabled on your device.'
    case 3:
      return 'Location request timed out. Try moving closer to a window, ensure location services are enabled, or check your network connection. Then try again.'
    default:
      return 'An unknown error occurred while getting your location.'
  }
}
