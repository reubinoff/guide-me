import type { Coordinates, PlacesResponse, PlaceDetails } from '../types'
import { API_CONFIG } from './config'

interface FetchPlacesParams {
  coordinates: Coordinates
  radius?: number
}

interface FetchPlaceDetailsParams {
  placeId: string
  placeName: string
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
      headers: {
        'Content-Type': 'application/json',
      },
    }
  )

  if (!response.ok) {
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
  const { placeId, placeName } = params

  const queryParams = new URLSearchParams({
    place_id: placeId,
    place_name: placeName,
  })

  const response = await fetch(
    `${API_CONFIG.baseUrl}/gen-ai/place-details?${queryParams.toString()}`,
    {
      method: 'GET',
      headers: {
        'Content-Type': 'application/json',
      },
    }
  )

  if (!response.ok) {
    throw new Error(`Failed to fetch place details: ${response.statusText}`)
  }

  return response.json() as Promise<PlaceDetails>
}
