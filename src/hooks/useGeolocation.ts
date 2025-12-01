import { useState, useCallback, useEffect } from 'react'
import type { Coordinates } from '../types'

interface GeolocationState {
  coordinates: Coordinates | null
  isLoading: boolean
  error: GeolocationError | null
  isReady: boolean // True when we have coordinates (cached or fresh)
  usingFallback: boolean // True when using fallback location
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
const DEFAULT_FALLBACK_LOCATION: Coordinates = {
  latitude: 31.775231,
  longitude: 35.231013,
}

// Initial request - less accurate but faster
// Increased timeout for mobile networks
const INITIAL_GEOLOCATION_OPTIONS: PositionOptions = {
  enableHighAccuracy: false,
  timeout: 20000, // 20 seconds - increased for mobile
  maximumAge: 600000, // 10 minutes cache
}

// On-demand request - more accurate
// Increased timeout for mobile networks
const ACCURATE_GEOLOCATION_OPTIONS: PositionOptions = {
  enableHighAccuracy: true,
  timeout: 30000, // 30 seconds - increased for mobile GPS lock
  maximumAge: 60000, // 1 minute cache
}

// Check if we should use fallback (dev mode or explicit env var)
const shouldUseFallback = (): boolean => {
  return import.meta.env.DEV || import.meta.env.VITE_USE_FALLBACK_LOCATION === 'true'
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
    usingFallback: false,
  })

  // Internal function to use fallback location
  const useFallbackLocation = useCallback((reason: string): Coordinates => {
    console.log(`[Geolocation] Using fallback location - ${reason}`)
    setState({
      coordinates: DEFAULT_FALLBACK_LOCATION,
      isLoading: false,
      error: null,
      isReady: true,
      usingFallback: true,
    })
    return DEFAULT_FALLBACK_LOCATION
  }, [])

  // Internal function to fetch position
  const fetchPosition = useCallback(
    (options: PositionOptions, allowFallbackOnError = false): Promise<Coordinates> => {
      return new Promise((resolve, reject) => {
        // In development mode or with fallback flag, use fallback location immediately
        if (shouldUseFallback()) {
          resolve(useFallbackLocation('Dev mode or fallback enabled'))
          return
        }

        // Check if geolocation is available
        if (!isGeolocationAvailable()) {
          if (allowFallbackOnError) {
            resolve(useFallbackLocation('Geolocation not available'))
            return
          }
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
              usingFallback: false,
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

            // If fallback is allowed and we got an error, use fallback
            if (allowFallbackOnError) {
              resolve(useFallbackLocation(`Error code ${positionError.code}: ${positionError.message}`))
              return
            }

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
    [useFallbackLocation]
  )

  // Request location on mount (background, non-blocking)
  // Use fallback on error to ensure we have some location ready
  useEffect(() => {
    fetchPosition(INITIAL_GEOLOCATION_OPTIONS, true).catch(() => {
      // This should not happen since we allow fallback, but just in case
      console.log('[Geolocation] Initial request failed completely')
    })
  }, [fetchPosition])

  // Get current position - returns cached if available, otherwise fetches
  const getCurrentPosition = useCallback((): Promise<Coordinates> => {
    // If we already have coordinates, return them immediately
    if (state.coordinates) {
      console.log('[Geolocation] Using cached position, usingFallback:', state.usingFallback)
      return Promise.resolve(state.coordinates)
    }
    // Otherwise fetch with accurate options, allow fallback on error
    return fetchPosition(ACCURATE_GEOLOCATION_OPTIONS, true)
  }, [state.coordinates, state.usingFallback, fetchPosition])

  // Force refresh position with high accuracy (no fallback - let user know if it fails)
  const refreshPosition = useCallback((): Promise<Coordinates> => {
    return fetchPosition(ACCURATE_GEOLOCATION_OPTIONS, false)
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
      return 'Location request timed out. Please check your location settings and ensure you have a GPS signal or network connection.'
    default:
      return 'An unknown error occurred while getting your location.'
  }
}
