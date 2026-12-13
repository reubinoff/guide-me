import { describe, it, expect, vi } from 'vitest'
import { render, screen } from '../../test'
import { Alert } from './Alert'

describe('Alert', () => {
  const defaultProps = {
    title: 'Test Title',
    message: 'Test message content',
    onClose: vi.fn(),
  }

  it('renders title and message', () => {
    render(<Alert {...defaultProps} />)

    expect(screen.getByText('Test Title')).toBeInTheDocument()
    expect(screen.getByText('Test message content')).toBeInTheDocument()
  })

  it('renders with default button text', () => {
    render(<Alert {...defaultProps} />)

    expect(screen.getByRole('button', { name: /ok/i })).toBeInTheDocument()
  })

  it('renders with custom button text', () => {
    render(<Alert {...defaultProps} buttonText="Got it" />)

    expect(screen.getByRole('button', { name: /got it/i })).toBeInTheDocument()
  })

  it('calls onClose when button is clicked', async () => {
    const handleClose = vi.fn()
    const { user } = render(<Alert {...defaultProps} onClose={handleClose} />)

    await user.click(screen.getByRole('button'))

    expect(handleClose).toHaveBeenCalledTimes(1)
  })

  it('has alertdialog role for accessibility', () => {
    render(<Alert {...defaultProps} />)

    expect(screen.getByRole('alertdialog')).toBeInTheDocument()
  })
})






