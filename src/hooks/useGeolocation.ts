import { useState, useCallback } from 'react'
import type { Coordinates } from '../types'

interface GeolocationState {
  coordinates: Coordinates | null
  isLoading: boolean
  error: GeolocationError | null
}

interface GeolocationError {
  code: number
  message: string
}

interface UseGeolocationReturn extends GeolocationState {
  getCurrentPosition: () => Promise<Coordinates>
}

const GEOLOCATION_OPTIONS: PositionOptions = {
  enableHighAccuracy: true,
  timeout: 10000,
  maximumAge: 60000, // Cache position for 1 minute
}

export function useGeolocation(): UseGeolocationReturn {
  const [state, setState] = useState<GeolocationState>({
    coordinates: null,
    isLoading: false,
    error: null,
  })

  const getCurrentPosition = useCallback((): Promise<Coordinates> => {
    return new Promise((resolve, reject) => {
      if (!navigator.geolocation) {
        const error: GeolocationError = {
          code: 0,
          message: 'Geolocation is not supported by your browser',
        }
        setState((prev) => ({ ...prev, error, isLoading: false }))
        reject(error)
        return
      }

      setState((prev) => ({ ...prev, isLoading: true, error: null }))

      navigator.geolocation.getCurrentPosition(
        (position) => {
          const coordinates: Coordinates = {
            latitude: position.coords.latitude,
            longitude: position.coords.longitude,
          }
          setState({ coordinates, isLoading: false, error: null })
          resolve(coordinates)
        },
        (positionError) => {
          const error: GeolocationError = {
            code: positionError.code,
            message: getErrorMessage(positionError.code),
          }
          setState((prev) => ({ ...prev, error, isLoading: false }))
          reject(error)
        },
        GEOLOCATION_OPTIONS
      )
    })
  }, [])

  return {
    ...state,
    getCurrentPosition,
  }
}

function getErrorMessage(code: number): string {
  switch (code) {
    case 1:
      return 'Location permission denied. Please enable location access.'
    case 2:
      return 'Unable to determine your location. Please try again.'
    case 3:
      return 'Location request timed out. Please try again.'
    default:
      return 'An unknown error occurred while getting your location.'
  }
}

