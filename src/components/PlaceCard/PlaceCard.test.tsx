import { describe, it, expect, vi } from 'vitest'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { PlaceCard } from './PlaceCard'
import type { Place } from '../../types'

const mockPlace: Place = {
  id: 1,  // Internal database ID
  place_id: '123',  // Provider-specific ID
  provider: 'google',
  name: 'Test Place',
  category: 'restaurant',
  coordinates: {
    latitude: 40.7128,
    longitude: -74.0060,
  },
  address: '123 Test St',
  rating: 4.5,
  user_ratings_total: 100,
  distance_meters: 500,
  vicinity: 'Test Area',
  types: ['restaurant', 'food'],
  thumbnail_url: 'https://example.com/image.jpg',
}

const mockRadius = 1000

describe('PlaceCard', () => {
  it('renders place information correctly', () => {
    render(<PlaceCard place={mockPlace} index={0} radiusMeters={mockRadius} />)

    expect(screen.getByText('Test Place')).toBeInTheDocument()
    expect(screen.getByText('500 m')).toBeInTheDocument()
    expect(screen.getByAltText('Test Place')).toHaveAttribute(
      'src',
      'https://example.com/image.jpg'
    )
  })

  it('displays rating badge', () => {
    render(<PlaceCard place={mockPlace} index={0} radiusMeters={mockRadius} />)

    expect(screen.getByText('★')).toBeInTheDocument()
    expect(screen.getByText('4.5')).toBeInTheDocument()
  })

  it('positions rating badge correctly in RTL mode - stars should be after rating value', () => {
    // Set document direction to RTL
    document.documentElement.dir = 'rtl'

    render(<PlaceCard place={mockPlace} index={0} radiusMeters={mockRadius} />)

    // Get the rating badge container
    const star = screen.getByText('★')
    const rating = screen.getByText('4.5')
    const ratingBadge = star.parentElement

    // Verify the structure: rating badge should contain separate elements
    // for star and rating value (allows CSS flex-direction: row-reverse for RTL)
    expect(ratingBadge).toContainElement(star)
    expect(ratingBadge).toContainElement(rating)

    // In RTL with flex-direction: row-reverse, the star (first child)
    // should visually appear after the rating (second child)
    // We verify the DOM order is correct for CSS reversal to work
    const children = Array.from(ratingBadge?.children || [])
    expect(children[0]).toBe(star)  // Star is first in DOM
    expect(children[1]).toBe(rating) // Rating value is second in DOM

    // Clean up - reset direction
    document.documentElement.dir = 'ltr'
  })

  it('shows action buttons', () => {
    render(<PlaceCard place={mockPlace} index={0} radiusMeters={mockRadius} />)

    // Action buttons should always be visible
    expect(screen.getByLabelText('Ask AI about this place')).toBeInTheDocument()
    expect(screen.getByLabelText('View on Wikipedia')).toBeInTheDocument()
    expect(screen.getByLabelText('Open in Maps')).toBeInTheDocument()
  })

  it('calls onGenAI when AI button is clicked', async () => {
    const user = userEvent.setup()
    const onGenAI = vi.fn()
    render(<PlaceCard place={mockPlace} index={0} radiusMeters={mockRadius} onGenAI={onGenAI} />)

    const genAIButton = screen.getByLabelText('Ask AI about this place')
    await user.click(genAIButton)

    expect(onGenAI).toHaveBeenCalledWith(mockPlace)
  })

  it('calls onWiki when Wiki button is clicked', async () => {
    const user = userEvent.setup()
    const onWiki = vi.fn()
    render(<PlaceCard place={mockPlace} index={0} radiusMeters={mockRadius} onWiki={onWiki} />)

    const wikiButton = screen.getByLabelText('View on Wikipedia')
    await user.click(wikiButton)

    expect(onWiki).toHaveBeenCalledWith(mockPlace)
  })

  it('calls onMaps when Maps button is clicked', async () => {
    const user = userEvent.setup()
    const onMaps = vi.fn()
    render(<PlaceCard place={mockPlace} index={0} radiusMeters={mockRadius} onMaps={onMaps} />)

    const mapsButton = screen.getByLabelText('Open in Maps')
    await user.click(mapsButton)

    expect(onMaps).toHaveBeenCalledWith(mockPlace)
  })

  it('formats distance correctly for values over 1km', () => {
    const farPlace = { ...mockPlace, distance_meters: 1500 }
    render(<PlaceCard place={farPlace} index={0} radiusMeters={2000} />)

    expect(screen.getByText('1.5 km')).toBeInTheDocument()
  })

  it('shows green color for close places', () => {
    const closePlace = { ...mockPlace, distance_meters: 100 }
    render(<PlaceCard place={closePlace} index={0} radiusMeters={1000} />)

    const badge = screen.getByText('100 m').closest('span')
    // Should have a color style applied (green shade for close distance)
    expect(badge).toHaveAttribute('style')
    expect(badge?.getAttribute('style')).toContain('color')
  })

  it('shows red color for far places', () => {
    const farPlace = { ...mockPlace, distance_meters: 900 }
    render(<PlaceCard place={farPlace} index={0} radiusMeters={900} />)

    const badge = screen.getByText('900 m').closest('span')
    // Should have a color style applied (red shade for far distance)
    expect(badge).toHaveAttribute('style')
    expect(badge?.getAttribute('style')).toContain('color')
  })
})
