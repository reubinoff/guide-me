import { useCallback, useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { motion } from 'framer-motion'
import { Alert, BottomSheet, GuideButton, HamburgerButton, MapBackground, MenuSidebar, PlaceCard, RadiusSlider } from '../../components'
import { useAuth, useLanguage, usePlaces, useSpeech } from '../../hooks'
import { fetchPlaceDetails, type RecentPlace } from '../../api'
import type { Place, PlaceDetails, PlacesResponse } from '../../types'
import styles from './HomePage.module.css'

const DEFAULT_RADIUS = 50
const PLACE_DETAILS_CACHE_KEY = 'guide-me-place-details-cache'

// Create cache key from place ID
const getPlaceCacheKey = (place: Place): string => place.place_id

// Load cached place details from localStorage
const loadCachedDetails = (): Record<string, PlaceDetails> => {
  try {
    const cached = localStorage.getItem(PLACE_DETAILS_CACHE_KEY)
    return cached ? JSON.parse(cached) : {}
  } catch {
    return {}
  }
}

// Save place details to localStorage
const saveCachedDetails = (details: Record<string, PlaceDetails>): void => {
  try {
    localStorage.setItem(PLACE_DETAILS_CACHE_KEY, JSON.stringify(details))
  } catch {
    // Ignore storage errors (e.g., quota exceeded)
  }
}

export function HomePage() {
  const { t } = useTranslation()
  const { user, logout } = useAuth()
  const { data, isLoading, error, fetchData, reset } = usePlaces()
  const { currentLanguage, changeLanguage, supportedLanguages } = useLanguage()
  const { speak, stop, pause, resume, isSpeaking, isPaused } = useSpeech()

  // Key to force GuideButton re-mount and replay animation
  const [buttonKey, setButtonKey] = useState(0)
  const [radius, setRadius] = useState(DEFAULT_RADIUS)

  // Menu state
  const [isMenuOpen, setIsMenuOpen] = useState(false)

  // Selected recent place state (when user clicks on a recent place from the menu)
  const [selectedRecentPlace, setSelectedRecentPlace] = useState<PlacesResponse | null>(null)

  // GenAI expanded state
  const [expandedPlaceId, setExpandedPlaceId] = useState<string | null>(null)
  const [isLoadingDetails, setIsLoadingDetails] = useState(false)
  const [placeDetailsMap, setPlaceDetailsMap] = useState<Record<string, PlaceDetails>>(loadCachedDetails)

  // Speech state - track which place is currently speaking
  const [speakingPlaceId, setSpeakingPlaceId] = useState<string | null>(null)

  // Clear speakingPlaceId when speech ends naturally
  useEffect(() => {
    if (!isSpeaking && speakingPlaceId) {
      setSpeakingPlaceId(null)
    }
  }, [isSpeaking, speakingPlaceId])

  const handleGuideMe = useCallback(() => {
    fetchData(radius)
  }, [fetchData, radius])

  const handleBack = useCallback(() => {
    reset()
    // Clear selected recent place
    setSelectedRecentPlace(null)
    // Stop any ongoing speech
    stop()
    setSpeakingPlaceId(null)
    // Reset GenAI state
    setExpandedPlaceId(null)
    setPlaceDetailsMap({})
    // Increment key to force re-mount and replay entrance animation
    setButtonKey((prev) => prev + 1)
  }, [reset, stop])

  const handleAlertClose = useCallback(() => {
    reset()
    // Clear selected recent place
    setSelectedRecentPlace(null)
    // Stop any ongoing speech
    stop()
    setSpeakingPlaceId(null)
    // Reset GenAI state
    setExpandedPlaceId(null)
    setPlaceDetailsMap({})
    // Increment key to replay button animation after alert
    setButtonKey((prev) => prev + 1)
  }, [reset, stop])

  const handleGenAI = useCallback(async (place: Place) => {
    const cacheKey = getPlaceCacheKey(place)

    // If already expanded with this place, collapse it
    if (expandedPlaceId === place.place_id) {
      setExpandedPlaceId(null)
      return
    }

    // Expand this place
    setExpandedPlaceId(place.place_id)

    // Check in-memory cache first
    if (placeDetailsMap[cacheKey]) {
      return
    }

    // Check localStorage cache (in case state was reset but localStorage has it)
    const cachedFromStorage = loadCachedDetails()
    if (cachedFromStorage[cacheKey]) {
      setPlaceDetailsMap((prev) => ({
        ...prev,
        [cacheKey]: cachedFromStorage[cacheKey],
      }))
      return
    }

    // Fetch details from API
    setIsLoadingDetails(true)
    try {
      const details = await fetchPlaceDetails({
        googlePlaceId: place.place_id,
      })
      setPlaceDetailsMap((prev) => {
        const updated = {
          ...prev,
          [cacheKey]: details,
        }
        // Persist to localStorage
        saveCachedDetails(updated)
        return updated
      })
    } catch (err) {
      console.error('Failed to fetch place details:', err)
      // Optionally collapse on error
      setExpandedPlaceId(null)
    } finally {
      setIsLoadingDetails(false)
    }
  }, [expandedPlaceId, placeDetailsMap])

  const handleCollapse = useCallback(() => {
    setExpandedPlaceId(null)
  }, [])

  const handleWiki = useCallback((place: Place) => {
    console.log('Wiki clicked for:', place.name)
    // Open Wikipedia search in a new tab
    const searchQuery = encodeURIComponent(place.name)
    window.open(`https://en.wikipedia.org/wiki/Special:Search?search=${searchQuery}`, '_blank')
  }, [])

  const handleMaps = useCallback((place: Place) => {
    console.log('Maps clicked for:', place.name)
    // Open in Google Maps
    const { latitude, longitude } = place.coordinates
    window.open(
      `https://www.google.com/maps/search/?api=1&query=${latitude},${longitude}&query_place_id=${place.place_id}`,
      '_blank'
    )
  }, [])

  const handlePlayGuide = useCallback((place: Place, guide: string) => {
    // If this place is already speaking, stop it
    if (speakingPlaceId === place.place_id && isSpeaking) {
      stop()
      setSpeakingPlaceId(null)
      return
    }

    // Stop any other speech and start this one
    stop()
    setSpeakingPlaceId(place.place_id)
    speak(guide, currentLanguage)
  }, [speakingPlaceId, isSpeaking, stop, speak, currentLanguage])

  const handlePauseSpeech = useCallback(() => {
    pause()
  }, [pause])

  const handleResumeSpeech = useCallback(() => {
    resume()
  }, [resume])

  const handleStopSpeech = useCallback(() => {
    stop()
    setSpeakingPlaceId(null)
  }, [stop])

  const handleLogout = useCallback(() => {
    // Stop any ongoing speech
    stop()
    setSpeakingPlaceId(null)
    // Reset state
    reset()
    setExpandedPlaceId(null)
    setPlaceDetailsMap({})
    // Close menu
    setIsMenuOpen(false)
    // Logout
    logout()
  }, [stop, reset, logout])

  const handleMenuToggle = useCallback(() => {
    setIsMenuOpen((prev) => !prev)
  }, [])

  const handleRecentPlaceClick = useCallback((recentPlace: RecentPlace) => {
    // Convert RecentPlace to Place format
    const place: Place = {
      place_id: recentPlace.google_place_id,
      name: recentPlace.place_name,
      category: '',
      coordinates: {
        latitude: recentPlace.latitude,
        longitude: recentPlace.longitude,
      },
      address: recentPlace.address,
      rating: 0,
      user_ratings_total: 0,
      distance_meters: 0,
      vicinity: recentPlace.address,
      types: [],
      thumbnail_url: recentPlace.thumbnail_url || '',
    }

    // Create a synthetic PlacesResponse with just this place
    const syntheticResponse: PlacesResponse = {
      query_location: place.coordinates,
      query_address: place.address,
      radius_meters: 0,
      places: [place],
      total_found: 1,
    }

    // Close the menu
    setIsMenuOpen(false)

    // Set the selected recent place to show in BottomSheet
    setSelectedRecentPlace(syntheticResponse)
  }, [])

  const handleMenuClose = useCallback(() => {
    setIsMenuOpen(false)
  }, [])

  // Use either fetched data or selected recent place
  const displayData = data || selectedRecentPlace
  const isShowingRecentPlace = !!selectedRecentPlace && !data

  return (
    <div className={styles.container}>
      <MapBackground blur={displayData ? 3 : 0} brightness={displayData ? 0.7 : 0.4} />

      {/* Hamburger Menu Button */}
      {!displayData && (
        <HamburgerButton
          isOpen={isMenuOpen}
          onClick={handleMenuToggle}
          ariaLabel={isMenuOpen ? t('menu.close') : t('menu.title')}
        />
      )}

      {/* Menu Sidebar */}
      <MenuSidebar
        isOpen={isMenuOpen}
        onClose={handleMenuClose}
        user={user}
        currentLanguage={currentLanguage}
        supportedLanguages={supportedLanguages}
        onLanguageChange={changeLanguage}
        onLogout={handleLogout}
        onRecentPlaceClick={handleRecentPlaceClick}
      />

      {!displayData && (
        <div className={styles.overlay}>
          <GuideButton
            key={buttonKey}
            onClick={handleGuideMe}
            isLoading={isLoading}
            label={t('home.guideMe')}
          />
        </div>
      )}

      {!isLoading && !displayData && (
        <motion.div
          className={styles.sliderContainer}
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.3 }}
        >
          <RadiusSlider
            value={radius}
            onChange={setRadius}
          />
        </motion.div>
      )}

      {/* Bottom Sheet for results */}
      <BottomSheet
        isOpen={!!displayData}
        onClose={handleBack}
        title={displayData ? (isShowingRecentPlace ? displayData.places[0]?.name : t('home.foundPlaces', { count: displayData.total_found })) : undefined}
        subtitle={displayData?.query_address}
      >
        {displayData && (
          <ul className={styles.placesList}>
            {displayData.places.map((place, index) => (
              <PlaceCard
                key={place.place_id}
                place={place}
                index={index}
                radiusMeters={displayData.radius_meters || 1000}
                onGenAI={handleGenAI}
                onPlayGuide={handlePlayGuide}
                onWiki={handleWiki}
                onMaps={handleMaps}
                isExpanded={expandedPlaceId === place.place_id}
                isLoadingDetails={expandedPlaceId === place.place_id && isLoadingDetails}
                placeDetails={placeDetailsMap[getPlaceCacheKey(place)] || null}
                onCollapse={handleCollapse}
                isSpeaking={speakingPlaceId === place.place_id && isSpeaking}
                isPaused={speakingPlaceId === place.place_id && isPaused}
                onPauseSpeech={handlePauseSpeech}
                onResumeSpeech={handleResumeSpeech}
                onStopSpeech={handleStopSpeech}
              />
            ))}
          </ul>
        )}
      </BottomSheet>

      {error && (
        <Alert
          title={t('home.locationRequired')}
          message={error}
          buttonText={t('common.gotIt')}
          onClose={handleAlertClose}
        />
      )}
    </div>
  )
}
