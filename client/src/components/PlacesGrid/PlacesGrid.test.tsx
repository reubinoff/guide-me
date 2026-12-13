import { describe, it, expect, vi } from 'vitest'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { PlacesGrid } from './PlacesGrid'
import type { Place } from '../../types'

const mockPlaces: Place[] = [
  {
    id: 1,
    place_id: '123',
    provider: 'google',
    name: 'Place One',
    category: 'restaurant',
    coordinates: { latitude: 40.7128, longitude: -74.0060 },
    address: '123 Test St',
    rating: 4.5,
    user_ratings_total: 100,
    distance_meters: 500,
    vicinity: 'Test Area',
    types: ['restaurant'],
    thumbnail_url: 'https://example.com/image1.jpg',
  },
  {
    id: 2,
    place_id: '456',
    provider: 'google',
    name: 'Place Two',
    category: 'cafe',
    coordinates: { latitude: 40.7129, longitude: -74.0061 },
    address: '456 Test Ave',
    rating: 4.2,
    user_ratings_total: 50,
    distance_meters: 800,
    vicinity: 'Test Area 2',
    types: ['cafe'],
    thumbnail_url: 'https://example.com/image2.jpg',
  },
  {
    id: 3,
    place_id: '789',
    provider: 'google',
    name: 'Place Three',
    category: 'museum',
    coordinates: { latitude: 40.7130, longitude: -74.0062 },
    address: '789 Test Blvd',
    rating: 4.8,
    user_ratings_total: 200,
    distance_meters: 300,
    vicinity: 'Test Area 3',
    types: ['museum'],
    thumbnail_url: 'https://example.com/image3.jpg',
  },
]

const defaultProps = {
  places: mockPlaces,
  radiusMeters: 1000,
  selectedPlace: null,
  placeDetails: null,
  onSelectPlace: vi.fn(),
  onBack: vi.fn(),
  onWiki: vi.fn(),
  onMaps: vi.fn(),
}

describe('PlacesGrid', () => {
  it('renders grid of places when no place is selected', () => {
    render(<PlacesGrid {...defaultProps} />)

    expect(screen.getByText('Place One')).toBeInTheDocument()
    expect(screen.getByText('Place Two')).toBeInTheDocument()
    expect(screen.getByText('Place Three')).toBeInTheDocument()
  })

  it('calls onSelectPlace when a tile is clicked', async () => {
    const user = userEvent.setup()
    const onSelectPlace = vi.fn()
    render(<PlacesGrid {...defaultProps} onSelectPlace={onSelectPlace} />)

    const tiles = screen.getAllByRole('button')
    await user.click(tiles[0])

    expect(onSelectPlace).toHaveBeenCalledWith(mockPlaces[0])
  })

  it('shows detail view when a place is selected', () => {
    render(<PlacesGrid {...defaultProps} selectedPlace={mockPlaces[0]} />)

    // Should show back button
    expect(screen.getByText('Back')).toBeInTheDocument()
    // Should show selected place name
    expect(screen.getByText('Place One')).toBeInTheDocument()
    // Other places should not be visible
    expect(screen.queryByText('Place Two')).not.toBeInTheDocument()
    expect(screen.queryByText('Place Three')).not.toBeInTheDocument()
  })

  it('calls onBack when back button is clicked in detail view', async () => {
    const user = userEvent.setup()
    const onBack = vi.fn()
    render(<PlacesGrid {...defaultProps} selectedPlace={mockPlaces[0]} onBack={onBack} />)

    const backButton = screen.getByText('Back')
    await user.click(backButton)

    expect(onBack).toHaveBeenCalled()
  })

  it('shows action buttons in detail view', () => {
    render(<PlacesGrid {...defaultProps} selectedPlace={mockPlaces[0]} />)

    expect(screen.getByLabelText('View on Wikipedia')).toBeInTheDocument()
    expect(screen.getByLabelText('Open in Maps')).toBeInTheDocument()
    expect(screen.getByLabelText('Share')).toBeInTheDocument()
  })

  it('calls onWiki when Wiki button is clicked in detail view', async () => {
    const user = userEvent.setup()
    const onWiki = vi.fn()
    render(<PlacesGrid {...defaultProps} selectedPlace={mockPlaces[0]} onWiki={onWiki} />)

    const wikiButton = screen.getByLabelText('View on Wikipedia')
    await user.click(wikiButton)

    expect(onWiki).toHaveBeenCalledWith(mockPlaces[0])
  })

  it('calls onMaps when Maps button is clicked in detail view', async () => {
    const user = userEvent.setup()
    const onMaps = vi.fn()
    render(<PlacesGrid {...defaultProps} selectedPlace={mockPlaces[0]} onMaps={onMaps} />)

    const mapsButton = screen.getByLabelText('Open in Maps')
    await user.click(mapsButton)

    expect(onMaps).toHaveBeenCalledWith(mockPlaces[0])
  })

  it('displays all places in grid view', () => {
    render(<PlacesGrid {...defaultProps} />)

    const tiles = screen.getAllByRole('button')
    expect(tiles).toHaveLength(mockPlaces.length)
  })
})

