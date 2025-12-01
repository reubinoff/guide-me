import { describe, it, expect, vi } from 'vitest'
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { PlaceCard } from './PlaceCard'
import type { Place } from '../../types'

const mockPlace: Place = {
  place_id: '123',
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

describe('PlaceCard', () => {
  it('renders place information correctly', () => {
    render(<PlaceCard place={mockPlace} />)

    expect(screen.getByText('Test Place')).toBeInTheDocument()
    expect(screen.getByText('500m')).toBeInTheDocument()
    expect(screen.getByAltText('Test Place')).toHaveAttribute(
      'src',
      'https://example.com/image.jpg'
    )
  })

  it('shows expand icon initially', () => {
    render(<PlaceCard place={mockPlace} />)

    expect(screen.getByText('▶')).toBeInTheDocument()
  })

  it('toggles submenu when clicked', async () => {
    const user = userEvent.setup()
    render(<PlaceCard place={mockPlace} />)

    // Submenu should not be visible initially
    expect(screen.queryByLabelText('Ask AI about this place')).not.toBeInTheDocument()

    // Click to open submenu
    const placeItem = screen.getByText('Test Place').closest('div')
    if (placeItem) {
      await user.click(placeItem)
    }

    // Submenu should now be visible
    await waitFor(() => {
      expect(screen.getByLabelText('Ask AI about this place')).toBeInTheDocument()
      expect(screen.getByLabelText('View on Wikipedia')).toBeInTheDocument()
      expect(screen.getByLabelText('Open in Maps')).toBeInTheDocument()
    })

    // Expand icon should change
    expect(screen.getByText('▼')).toBeInTheDocument()
  })

  it('calls onGenAI when AI button is clicked', async () => {
    const user = userEvent.setup()
    const onGenAI = vi.fn()
    render(<PlaceCard place={mockPlace} onGenAI={onGenAI} />)

    // Open submenu
    const placeItem = screen.getByText('Test Place').closest('div')
    if (placeItem) {
      await user.click(placeItem)
    }

    // Click AI button
    const genAIButton = await screen.findByLabelText('Ask AI about this place')
    await user.click(genAIButton)

    expect(onGenAI).toHaveBeenCalledWith(mockPlace)
  })

  it('calls onWiki when Wiki button is clicked', async () => {
    const user = userEvent.setup()
    const onWiki = vi.fn()
    render(<PlaceCard place={mockPlace} onWiki={onWiki} />)

    // Open submenu
    const placeItem = screen.getByText('Test Place').closest('div')
    if (placeItem) {
      await user.click(placeItem)
    }

    // Click Wiki button
    const wikiButton = await screen.findByLabelText('View on Wikipedia')
    await user.click(wikiButton)

    expect(onWiki).toHaveBeenCalledWith(mockPlace)
  })

  it('calls onMaps when Maps button is clicked', async () => {
    const user = userEvent.setup()
    const onMaps = vi.fn()
    render(<PlaceCard place={mockPlace} onMaps={onMaps} />)

    // Open submenu
    const placeItem = screen.getByText('Test Place').closest('div')
    if (placeItem) {
      await user.click(placeItem)
    }

    // Click Maps button
    const mapsButton = await screen.findByLabelText('Open in Maps')
    await user.click(mapsButton)

    expect(onMaps).toHaveBeenCalledWith(mockPlace)
  })

  it('closes submenu after clicking a button', async () => {
    const user = userEvent.setup()
    const onGenAI = vi.fn()
    render(<PlaceCard place={mockPlace} onGenAI={onGenAI} />)

    // Open submenu
    const placeItem = screen.getByText('Test Place').closest('div')
    if (placeItem) {
      await user.click(placeItem)
    }

    // Click AI button
    const genAIButton = await screen.findByLabelText('Ask AI about this place')
    await user.click(genAIButton)

    // Submenu should close
    await waitFor(() => {
      expect(screen.queryByLabelText('Ask AI about this place')).not.toBeInTheDocument()
    })
  })

  it('stops event propagation when clicking submenu buttons', async () => {
    const user = userEvent.setup()
    const onGenAI = vi.fn()
    render(<PlaceCard place={mockPlace} onGenAI={onGenAI} />)

    // Open submenu
    const placeItem = screen.getByText('Test Place').closest('div')
    if (placeItem) {
      await user.click(placeItem)
    }

    // Click AI button - submenu should close but not toggle again
    const genAIButton = await screen.findByLabelText('Ask AI about this place')
    await user.click(genAIButton)

    expect(onGenAI).toHaveBeenCalledTimes(1)
  })
})

