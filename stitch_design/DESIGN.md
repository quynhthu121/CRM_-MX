---
name: Modern Retail Electronics
colors:
  surface: '#faf8ff'
  surface-dim: '#d2d9f4'
  surface-bright: '#faf8ff'
  surface-container-lowest: '#ffffff'
  surface-container-low: '#f2f3ff'
  surface-container: '#eaedff'
  surface-container-high: '#e2e7ff'
  surface-container-highest: '#dae2fd'
  on-surface: '#131b2e'
  on-surface-variant: '#414753'
  inverse-surface: '#283044'
  inverse-on-surface: '#eef0ff'
  outline: '#727784'
  outline-variant: '#c1c6d5'
  surface-tint: '#005cba'
  primary: '#004e9f'
  on-primary: '#ffffff'
  primary-container: '#0066cc'
  on-primary-container: '#dfe8ff'
  inverse-primary: '#aac7ff'
  secondary: '#715d00'
  on-secondary: '#ffffff'
  secondary-container: '#fed400'
  on-secondary-container: '#6f5c00'
  tertiary: '#a3002e'
  on-tertiary: '#ffffff'
  tertiary-container: '#d0053e'
  on-tertiary-container: '#ffe1e2'
  error: '#ba1a1a'
  on-error: '#ffffff'
  error-container: '#ffdad6'
  on-error-container: '#93000a'
  primary-fixed: '#d7e3ff'
  primary-fixed-dim: '#aac7ff'
  on-primary-fixed: '#001b3e'
  on-primary-fixed-variant: '#00458e'
  secondary-fixed: '#ffe177'
  secondary-fixed-dim: '#ebc300'
  on-secondary-fixed: '#231b00'
  on-secondary-fixed-variant: '#554500'
  tertiary-fixed: '#ffdada'
  tertiary-fixed-dim: '#ffb3b6'
  on-tertiary-fixed: '#40000c'
  on-tertiary-fixed-variant: '#920028'
  background: '#faf8ff'
  on-background: '#131b2e'
  surface-variant: '#dae2fd'
typography:
  display:
    fontFamily: Inter
    fontSize: 2.5rem
    fontWeight: '700'
    lineHeight: 3rem
    letterSpacing: -0.02em
  headline-lg:
    fontFamily: Inter
    fontSize: 2rem
    fontWeight: '700'
    lineHeight: 2.5rem
    letterSpacing: -0.015em
  headline-lg-mobile:
    fontFamily: Inter
    fontSize: 1.5rem
    fontWeight: '700'
    lineHeight: 2rem
    letterSpacing: -0.01em
  headline-md:
    fontFamily: Inter
    fontSize: 1.5rem
    fontWeight: '600'
    lineHeight: 2rem
    letterSpacing: -0.01em
  headline-sm:
    fontFamily: Inter
    fontSize: 1.25rem
    fontWeight: '600'
    lineHeight: 1.75rem
  title-md:
    fontFamily: Inter
    fontSize: 1.125rem
    fontWeight: '600'
    lineHeight: 1.5rem
  body-lg:
    fontFamily: Inter
    fontSize: 1rem
    fontWeight: '400'
    lineHeight: 1.5rem
  body-md:
    fontFamily: Inter
    fontSize: 0.875rem
    fontWeight: '400'
    lineHeight: 1.25rem
  body-sm:
    fontFamily: Inter
    fontSize: 0.75rem
    fontWeight: '400'
    lineHeight: 1rem
  label-lg:
    fontFamily: Inter
    fontSize: 0.875rem
    fontWeight: '600'
    lineHeight: 1.25rem
  label-md:
    fontFamily: Inter
    fontSize: 0.75rem
    fontWeight: '600'
    lineHeight: 1rem
    letterSpacing: 0.02em
  price-lg:
    fontFamily: Inter
    fontSize: 1.25rem
    fontWeight: '700'
    lineHeight: 1.5rem
  price-sm:
    fontFamily: Inter
    fontSize: 0.875rem
    fontWeight: '500'
    lineHeight: 1.25rem
rounded:
  sm: 0.125rem
  DEFAULT: 0.25rem
  md: 0.375rem
  lg: 0.5rem
  xl: 0.75rem
  full: 9999px
spacing:
  gutter: 1rem
  gutter-desktop: 1.5rem
  margin: 1rem
  margin-tablet: 1.5rem
  margin-desktop: 2rem
  space-xs: 0.25rem
  space-sm: 0.5rem
  space-md: 1rem
  space-lg: 1.5rem
  space-xl: 2.5rem
---

## Brand & Style

This design system delivers a clean, high-conversion, highly credible retail experience tailored for consumer electronics and domestic appliances in Vietnam. The visual direction merges functional minimalism with high-visibility retail utility. 

Key attributes:
- **Trust & Clarity:** Clear structural hierarchies eliminate cognitive friction, presenting technical specifications, promotional incentives, and warranty commitments with authoritative simplicity.
- **Vibrant Commercial Energy:** The energetic blue-and-yellow interplay directs user focus instantaneously toward calls-to-action, installment options (Trả góp 0%), and instant delivery guarantees.
- **Tone:** Professional, accessible, tech-forward, and unequivocally dependable.

## Colors

The palette establishes an immediate sense of operational competence and high-octane retail drive:

- **Primary Electric Blue (`#0066CC`):** Anchors primary brand actions, active states, key navigation bars, links, and high-priority primary buttons.
- **Accent Bright Yellow (`#FFD400`):** Reserved exclusively for promotional callouts, discount banners, rating stars, and high-visibility purchase prompts (such as "Mua Ngay" or Flash Sale flags). Must pair with `#0F172A` text for WCAG AAA legibility.
- **Tertiary Crimson (`#E11D48`):** Directs urgent attention to discount percentages (`-25%`), clearance warnings, and system alert states.
- **Neutral Palette:**
  - Base Text: Dark Slate (`#0F172A`) for crisp, high-contrast readability.
  - Subdued Text: Slate Neutral (`#64748B`) for specs, breadcrumbs, and inactive metadata.
  - Base Canvas: Clean White (`#FFFFFF`).
  - Section Canvas / Surface: Light Gray (`#F5F7FA`) to visually segment product sections and technical specification tables.
  - Structural Outlines: Border Gray (`#E2E8F0`).

## Typography

Inter powers the typography across all viewports to provide superior rendering of complex Vietnamese tone marks and diacritics.

- Use tabular numeric figures (`font-variant-numeric: tabular-nums`) across WooCommerce pricing, order summaries, and technical tables.
- Emphasize commercial figures using `price-lg` in Primary Blue or Tertiary Crimson (`#E11D48`), accompanied by standard strikethrough styling for original retail prices (`price-sm` in `#64748B`).
- Restrict uppercase text exclusively to micro-badges and transactional tags (e.g., "TRẢ GÓP 0%").

## Layout & Spacing

The storefront employs a 12-column fluid grid on desktop (`1280px` max-width container) that transitions cleanly down to standard tablet and mobile viewports:

- **Desktop (1024px+):** 12-column grid, `gutter-desktop` (24px), `margin-desktop` (32px). Product catalogs render on 4-column or 5-column grids.
- **Tablet (768px - 1023px):** 8-column grid, `gutter` (16px), `margin-tablet` (24px). Catalogs reflow to 3 columns.
- **Mobile (Below 768px):** 4-column layout or 2-column card grid, `gutter` (16px), `margin` (16px). Product listings display as a 2-column grid with touch-friendly vertical density.

Spacing scale strictly manages element separation:
- `space-xs` (4px) and `space-sm` (8px): Icon-to-text spacing, rating groupings, and badge insets.
- `space-md` (16px): Internal card padding, form field gaps, and compact product row spacing.
- `space-lg` (24px): Standard block gutters and widget card separation.
- `space-xl` (40px): Section breaks between carousel shelves and category showcases.

## Elevation & Depth

This design system avoids heavy shadows, instead relying on low-contrast structural borders paired with subtle ambient diffusion:

- **Level 0 (Flat / Canvas):** Plain `#FFFFFF` or `#F5F7FA` surfaces framed with `1px solid #E2E8F0`. Used for page backgrounds, raw layout blocks, and specification tables.
- **Level 1 (Card Resting):** Background `#FFFFFF` framed by a `1px solid #E2E8F0` border. No drop shadow.
- **Level 2 (Hover / Active State):** Triggered on hovering cards or interactive widgets: `0 8px 24px -4px rgba(15, 23, 42, 0.08)`. Border color sharpens to `#CBD5E1`.
- **Level 3 (Sticky Nav & Flyouts):** Header banners, sticky mobile purchase bars, and category dropdowns use `0 12px 32px -4px rgba(15, 23, 42, 0.12)`.

## Shapes

The geometric framework defaults to Soft (`roundedness: 1`), keeping lines crisp, technical, and space-efficient for retail layouts:

- Default buttons, input fields, badge containers, and product cards utilize `0.25rem` (4px) border-radius.
- Highlight promo banners and modal dialogs step up to `rounded-lg` (`0.5rem` / 8px).
- Status dots and round quick-action icons use fully rounded circles (`rounded-full`).

## Components

### Buttons
- **Primary ("Thêm Vào Giỏ" / "Mua Ngay"):** Background `#0066CC`, text `#FFFFFF`, font-weight 600. Hover: `#0052A3`. Active: `#004080`.
- **Accent Purchase ("Mua Trả Góp"):** Background `#FFD400`, text `#0F172A`, font-weight 700. Hover: `#E6BF00`.
- **Secondary / Outline:** Background transparent, border `1px solid #0066CC`, text `#0066CC`. Hover: `#F0F7FF`.

### Product Cards (WooCommerce)
- Encased in `#FFFFFF` with `1px solid #E2E8F0` border and `0.25rem` corner radius.
- Padding: `space-md` (16px).
- Image area: Aspect ratio 1:1, centered, with subtle scale-on-hover (1.03x).
- Badge placements: Pinned to top-left (e.g., `-15%` in `#E11D48`, `Trả góp 0%` in `#0066CC`).
- Typography stacking: Category label (`body-sm`), Product title (`title-md`, max 2 lines truncated), Star rating row, Pricing block (Primary bold price alongside strikethrough original price), and mini-spec tags.

### Badges & Chips
- **Installment Badge:** `#EFF6FF` background with `#0066CC` text and `1px solid #BFDBFE` border.
- **Discount Badge:** Solid `#E11D48` background, `#FFFFFF` text, `label-md`.
- **Filter Chips:** `#F5F7FA` surface, `1px solid #E2E8F0`, `#0F172A` text. Selected state: `#0066CC` fill, `#FFFFFF` text.

### Form Inputs
- Height: 44px for optimal mobile touch targets.
- Border: `1px solid #CBD5E1`, background `#FFFFFF`, text `#0F172A`.
- Focus state: Border color `#0066CC` accompanied by `0 0 0 3px rgba(0, 102, 204, 0.15)` ring.

### Checkboxes & Radios
- Square / circular controls with `1.25rem` dimensions.
- Unchecked: `1px solid #CBD5E1`. Checked: Solid `#0066CC` fill with white indicator check/dot.

### Technical Specification Tables
- Alternating row styling: Even rows `#FFFFFF`, odd rows `#F8FAFC`.
- Outer frame: `1px solid #E2E8F0` with padded label and value columns (`space-sm` vertical, `space-md` horizontal).