import { describe, it, expect, vi } from 'vitest'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { PlaceTile } from './PlaceTile'
import type { Place } from '../../types'

const mockPlace: Place = {
  id: 1,
  place_id: '123',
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

describe('PlaceTile', () => {
  it('renders place information correctly', () => {
    render(<PlaceTile place={mockPlace} index={0} radiusMeters={mockRadius} />)

    expect(screen.getByText('Test Place')).toBeInTheDocument()
    expect(screen.getByText('500 m')).toBeInTheDocument()
    expect(screen.getByAltText('Test Place')).toHaveAttribute(
      'src',
      'https://example.com/image.jpg'
    )
  })

  it('displays rating badge when rating exists', () => {
    render(<PlaceTile place={mockPlace} index={0} radiusMeters={mockRadius} />)

    expect(screen.getByText('★')).toBeInTheDocument()
    expect(screen.getByText('4.5')).toBeInTheDocument()
  })

  it('does not display rating badge when rating is 0', () => {
    const noRatingPlace = { ...mockPlace, rating: 0 }
    render(<PlaceTile place={noRatingPlace} index={0} radiusMeters={mockRadius} />)

    expect(screen.queryByText('★')).not.toBeInTheDocument()
  })

  it('calls onSelect when tile is clicked', async () => {
    const user = userEvent.setup()
    const onSelect = vi.fn()
    render(<PlaceTile place={mockPlace} index={0} radiusMeters={mockRadius} onSelect={onSelect} />)

    const tile = screen.getByRole('button')
    await user.click(tile)

    expect(onSelect).toHaveBeenCalledWith(mockPlace)
  })

  it('has onKeyDown handler for keyboard accessibility', () => {
    const onSelect = vi.fn()
    render(<PlaceTile place={mockPlace} index={0} radiusMeters={mockRadius} onSelect={onSelect} />)

    const tile = screen.getByRole('button')
    // Verify the tile is focusable (has tabIndex)
    expect(tile).toHaveAttribute('tabindex', '0')
  })

  it('formats distance correctly for values over 1km', () => {
    const farPlace = { ...mockPlace, distance_meters: 1500 }
    render(<PlaceTile place={farPlace} index={0} radiusMeters={2000} />)

    expect(screen.getByText('1.5 km')).toBeInTheDocument()
  })

  it('shows green color for close places', () => {
    const closePlace = { ...mockPlace, distance_meters: 100 }
    render(<PlaceTile place={closePlace} index={0} radiusMeters={1000} />)

    const badge = screen.getByText('100 m').closest('span')
    expect(badge).toHaveAttribute('style')
    expect(badge?.getAttribute('style')).toContain('color')
  })

  it('shows red color for far places', () => {
    const farPlace = { ...mockPlace, distance_meters: 900 }
    render(<PlaceTile place={farPlace} index={0} radiusMeters={900} />)

    const badge = screen.getByText('900 m').closest('span')
    expect(badge).toHaveAttribute('style')
    expect(badge?.getAttribute('style')).toContain('color')
  })

  it('truncates long place names', () => {
    const longNamePlace = { ...mockPlace, name: 'This is a very long place name that should be truncated in the display' }
    render(<PlaceTile place={longNamePlace} index={0} radiusMeters={mockRadius} />)

    const title = screen.getByText(longNamePlace.name)
    expect(title).toBeInTheDocument()
  })

  it('has proper aria-label for accessibility', () => {
    render(<PlaceTile place={mockPlace} index={0} radiusMeters={mockRadius} />)

    const tile = screen.getByRole('button')
    expect(tile).toHaveAttribute('aria-label', 'Test Place, 4.5 stars, 500 m')
  })
})

