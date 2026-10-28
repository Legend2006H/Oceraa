---
name: Oceraa Design System
description: Institutional On-Screen Evaluation Copilot for Indian Engineering Colleges. Built on shadcn/ui + Tailwind CSS with high-density workbench layouts and distinct provisional/approved visual semantics.
colors:
  # Base surfaces (Slate palette)
  surface-base: '#0B0F19'
  surface-card: '#111827'
  surface-card-hover: '#1F2937'
  surface-overlay: '#1E293B'
  border-subtle: '#334155'
  border-strong: '#475569'
  text-primary: '#F8FAFC'
  text-secondary: '#94A3B8'
  text-muted: '#64748B'

  # Brand & Accent
  primary: '#2563EB'
  primary-hover: '#1D4ED8'
  primary-foreground: '#FFFFFF'
  accent-indigo: '#6366F1'

  # Status Semantics (Critical for Evaluation Clarity)
  status-provisional-bg: '#451A03'
  status-provisional-border: '#D97706'
  status-provisional-text: '#FBBF24'
  
  status-approved-bg: '#064E3B'
  status-approved-border: '#059669'
  status-approved-text: '#34D399'

  status-warning-bg: '#4A044E'
  status-warning-border: '#C026D3'
  status-warning-text: '#F472B6'

  status-danger-bg: '#450A0A'
  status-danger-border: '#DC2626'
  status-danger-text: '#F87171'

  # Evidence Highlight Colors (Text overlays on scans)
  highlight-match: 'rgba(56, 189, 248, 0.25)'
  highlight-match-border: '#38BDF8'
  highlight-missing: 'rgba(239, 68, 68, 0.2)'
  highlight-missing-border: '#EF4444'

typography:
  display:
    fontFamily: 'Inter, system-ui, sans-serif'
    fontSize: 28px
    fontWeight: '700'
    lineHeight: '1.2'
    letterSpacing: -0.02em
  heading-lg:
    fontFamily: 'Inter, system-ui, sans-serif'
    fontSize: 20px
    fontWeight: '600'
    lineHeight: '1.3'
    letterSpacing: -0.01em
  heading-md:
    fontFamily: 'Inter, system-ui, sans-serif'
    fontSize: 16px
    fontWeight: '600'
    lineHeight: '1.4'
  body:
    fontFamily: 'Inter, system-ui, sans-serif'
    fontSize: 14px
    fontWeight: '400'
    lineHeight: '1.5'
  body-sm:
    fontFamily: 'Inter, system-ui, sans-serif'
    fontSize: 12px
    fontWeight: '400'
    lineHeight: '1.4'
  mono:
    fontFamily: 'JetBrains Mono, Menlo, monospace'
    fontSize: 13px
    fontWeight: '500'
    lineHeight: '1.4'

rounded:
  sm: 4px
  md: 6px
  lg: 8px
  full: 9999px

spacing:
  gutter-desktop: 24px
  gutter-mobile: 16px
  workbench-padding: 12px
  card-padding: 16px
  element-gap: 8px

components:
  badge-provisional:
    background: '{colors.status-provisional-bg}'
    border: '1px dashed {colors.status-provisional-border}'
    color: '{colors.status-provisional-text}'
    radius: '{rounded.full}'
  badge-approved:
    background: '{colors.status-approved-bg}'
    border: '1px solid {colors.status-approved-border}'
    color: '{colors.status-approved-text}'
    radius: '{rounded.full}'
  badge-review-required:
    background: '{colors.status-danger-bg}'
    border: '1px solid {colors.status-danger-border}'
    color: '{colors.status-danger-text}'
    radius: '{rounded.full}'
  workbench-card:
    background: '{colors.surface-card}'
    border: '1px solid {colors.border-subtle}'
    radius: '{rounded.md}'
  evidence-pill:
    background: '{colors.surface-overlay}'
    border-left: '3px solid {colors.primary}'
    radius: '{rounded.sm}'
---

# Oceraa Visual Design System

## 1. Brand & Style
Oceraa is an institutional-grade evaluation workbench for engineering educators. The aesthetic posture communicates **rigor, precision, and low-cognitive-load focus**. It avoids playful consumer gamification, fluffy illustrations, or decorative animations. When a professor is grading 120 technical exams back-to-back, every square pixel must serve legibility, quick verification, and zero distraction.

The system uses a dark slate theme by default (`{colors.surface-base}`) to minimize eye strain during hours-long evening grading sessions. High-contrast status badges immediately communicate the academic standing of every score.

## 2. Colors
* `{colors.surface-base}` & `{colors.surface-card}`: Deep slate grays that establish depth and contrast without harsh true-black clipping.
* `{colors.primary}`: Academic cobalt blue used exclusively for primary user interactions (e.g., "Confirm Mark", "Publish Results", "Next Booklet").
* `{colors.status-provisional-text}` & `{colors.status-provisional-border}`: **Amber / Ochre with dashed border**. Strictly signifies that a score is an AI proposal that has *not* been signed off by a human.
* `{colors.status-approved-text}` & `{colors.status-approved-border}`: **Emerald green with solid border**. Signifies an authorized score committed by the instructor.
* `{colors.status-danger-text}`: Used for OCR ambiguities, missing derivations, and manual review warnings.
* `{colors.highlight-match}`: Sky blue semi-transparent bounding box overlaid on student handwriting indicating exact text matched to rubric keywords.

## 3. Typography
* **Primary Interface Font:** `Inter` for exceptional numeric and tabular legibility at small sizes.
* **Monospace Font:** `JetBrains Mono` for mark fractions (e.g., `4.5/5.0`), student roll numbers, Course Outcome codes (`CO2`), and formula derivations.
* **Typographic Hierarchy:**
  * Display titles (`{typography.display}`) are used sparingly on dashboard headers.
  * Section markers (`{typography.heading-md}`) organize the split-screen panels.
  * Criterion descriptions and student evidence snippets use `{typography.body}` and `{typography.body-sm}`.

## 4. Layout & Spacing
* **Evaluation Workbench:** Implements a strict **55% / 45% horizontal split-screen** on desktop viewports (min 1280px).
  * Left Pane (55%): Scanned PDF document viewport with multi-touch pan, pinch-zoom, and evidence highlight overlays.
  * Right Pane (45%): Sticky Question Navigator, Rubric Criteria Accordion, and Instant Totaling Card.
* **Grid & Breakpoints:**
  * Desktop (≥1280px): Dual-pane synchronous split screen.
  * Tablet (768px – 1279px): Collapsible drawer for rubric panel with floating quick-score bar.
  * Mobile (<768px): Stacked single-column view with swipeable sheet cards (tailored for student result viewing).

## 5. Elevation & Depth
Depth is created through subtle border strokes (`{colors.border-subtle}`) and tonal background shifts rather than heavy drop shadows. High-z-index overlays are reserved for:
* Z-Index 50: PDF Zoom magnifier overlay.
* Z-Index 40: Re-evaluation inquiry feedback drawer.
* Z-Index 30: Batch upload triage modal.

## 6. Shapes
* Inputs, buttons, and criteria cards use crisp, precise corners (`{rounded.md}` = 6px).
* Status pills and evidence chips use pill shapes (`{rounded.full}`).
* No exaggerated pillowy cards or aggressive 16px+ borders.

## 7. Components
* **Provisional Score Card:** An amber-accented card featuring a dashed border, an AI confidence badge (e.g., `88% Confidence`), verbatim quote snippet, and quick-adjust `[-0.5]` `[+0.5]` buttons.
* **Document Viewer Canvas:** Supports hardware-accelerated canvas rendering with synchronous bounding-box overlays that jump to view on criterion selection.
* **CO-PO Attainment Bar:** A miniature inline progress bar visualizing cohort outcome attainment against institutional targets.

## 8. Do's and Don'ts
* **DO** use dashed borders exclusively for provisional, AI-suggested marks.
* **DO** show the exact verbatim evidence quote right next to the suggested mark.
* **DO** support 100% keyboard shortcut navigation across the evaluation workbench.
* **DON'T** use green badges for AI-suggested marks before a teacher has approved them.
* **DON'T** auto-hide navigation controls while a teacher is actively inspecting a page.
* **DON'T** introduce floating celebratory confetti or decorative animations when marks are saved.
