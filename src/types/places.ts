export interface Coordinates {
  latitude: number
  longitude: number
}

export interface Place {
  id: number  // Internal database ID - use this for API calls
  place_id: string  // Provider-specific ID (Google/OSM) - use for Google Maps links
  provider?: string  // Place data provider (google or osm)
  name: string
  category: string
  coordinates: Coordinates
  address: string
  rating: number
  user_ratings_total: number
  distance_meters: number
  vicinity: string
  types: string[]
  thumbnail_url: string
}

export interface PlacesResponse {
  query_location: Coordinates
  query_address: string
  radius_meters: number
  places: Place[]
  total_found: number
}

export interface PlaceDetails {
  markdown: string
  isStreaming: boolean
}

export interface SpeechReadiness {
  ready: boolean
}
