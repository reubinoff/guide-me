import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, screen } from '../../test'
import { MenuSidebar } from './MenuSidebar'
import type { User } from '../../types'

const mockUser: User = {
  email: 'test@example.com',
  name: 'Test User',
  google_id: '123',
  picture: 'https://example.com/avatar.jpg',
}

const defaultProps = {
  isOpen: false,
  onClose: vi.fn(),
  user: mockUser,
  currentLanguage: 'en' as const,
  supportedLanguages: ['en', 'he'] as const,
  onLanguageChange: vi.fn(),
  onLogout: vi.fn(),
}

describe('MenuSidebar', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it('does not render when closed', () => {
    render(<MenuSidebar {...defaultProps} isOpen={false} />)

    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
  })

  it('renders when open', () => {
    render(<MenuSidebar {...defaultProps} isOpen={true} />)

    expect(screen.getByRole('dialog')).toBeInTheDocument()
  })

  it('displays user information', () => {
    render(<MenuSidebar {...defaultProps} isOpen={true} />)

    expect(screen.getByText('Test User')).toBeInTheDocument()
    expect(screen.getByText('test@example.com')).toBeInTheDocument()
    expect(screen.getByAltText('Test User')).toHaveAttribute('src', 'https://example.com/avatar.jpg')
  })

  it('displays user without picture', () => {
    const userWithoutPicture = { ...mockUser, picture: undefined }
    render(<MenuSidebar {...defaultProps} isOpen={true} user={userWithoutPicture} />)

    expect(screen.getByText('Test User')).toBeInTheDocument()
    expect(screen.queryByAltText('Test User')).not.toBeInTheDocument()
  })

  it('renders language selector with current language', () => {
    render(<MenuSidebar {...defaultProps} isOpen={true} />)

    const select = screen.getByRole('combobox', { name: /select language/i })
    expect(select).toHaveValue('en')
  })

  it('calls onLanguageChange when language is changed', async () => {
    const handleLanguageChange = vi.fn()
    const { user } = render(
      <MenuSidebar {...defaultProps} isOpen={true} onLanguageChange={handleLanguageChange} />
    )

    const select = screen.getByRole('combobox', { name: /select language/i })
    await user.selectOptions(select, 'he')

    expect(handleLanguageChange).toHaveBeenCalledWith('he')
  })

  it('renders logout button', () => {
    render(<MenuSidebar {...defaultProps} isOpen={true} />)

    expect(screen.getByRole('button', { name: /logout/i })).toBeInTheDocument()
  })

  it('calls onLogout when logout button is clicked', async () => {
    const handleLogout = vi.fn()
    const { user } = render(<MenuSidebar {...defaultProps} isOpen={true} onLogout={handleLogout} />)

    await user.click(screen.getByRole('button', { name: /logout/i }))

    expect(handleLogout).toHaveBeenCalledTimes(1)
  })

  it('calls onClose when backdrop is clicked', async () => {
    const handleClose = vi.fn()
    const { user } = render(<MenuSidebar {...defaultProps} isOpen={true} onClose={handleClose} />)

    // Click the overlay/backdrop
    const overlay = document.querySelector('[aria-hidden="true"]')
    expect(overlay).toBeInTheDocument()

    if (overlay) {
      await user.click(overlay)
      expect(handleClose).toHaveBeenCalledTimes(1)
    }
  })

  it('closes on Escape key press', async () => {
    const handleClose = vi.fn()
    const { user } = render(<MenuSidebar {...defaultProps} isOpen={true} onClose={handleClose} />)

    await user.keyboard('{Escape}')

    expect(handleClose).toHaveBeenCalledTimes(1)
  })

  it('does not close on Escape when menu is closed', async () => {
    const handleClose = vi.fn()
    const { user } = render(<MenuSidebar {...defaultProps} isOpen={false} onClose={handleClose} />)

    await user.keyboard('{Escape}')

    expect(handleClose).not.toHaveBeenCalled()
  })

  it('prevents body scroll when open', () => {
    const { rerender } = render(<MenuSidebar {...defaultProps} isOpen={false} />)

    expect(document.body.style.overflow).toBe('')

    rerender(<MenuSidebar {...defaultProps} isOpen={true} />)

    expect(document.body.style.overflow).toBe('hidden')

    rerender(<MenuSidebar {...defaultProps} isOpen={false} />)

    expect(document.body.style.overflow).toBe('')
  })

  it('has proper accessibility attributes', () => {
    render(<MenuSidebar {...defaultProps} isOpen={true} />)

    const dialog = screen.getByRole('dialog')
    expect(dialog).toHaveAttribute('aria-modal', 'true')
    expect(dialog).toHaveAttribute('aria-label')
  })

  it('displays placeholder text for future settings', () => {
    render(<MenuSidebar {...defaultProps} isOpen={true} />)

    expect(screen.getByText(/more settings coming soon/i)).toBeInTheDocument()
  })

  it('renders null user gracefully', () => {
    render(<MenuSidebar {...defaultProps} isOpen={true} user={null} />)

    expect(screen.getByRole('dialog')).toBeInTheDocument()
    expect(screen.queryByText('Test User')).not.toBeInTheDocument()
  })

  it('renders all supported languages in selector', () => {
    render(<MenuSidebar {...defaultProps} isOpen={true} />)

    const select = screen.getByRole('combobox', { name: /select language/i })
    const options = Array.from(select.querySelectorAll('option'))

    expect(options).toHaveLength(2)
    expect(options[0]).toHaveValue('en')
    expect(options[1]).toHaveValue('he')
  })
})
