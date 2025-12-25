import type { Coordinates, Place, PlacesResponse } from "../types";
import { API_CONFIG } from "./config";
import { getStoredToken, COOKIE_AUTH_PLACEHOLDER } from "./authApi";

interface FetchPlacesParams {
  coordinates: Coordinates;
  radius?: number;
}

interface FetchPlaceDetailsParams {
  googlePlaceId: string;
}

export interface RecentPlace {
  place_id: number;
  google_place_id: string;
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
export async function* streamPlaceDetails(
  params: FetchPlaceDetailsParams,
  signal?: AbortSignal,
): AsyncGenerator<string, void, unknown> {
  const { googlePlaceId } = params;

  const response = await fetch(
    `${API_CONFIG.baseUrl}/gen-ai/place/${googlePlaceId}/details`,
    {
      ...getFetchOptions("POST"),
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

  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      yield decoder.decode(value, { stream: true });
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
  googlePlaceId: string;
}

/**
 * Triggers background generation of AI speech for a specific place.
 * Returns immediately with 204 No Content while generation happens in background.
 */
export async function generatePlaceSpeech(
  params: PlaceSpeechParams,
): Promise<void> {
  const { googlePlaceId } = params;

  const response = await fetch(
    `${API_CONFIG.baseUrl}/gen-ai/place/${googlePlaceId}/speech`,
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
  const { googlePlaceId } = params;

  const response = await fetch(
    `${API_CONFIG.baseUrl}/gen-ai/place/${googlePlaceId}/speech`,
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
 * Returns true if ready (200), false if still generating (404).
 */
export async function checkPlaceSpeechReady(
  params: PlaceSpeechParams,
): Promise<boolean> {
  const { googlePlaceId } = params;

  const response = await fetch(
    `${API_CONFIG.baseUrl}/gen-ai/place/${googlePlaceId}/speech/ready`,
    getFetchOptions("GET"),
  );

  if (response.status === 200) {
    return true;
  }

  if (response.status === 404) {
    return false;
  }

  if (response.status === 401 || response.status === 403) {
    window.location.href = "/login";
    throw new Error("Authentication required");
  }

  throw new Error(`Failed to check speech status: ${response.statusText}`);
}

/**
 * Fetches a single place by Google Place ID for deep linking.
 * Used when users share a direct link to a specific place.
 */
export async function getPlaceById(placeId: string): Promise<Place> {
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

  return response.json() as Promise<Place>;
}
