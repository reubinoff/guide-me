import type { Coordinates, Place, PlacesResponse, SpeechReadiness } from "../types";
import { API_CONFIG } from "./config";
import { getStoredToken, COOKIE_AUTH_PLACEHOLDER } from "./authApi";

interface FetchPlacesParams {
  coordinates: Coordinates;
  radius?: number;
}

interface FetchPlaceDetailsParams {
  placeId: number;  // Internal database ID
}

export interface RecentPlace {
  place_id: number;  // Internal database ID
  provider_id: string;  // Provider-specific ID (Google/OSM)
  provider: string;  // Provider type (google or osm)
  place_name: string;
  address: string;
  latitude: number;
  longitude: number;
  thumbnail_url?: string;
}

interface FetchRecentPlacesParams {
  count?: number;
  since?: string; // ISO 8601 date string
}

/**
 * Get headers with authentication token.
 * Uses HTTP-only cookies as primary auth, Bearer token as fallback.
 */
function getAuthHeaders(): HeadersInit {
  const headers: HeadersInit = {
    "Content-Type": "application/json",
  };

  // Add Bearer token for backward compatibility (but not if it's a placeholder)
  const token = getStoredToken();
  if (token && token !== COOKIE_AUTH_PLACEHOLDER) {
    headers["Authorization"] = `Bearer ${token}`;
  }

  return headers;
}

/**
 * Get fetch options with credentials for HTTP-only cookie auth
 */
function getFetchOptions(method: string, body?: unknown): RequestInit {
  const options: RequestInit = {
    method,
    credentials: 'include', // Send HTTP-only cookies
    headers: getAuthHeaders(),
  };

  if (body) {
    options.body = JSON.stringify(body);
  }

  return options;
}

/**
 * Fetches nearby places from the API based on user's location
 */
export async function fetchPlaces(
  params: FetchPlacesParams,
): Promise<PlacesResponse> {
  const { coordinates, radius } = params;

  const queryParams = new URLSearchParams({
    latitude: coordinates.latitude.toString(),
    longitude: coordinates.longitude.toString(),
  });

  if (radius !== undefined) {
    queryParams.set("radius", radius.toString());
  }

  const response = await fetch(
    `${API_CONFIG.baseUrl}/location/nearby?${queryParams.toString()}`,
    getFetchOptions("GET"),
  );

  if (!response.ok) {
    // Handle authentication errors
    if (response.status === 401 || response.status === 403) {
      // Redirect to login page
      window.location.href = "/login";
      throw new Error("Authentication required");
    }
    throw new Error(`Failed to fetch places: ${response.statusText}`);
  }

  return response.json() as Promise<PlacesResponse>;
}

/**
 * Streams AI-generated details for a specific place as markdown chunks.
 * Uses an AsyncGenerator to yield chunks as they arrive from the server.
 */
export class IncompleteGuideStreamError extends Error {
  constructor(message = "Guide stream ended before completion") {
    super(message);
    this.name = "IncompleteGuideStreamError";
  }
}

interface GuideStreamEvent {
  type: "snapshot" | "complete" | "error";
  text?: string;
  error?: string;
}

export async function* streamPlaceDetails(
  params: FetchPlaceDetailsParams,
  signal?: AbortSignal,
): AsyncGenerator<string, void, unknown> {
  const { placeId } = params;

  const response = await fetch(
    `${API_CONFIG.baseUrl}/gen-ai/place/${placeId}/details`,
    {
      ...getFetchOptions("POST"),
      headers: {
        ...(getFetchOptions("POST").headers || {}),
        Accept: "application/x-ndjson",
      },
      signal,
    },
  );

  if (!response.ok) {
    // Handle authentication errors
    if (response.status === 401 || response.status === 403) {
      // Redirect to login page
      window.location.href = "/login";
      throw new Error("Authentication required");
    }
    // Handle place not found error
    if (response.status === 404) {
      throw new Error(
        "Place not found in database. Please try fetching nearby places first.",
      );
    }
    throw new Error(`Failed to fetch place details: ${response.statusText}`);
  }

  const reader = response.body?.getReader();
  if (!reader) {
    throw new Error("Response body is not readable");
  }

  const decoder = new TextDecoder();
  let buffer = "";
  let completed = false;
  let latest = "";

  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const lines = buffer.split("\n");
      buffer = lines.pop() ?? "";
      for (const line of lines) {
        if (!line.trim()) continue;
        const event = JSON.parse(line) as GuideStreamEvent;
        if (event.type === "snapshot") {
          latest = event.text ?? "";
          yield latest;
        } else if (event.type === "complete") {
          latest = event.text ?? latest;
          completed = true;
          yield latest;
        } else if (event.type === "error") {
          throw new Error(event.error || "Guide stream failed");
        }
      }
    }
    buffer += decoder.decode();
    if (buffer.trim()) {
      const event = JSON.parse(buffer) as GuideStreamEvent;
      if (event.type === "complete") {
        completed = true;
        yield event.text ?? latest;
      } else if (event.type === "snapshot") {
        latest = event.text ?? latest;
        yield latest;
      } else if (event.type === "error") {
        throw new Error(event.error || "Guide stream failed");
      }
    }
    if (!completed) {
      throw new IncompleteGuideStreamError();
    }
  } finally {
    reader.releaseLock();
  }
}

/**
 * Fetches recent places visited by the user
 */
export async function fetchRecentPlaces(
  params: FetchRecentPlacesParams = {},
): Promise<RecentPlace[]> {
  const { count, since } = params;

  const queryParams = new URLSearchParams();

  if (count !== undefined) {
    queryParams.set("count", count.toString());
  }

  if (since !== undefined) {
    queryParams.set("since", since);
  }

  const queryString = queryParams.toString();
  const url = `${API_CONFIG.baseUrl}/places${queryString ? `?${queryString}` : ""}`;

  const response = await fetch(url, getFetchOptions("GET"));

  if (!response.ok) {
    // Handle authentication errors
    if (response.status === 401 || response.status === 403) {
      // Redirect to login page
      window.location.href = "/login";
      throw new Error("Authentication required");
    }
    throw new Error(`Failed to fetch recent places: ${response.statusText}`);
  }

  return response.json() as Promise<RecentPlace[]>;
}

interface PlaceSpeechParams {
  placeId: number;  // Internal database ID
}

/**
 * Triggers background generation of AI speech for a specific place.
 * Returns immediately with 204 No Content while generation happens in background.
 */
export async function generatePlaceSpeech(
  params: PlaceSpeechParams,
): Promise<void> {
  const { placeId } = params;

  const response = await fetch(
    `${API_CONFIG.baseUrl}/gen-ai/place/${placeId}/speech`,
    getFetchOptions("POST"),
  );

  if (!response.ok) {
    if (response.status === 401 || response.status === 403) {
      window.location.href = "/login";
      throw new Error("Authentication required");
    }
    if (response.status === 404) {
      throw new Error("Place not found");
    }
    throw new Error(`Failed to generate speech: ${response.statusText}`);
  }
}

/**
 * Fetches the AI-generated speech audio for a specific place.
 * Returns a Blob containing the MP3 audio data.
 * Throws if speech hasn't been generated yet (404).
 */
export async function getPlaceSpeechAudio(
  params: PlaceSpeechParams,
): Promise<Blob> {
  const { placeId } = params;

  const response = await fetch(
    `${API_CONFIG.baseUrl}/gen-ai/place/${placeId}/speech`,
    getFetchOptions("GET"),
  );

  if (!response.ok) {
    if (response.status === 401 || response.status === 403) {
      window.location.href = "/login";
      throw new Error("Authentication required");
    }
    if (response.status === 404) {
      throw new Error("Speech not available. Please generate it first.");
    }
    throw new Error(`Failed to fetch speech: ${response.statusText}`);
  }

  return response.blob();
}

/**
 * Checks if AI-generated speech for a specific place is ready.
 * Returns true if ready, false if still generating.
 */
export async function checkPlaceSpeechReady(
  params: PlaceSpeechParams,
): Promise<boolean> {
  const { placeId } = params;

  const response = await fetch(
    `${API_CONFIG.baseUrl}/gen-ai/place/${placeId}/speech/ready`,
    getFetchOptions("GET"),
  );

  if (response.status === 401 || response.status === 403) {
    window.location.href = "/login";
    throw new Error("Authentication required");
  }

  if (!response.ok) {
    throw new Error(`Failed to check speech status: ${response.statusText}`);
  }

  const data: SpeechReadiness = await response.json();
  return data.ready;
}

/**
 * Fetches a single place by internal database ID for deep linking.
 * Used when users share a direct link to a specific place.
 */
interface SinglePlaceWire {
  place_id: number;
  provider_id: string;
  provider?: string;
  name: string;
  category: string;
  coordinates: Coordinates;
  address: string;
  rating: number;
  user_ratings_total: number;
  distance_meters: number;
  vicinity: string;
  types: string[];
  thumbnail_url: string;
}

/** Map the backend single-place response onto the client Place shape. */
export function mapSinglePlaceResponse(wire: SinglePlaceWire): Place {
  return {
    id: wire.place_id,
    place_id: wire.provider_id,
    provider: wire.provider,
    name: wire.name,
    category: wire.category,
    coordinates: wire.coordinates,
    address: wire.address,
    rating: wire.rating,
    user_ratings_total: wire.user_ratings_total,
    distance_meters: wire.distance_meters,
    vicinity: wire.vicinity,
    types: wire.types,
    thumbnail_url: wire.thumbnail_url,
  };
}

export async function getPlaceById(placeId: number): Promise<Place> {
  const response = await fetch(
    `${API_CONFIG.baseUrl}/places/${placeId}`,
    getFetchOptions("GET"),
  );

  if (!response.ok) {
    // Handle authentication errors
    if (response.status === 401 || response.status === 403) {
      window.location.href = "/login";
      throw new Error("Authentication required");
    }
    // Handle place not found
    if (response.status === 404) {
      throw new Error("Place not found");
    }
    throw new Error(`Failed to fetch place: ${response.statusText}`);
  }

  const wire = (await response.json()) as SinglePlaceWire;
  return mapSinglePlaceResponse(wire);
}
