import { useCallback, useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { motion, AnimatePresence } from 'framer-motion'
import { Alert, BottomSheet, GuideButton, HamburgerButton, MapBackground, MenuSidebar, PlacesGrid, RadiusSlider } from '../../components'
import { useAuth, useLanguage, usePlaces, usePlaceDetails } from '../../hooks'
import { type RecentPlace, generatePlaceSpeech, getPlaceById } from '../../api'
import type { Place, PlacesResponse } from '../../types'
import styles from './HomePage.module.css'

const DEFAULT_RADIUS = 200

export function HomePage() {
  const { t } = useTranslation()
  const { user, logout } = useAuth()
  const { data, isLoading, error, fetchData, reset } = usePlaces()
  const { currentLanguage, changeLanguage, supportedLanguages } = useLanguage()
  const { details: placeDetailsMap, fetchDetails, cancelStream, reset: resetDetails } = usePlaceDetails()

  // Key to force GuideButton re-mount and replay animation
  const [buttonKey, setButtonKey] = useState(0)
  const [radius, setRadius] = useState(DEFAULT_RADIUS)

  // Menu state
  const [isMenuOpen, setIsMenuOpen] = useState(false)

  // Selected recent place state (when user clicks on a recent place from the menu)
  const [selectedRecentPlace, setSelectedRecentPlace] = useState<PlacesResponse | null>(null)

  // Selected place for detail view (from grid click)
  const [selectedPlace, setSelectedPlace] = useState<Place | null>(null)

  // Deep link state
  const [deepLinkError, setDeepLinkError] = useState<string | null>(null)
  const [isLoadingDeepLink, setIsLoadingDeepLink] = useState(false)

  // Handle deep linking from URL parameter
  useEffect(() => {
    const handleDeepLink = async () => {
      const params = new URLSearchParams(window.location.search)
      const placeIdParam = params.get('placeId')

      if (!placeIdParam) {
        return
      }

      // Parse placeId as number (internal database ID)
      const placeId = parseInt(placeIdParam, 10)
      if (isNaN(placeId)) {
        setDeepLinkError(t('home.invalidPlaceId'))
        window.history.replaceState({}, '', '/')
        return
      }

      setIsLoadingDeepLink(true)
      setDeepLinkError(null)

      try {
        // Fetch the shared place
        const place = await getPlaceById(placeId)

        // Create synthetic PlacesResponse with just this place
        const syntheticResponse: PlacesResponse = {
          query_location: place.coordinates,
          query_address: place.address,
          radius_meters: 0,
          places: [place],
          total_found: 1,
        }

        // Set the selected place to show in BottomSheet
        setSelectedRecentPlace(syntheticResponse)

        // Auto-select the place for detail view
        setSelectedPlace(place)

        // Trigger AI details generation
        try {
          await generatePlaceSpeech({ placeId: place.id })
          await fetchDetails(place.id)
        } catch (err) {
          console.error('Failed to fetch AI details for shared place:', err)
          // Don't fail the whole deep link if just AI details fail
        }

        // Clean up URL parameter
        window.history.replaceState({}, '', '/')
      } catch (err) {
        console.error('Failed to load shared place:', err)
        setDeepLinkError(
          err instanceof Error && err.message === 'Place not found'
            ? t('home.placeNotFound')
            : t('home.failedToLoadPlace')
        )
        // Clean up URL parameter even on error
        window.history.replaceState({}, '', '/')
      } finally {
        setIsLoadingDeepLink(false)
      }
    }

    handleDeepLink()
  }, [fetchDetails, t])

  const handleGuideMe = useCallback(() => {
    fetchData(radius)
  }, [fetchData, radius])

  const handleBack = useCallback(() => {
    reset()
    // Clear selected recent place
    setSelectedRecentPlace(null)
    // Reset selected place
    setSelectedPlace(null)
    resetDetails()
    // Increment key to force re-mount and replay entrance animation
    setButtonKey((prev) => prev + 1)
  }, [reset, resetDetails])

  const handleAlertClose = useCallback(() => {
    reset()
    // Clear selected recent place
    setSelectedRecentPlace(null)
    // Reset selected place
    setSelectedPlace(null)
    resetDetails()
    // Increment key to replay button animation after alert
    setButtonKey((prev) => prev + 1)
  }, [reset, resetDetails])

  // Handle place selection from grid - auto-trigger GenAI
  const handleSelectPlace = useCallback(async (place: Place) => {
    const placeId = place.id

    // Select the place for detail view
    setSelectedPlace(place)

    try {
      // First, trigger speech generation in the background
      await generatePlaceSpeech({ placeId })

      // Then start streaming fetch (hook handles caching internally)
      await fetchDetails(placeId)
    } catch (err) {
      console.error('Failed to fetch place details:', err)
      // Don't deselect on error - still show the place
    }
  }, [fetchDetails])

  // Handle back from detail view to grid
  const handleBackToGrid = useCallback(() => {
    if (selectedPlace) {
      cancelStream(selectedPlace.id)
    }
    setSelectedPlace(null)
  }, [selectedPlace, cancelStream])

  const handleWiki = useCallback((place: Place) => {
    console.log('Wiki clicked for:', place.name)
    // Open Wikipedia search in a new tab
    const searchQuery = encodeURIComponent(place.name)
    window.open(`https://en.wikipedia.org/wiki/Special:Search?search=${searchQuery}`, '_blank')
  }, [])

  const handleMaps = useCallback((place: Place) => {
    console.log('Maps clicked for:', place.name)
    // Open in Google Maps - use provider_id (place_id) for Google Maps links
    const { latitude, longitude } = place.coordinates
    window.open(
      `https://www.google.com/maps/search/?api=1&query=${latitude},${longitude}&query_place_id=${place.place_id}`,
      '_blank'
    )
  }, [])

  const handleLogout = useCallback(() => {
    // Reset state
    reset()
    setSelectedPlace(null)
    resetDetails()
    // Close menu
    setIsMenuOpen(false)
    // Logout
    logout()
  }, [reset, resetDetails, logout])

  const handleMenuToggle = useCallback(() => {
    setIsMenuOpen((prev) => !prev)
  }, [])

  const handleRecentPlaceClick = useCallback(async (recentPlace: RecentPlace) => {
    // Convert RecentPlace to Place format
    const place: Place = {
      id: recentPlace.place_id,  // Internal database ID
      place_id: recentPlace.provider_id,  // Provider-specific ID for Google Maps
      provider: recentPlace.provider,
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

    // Auto-select the place for detail view
    setSelectedPlace(place)

    // Trigger AI details
    try {
      await generatePlaceSpeech({ placeId: place.id })
      await fetchDetails(place.id)
    } catch (err) {
      console.error('Failed to fetch AI details:', err)
    }
  }, [fetchDetails])

  const handleMenuClose = useCallback(() => {
    setIsMenuOpen(false)
  }, [])

  // Use either fetched data or selected recent place
  const displayData = data || selectedRecentPlace
  const isShowingRecentPlace = !!selectedRecentPlace && !data

  // Get the title for the bottom sheet
  const getBottomSheetTitle = () => {
    if (selectedPlace) {
      return selectedPlace.name
    }
    if (isShowingRecentPlace) {
      return displayData?.places[0]?.name ?? ''
    }
    return t('home.foundPlaces', { count: displayData?.total_found ?? 0 })
  }

  return (
    <div className={styles.container}>
      <MapBackground blur={displayData ? 3 : 0} brightness={displayData ? 0.7 : 0.4} />

      {/* Hamburger Menu Button */}
      {!displayData && !isLoadingDeepLink && (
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

      {!displayData && !isLoadingDeepLink && (
        <div className={styles.overlay}>
          <GuideButton
            key={buttonKey}
            onClick={handleGuideMe}
            isLoading={isLoading}
            label={t('home.guideMe')}
          />
        </div>
      )}

      {isLoadingDeepLink && (
        <div className={styles.overlay}>
          <GuideButton
            key="deep-link-loading"
            onClick={() => {}}
            isLoading={true}
            label={t('common.loading')}
          />
        </div>
      )}

      {!isLoading && !displayData && !isLoadingDeepLink && (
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
      <AnimatePresence mode="wait">
        {displayData && (
          <BottomSheet
            key="bottom-sheet"
            isOpen={!!displayData}
            onClose={handleBack}
            title={getBottomSheetTitle()}
            subtitle={displayData.query_address}
          >
            <PlacesGrid
              places={displayData.places}
              radiusMeters={displayData.radius_meters || 1000}
              selectedPlace={selectedPlace}
              placeDetails={selectedPlace ? placeDetailsMap[String(selectedPlace.id)] || null : null}
              onSelectPlace={handleSelectPlace}
              onBack={handleBackToGrid}
              onWiki={handleWiki}
              onMaps={handleMaps}
            />
          </BottomSheet>
        )}
      </AnimatePresence>

      {error && (
        <Alert
          title={t('home.locationRequired')}
          message={error}
          buttonText={t('common.gotIt')}
          onClose={handleAlertClose}
        />
      )}

      {deepLinkError && (
        <Alert
          title={t('common.error')}
          message={deepLinkError}
          buttonText={t('common.gotIt')}
          onClose={() => setDeepLinkError(null)}
        />
      )}
    </div>
  )
}
