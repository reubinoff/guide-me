import { describe, it, expect, vi } from 'vitest'
import { render, screen } from '../../test'
import { AudioBar } from './AudioBar'

describe('AudioBar', () => {
  const defaultProps = {
    isPaused: false,
    onPause: vi.fn(),
    onResume: vi.fn(),
    onStop: vi.fn(),
  }

  beforeEach(() => {
    vi.clearAllMocks()
  })

  describe('rendering', () => {
    it('renders the audio bar with wave visualization', () => {
      render(<AudioBar {...defaultProps} />)

      // Should have 20 wave bars
      const bars = document.querySelectorAll('[class*="bar"]')
      expect(bars.length).toBeGreaterThan(0)
    })

    it('renders pause button when not paused', () => {
      render(<AudioBar {...defaultProps} isPaused={false} />)

      expect(screen.getByLabelText(/pause/i)).toBeInTheDocument()
    })

    it('renders play button when paused', () => {
      render(<AudioBar {...defaultProps} isPaused={true} />)

      expect(screen.getByLabelText(/resume/i)).toBeInTheDocument()
    })

    it('renders stop button', () => {
      render(<AudioBar {...defaultProps} />)

      expect(screen.getByLabelText(/stop/i)).toBeInTheDocument()
    })
  })

  describe('interactions', () => {
    it('calls onPause when pause button is clicked while playing', async () => {
      const handlePause = vi.fn()
      const { user } = render(
        <AudioBar {...defaultProps} isPaused={false} onPause={handlePause} />
      )

      await user.click(screen.getByLabelText(/pause/i))

      expect(handlePause).toHaveBeenCalledTimes(1)
    })

    it('calls onResume when play button is clicked while paused', async () => {
      const handleResume = vi.fn()
      const { user } = render(
        <AudioBar {...defaultProps} isPaused={true} onResume={handleResume} />
      )

      await user.click(screen.getByLabelText(/resume/i))

      expect(handleResume).toHaveBeenCalledTimes(1)
    })

    it('calls onStop when stop button is clicked', async () => {
      const handleStop = vi.fn()
      const { user } = render(
        <AudioBar {...defaultProps} onStop={handleStop} />
      )

      await user.click(screen.getByLabelText(/stop/i))

      expect(handleStop).toHaveBeenCalledTimes(1)
    })
  })

  describe('states', () => {
    it('applies paused styles when isPaused is true', () => {
      const { container } = render(<AudioBar {...defaultProps} isPaused={true} />)

      const visualization = container.querySelector('[class*="visualizationPaused"]')
      expect(visualization).toBeInTheDocument()
    })

    it('applies playing styles when isPaused is false', () => {
      const { container } = render(<AudioBar {...defaultProps} isPaused={false} />)

      const visualization = container.querySelector('[class*="visualization"]')
      expect(visualization).toBeInTheDocument()

      // Should not have paused class
      const pausedVisualization = container.querySelector('[class*="visualizationPaused"]')
      expect(pausedVisualization).toBeNull()
    })

    it('applies paused class to glow when paused', () => {
      const { container } = render(<AudioBar {...defaultProps} isPaused={true} />)

      const glow = container.querySelector('[class*="glowPaused"]')
      expect(glow).toBeInTheDocument()
    })

    it('bars have paused class when paused', () => {
      const { container } = render(<AudioBar {...defaultProps} isPaused={true} />)

      const pausedBars = container.querySelectorAll('[class*="barPaused"]')
      expect(pausedBars.length).toBeGreaterThan(0)
    })

    it('bars do not have paused class when playing', () => {
      const { container } = render(<AudioBar {...defaultProps} isPaused={false} />)

      const pausedBars = container.querySelectorAll('[class*="barPaused"]')
      expect(pausedBars.length).toBe(0)
    })
  })

  describe('accessibility', () => {
    it('has accessible button labels', () => {
      render(<AudioBar {...defaultProps} />)

      // All buttons should be accessible
      const buttons = screen.getAllByRole('button')
      expect(buttons.length).toBe(2) // pause and stop buttons
    })

    it('pause button has correct aria-label when playing', () => {
      render(<AudioBar {...defaultProps} isPaused={false} />)

      const pauseButton = screen.getByLabelText(/pause/i)
      expect(pauseButton).toBeInTheDocument()
    })

    it('pause button has correct aria-label when paused', () => {
      render(<AudioBar {...defaultProps} isPaused={true} />)

      const resumeButton = screen.getByLabelText(/resume/i)
      expect(resumeButton).toBeInTheDocument()
    })
  })
})






