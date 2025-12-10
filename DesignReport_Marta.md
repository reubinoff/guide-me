# Guide-me Client Experience Refresh — DesignReport_Marta

## 1. Current Experience Snapshot

### Flow & Layout
The app lives on a single screen where the main CTA, radius slider, and result card swap in and out depending on whether `usePlaces` has data. This linear flow is defined in `HomePage`.

```60:124:src/pages/HomePage/HomePage.tsx
  if (data) {
    return (
      <div className={styles.container}>
        <MapBackground blur={3} brightness={0.7} />
        <div className={styles.overlay}>
          <div className={styles.header}>
            <BackButton onClick={handleBack} />
          </div>
          <div className={styles.resultCard}>
            <h2 className={styles.resultTitle}>
              Found {data.total_found} places
            </h2>
```

### Visual System
The interface leans on glassmorphism, radial gradients, and a single red accent. The CTA is a highly animated circular button, and the slider mimics the same color story.

```10:41:src/components/GuideButton/GuideButton.tsx
export function GuideButton({
  onClick,
  label = 'Guide-me',
  isLoading = false,
  disabled = false,
}: GuideButtonProps) {
  return (
    <button
      className={`${styles.button} ${isLoading ? styles.loading : ''}`}
```

```23:115:src/components/RadiusSlider/RadiusSlider.module.css
.value {
  font-family: 'SF Pro Display', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
  font-size: 2.5rem;
  font-weight: 700;
  background: linear-gradient(135deg, #c0392b 0%, #922b21 50%, #a93226 100%);
```

### Interaction Pattern
Results arrive in a stacked list of tappable cards with a collapsible action row (GenAI, Wikipedia, Maps). The expand affordance is a simple chevron and the action icons are monochrome.

```38:93:src/components/PlaceCard/PlaceCard.tsx
  return (
    <li className={styles.placeCard}>
      <div className={styles.placeItem} onClick={handleCardClick}>
        <img
          src={place.thumbnail_url}
          alt={place.name}
          className={styles.placeThumbnail}
        />
```

### Map Layer
`MapBackground` renders a static blurred PNG with configurable brightness/blur but no interactivity, panning, or depth cues.

```10:24:src/components/MapBackground/MapBackground.tsx
export function MapBackground({ imageSrc, blur = 3, brightness = 0.4 }: MapBackgroundProps) {
  const imageToUse = imageSrc || defaultMapImage

  return (
    <div className={styles.background}>
      <img
        src={imageToUse}
        alt=""
```

### Base Constraints
The viewport is locked to 100vh and hard-capped at 480 px, which delivers a “phone frame” experience on desktop but hampers tablet/desktop scalability.

```36:81:src/index.css
html,
body {
  width: 100%;
  height: 100%;
  overflow: hidden;
  background-color: #0a0a0a;
}
```

### Key Observations
- The single-screen flow is easy to grasp but lacks progressive disclosure, personalization, or proactive guidance.
- Heavy glow effects and static imagery feel dated compared to contemporary spatial UIs (Apple Maps, Google’s Immersive View, Arc Search).
- The action stack (GenAI/Wiki/Maps) is powerful but hidden behind an extra tap and lacks descriptive copy.
- Accessibility gaps: color contrast relies on transparency over imagery, typography scales poorly, and keyboard/focus behavior is minimal.

## 2. Modernization Goals
1. **Establish a flexible visual language** with a neutral base, adaptive color tokens, and motion that signals state changes instead of constant decoration.
2. **Elevate navigation & context** so users always see where they are, what radius is active, and what the system is doing.
3. **Promote discovery & storytelling** via richer card layouts, inline AI summaries, and map interactions.
4. **Improve responsiveness & accessibility** for phones, foldables, tablets, and desktop web.

## 3. Recommendations & Implementation Details

### 3.1 Layout & Responsive System
- Adopt a fluid shell that keeps the app centered on mobile but expands to a split-view on ≥768 px (map on left, results on right). Use CSS container queries and clamp-based spacing.
- Replace the `max-width: 480px` lock with breakpoint-driven `max-width` + `margin: auto` while allowing body scroll. Maintain rounded “device frame” only when viewport width exceeds height.
- Introduce a sticky system bar containing location summary, current radius, and refresh status so CTA/result transitions feel cohesive.

### 3.2 Visual Identity & Theming
- Build a semantic token system (`--color-surface`, `--color-elevation`, `--color-accent`, `--radius-md`, `--shadow-md`). Feed tokens via CSS variables or Tailwind/vanilla-extract for easier theming.
- Shift to a deep–neutral palette (charcoal/ink) with a vibrant gradient accent (tomato → coral) used sparingly. Reserve blur/glass for elevated surfaces only.
- Use modern type pairing: `Inter` or `Space Grotesk` for UI, `Plus Jakarta Sans` for headings. Configure fluid type with `clamp`.

### 3.3 Navigation & CTA Flow
- Transform the Guide CTA into a prominent pill anchored above the slider, pairing iconography (compass) with action text (e.g., “Find close by”). Offer secondary actions: “Surprise me”, “Pick on map”.
- Present step hints (“1. Set radius → 2. Tap Guide → 3. Explore picks”) for first-time users. Store completion in local storage.
- Keep the Back button but morph it into a top app bar with current address, share icon, and search entry for manual queries.

### 3.4 Map Experience
- Replace static PNG with a vector provider (Mapbox GL, MapLibre, Google Maps JS, or MapTiler). Enable tilt, subtle parallax, and highlight the search radius with concentric rings.
- Animate the radius circle when slider changes and use particles/pins for recommended spots.
- Provide AR-esque cues (sunset gradient overlay, noise filter) only during loading; remove persistent blur so the world feels alive.

### 3.5 Places Feed & Cards
- Redesign cards into swipeable sheets with photo, rating badge, tags (e.g., “Landmark • Outdoor”), and estimated walk time. Include inline AI summary (2 lines) with “Ask more” chip.
- Convert the action row into persistent icon buttons with labels (“AI”, “Wikipedia”, “Directions”). Use progressive disclosure for more actions (share, save) via overflow menu.
- Support multi-select to compare up to two locations; allow quick actions like “Queue route”.
- Introduce skeleton loading states that mirror card layout.

### 3.6 Generative & Knowledge Features
- Embed AI quick answers inside the expanded card: show 1–2 highlights fetched from backend, with “Continue in AI chat” CTA launching a modal or drawer.
- Prefetch Wikipedia summaries and show them inline; open the full article in a new tab only if requested.
- Offer itinerary suggestions grouped by themes (“History within 500 m”, “Coffee nearby”) derived from AI clustering.

### 3.7 Radius & Discovery Controls
- Replace single slider with dual-control chip row (e.g., 5 m, 25 m, 100 m) plus “Custom” slider for advanced control. Chips improve one-handed use and readability.
- Add map pinch-to-resize support that syncs with slider. Provide haptic-style snap feedback (via CSS transitions + vibration API on supported devices).
- Visualize environmental context (walking time estimate, weather) near the radius readout.

### 3.8 Feedback, State & Messaging
- Introduce top-of-screen toasts for permission issues rather than full-screen modal, keeping CTA accessible. Reserve modals for irreversible prompts.
- Replace console logs in handlers with dedicated tracking + UI notifications (snackbar, inline status).
- Add microcopy for AI/Maps actions (“Opens in Maps”, “Uses AI credits”) to build trust.

### 3.9 Accessibility & Inclusivity
- Revisit color contrast to exceed WCAG AA (4.5:1). Provide high-contrast mode toggled via OS preference (`prefers-contrast`).
- Ensure keyboard focus outlines are visible on all interactive elements (current styles only cover button focus).
- Support dynamic type: use relative units (`rem`, `em`) and allow vertical scrolling so enlarged text doesn’t overflow the fixed viewport.
- Add haptic and audio cues for key interactions (where supported) with user controls to disable.

### 3.10 Motion & Delight
- Shift from perpetual animations to purposeful motion: CTA pulses only on first load, cards slide with spring physics, AI chips shimmer once.
- Use Framer Motion or Motion One for orchestrated entrance/exit sequences tied to state (loading, results, empty).
- Add parallax between map layer and overlay when device tilts (via `DeviceOrientationEvent` fallback to cursor).

## 4. Implementation Roadmap

| Phase | Focus | Key Tasks |
| --- | --- | --- |
| 1. Foundations | Design tokens, layout shell | Define CSS variables, remove fixed 480 px constraint, build responsive grid, create app bar + system bar |
| 2. Core Experience | Map + discovery | Integrate interactive map provider, implement animated radius, redesign Guide CTA + slider chips, new empty/loading states |
| 3. Content Depth | Cards + AI | Build new PlaceCard with inline summaries, persistent action buttons, AI preview + modal, Wikipedia snippet fetch |
| 4. Delight & Accessibility | Motion + polish | Add purpose-driven animations, focus styles, high-contrast mode, haptics/audio toggles, QA on multiple devices |

## 5. Example Implementation Snippets

### Layout Shell (React + CSS variables)
```tsx
<div className="appShell">
  <aside className="mapPane">{/* MapboxGL viewport */}</aside>
  <section className="contentPane">
    <SystemBar location={activeQuery} radius={radius} />
    <GuidePanel />
    <PlacesFeed />
  </section>
</div>
```

### Semantic Tokens (CSS)
```css
:root {
  --surface: #0e1117;
  --surface-elevated: #161b22;
  --text-primary: #f5f6fa;
  --text-secondary: rgb(245 246 250 / 0.64);
  --accent: linear-gradient(120deg, #ff6b6b, #f06595, #845ef7);
  --radius-lg: 24px;
}
```

### Card IA (pseudo JSX)
```tsx
<Card>
  <header>
    <Badge>8 min walk</Badge>
    <Rating value={4.7} />
  </header>
  <h3>Nelson's Column</h3>
  <p>AI: “Victorian monument honoring Admiral Nelson with panoramic views.”</p>
  <ActionRow>
    <Action icon="sparkles" label="AI chat" />
    <Action icon="wiki" label="Wikipedia" />
    <Action icon="map" label="Directions" />
  </ActionRow>
</Card>
```

## 6. Next Steps
1. Align on target art direction (moodboards referencing Apple Maps, Google Immersive, Arc Search).
2. Produce high-fidelity mockups for mobile portrait, mobile landscape, and desktop split-view.
3. Define tokenized design kit (Figma styles + component library) and mirror tokens in code.
4. Implement roadmap phases sequentially, validating with usability tests (remote unmoderated and on-device).

With these upgrades, Guide-me can evolve from a novelty CTA into a polished exploration assistant that feels native, contextual, and AI-forward.






