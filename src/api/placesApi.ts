import type { Coordinates, PlacesResponse, PlaceDetails } from '../types'
import { API_CONFIG } from './config'
import { getStoredToken } from './authApi'

interface FetchPlacesParams {
  coordinates: Coordinates
  radius?: number
}

type VerboseLevel = 'concise' | 'detailed'

interface FetchPlaceDetailsParams {
  placeName: string
  placeAddress: string
  verboseLevel?: VerboseLevel
  recommendedDurationMinutes?: number
}

/**
 * Get headers with authentication token
 */
function getAuthHeaders(): HeadersInit {
  const headers: HeadersInit = {
    'Content-Type': 'application/json',
  }

  const token = getStoredToken()
  if (token) {
    headers['Authorization'] = `Bearer ${token}`
  }

  return headers
}

/**
 * Fetches nearby places from the API based on user's location
 */
export async function fetchPlaces(
  params: FetchPlacesParams
): Promise<PlacesResponse> {
  const { coordinates, radius } = params

  const queryParams = new URLSearchParams({
    latitude: coordinates.latitude.toString(),
    longitude: coordinates.longitude.toString(),
  })

  if (radius !== undefined) {
    queryParams.set('radius', radius.toString())
  }

  const response = await fetch(
    `${API_CONFIG.baseUrl}/location/nearby?${queryParams.toString()}`,
    {
      method: 'GET',
      headers: getAuthHeaders(),
    }
  )

  if (!response.ok) {
    // Handle authentication errors
    if (response.status === 401 || response.status === 403) {
      // Redirect to login page
      window.location.href = '/login'
      throw new Error('Authentication required')
    }
    throw new Error(`Failed to fetch places: ${response.statusText}`)
  }

  return response.json() as Promise<PlacesResponse>
}

/**
 * Fetches AI-generated details for a specific place
 */
export async function fetchPlaceDetails(
  params: FetchPlaceDetailsParams
): Promise<PlaceDetails> {
  const {
    placeName,
    placeAddress,
    verboseLevel = 'concise',
    recommendedDurationMinutes = 2,
  } = params

  const response = await fetch(
    `${API_CONFIG.baseUrl}/gen-ai/place-details`,
    {
      method: 'POST',
      headers: getAuthHeaders(),
      body: JSON.stringify({
        place_name: placeName,
        place_address: placeAddress,
        verbose_level: verboseLevel,
        recommended_duration_minutes: recommendedDurationMinutes,
      }),
    }
  )

  if (!response.ok) {
    // Handle authentication errors
    if (response.status === 401 || response.status === 403) {
      // Redirect to login page
      window.location.href = '/login'
      throw new Error('Authentication required')
    }
    throw new Error(`Failed to fetch place details: ${response.statusText}`)
  }

  return response.json() as Promise<PlaceDetails>
}
