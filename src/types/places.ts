export interface Coordinates {
  latitude: number
  longitude: number
}

export interface Place {
  place_id: string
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
  summary: string
  highlights: string[]
  guide: string
  guide_duration_minutes: number
}
