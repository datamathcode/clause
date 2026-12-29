# `clause` Brand & Logo Assets

## Files Included

| File | Usage |
| --- | --- |
| `assets/clause-logo-light.svg` | README horizontal lockup for GitHub **light mode** |
| `assets/clause-logo-dark.svg` | README horizontal lockup for GitHub **dark mode** |
| `assets/clause-mark-color.svg` | Full-color folded isometric section sign (`§`) |
| `assets/clause-mark-light.svg` | Monochrome dark-indigo mark for light surfaces |
| `assets/clause-mark-dark.svg` | Monochrome off-white mark for dark surfaces |
| `assets/clause-mark-512.png` | 512×512 PNG icon (avatars, docs, chat) |
| `assets/clause-social-preview.png` | 1280×640 PNG for GitHub **Settings → General → Social Preview** |
| `assets/clause-social-preview.svg` | Editable vector source for the social preview |
| `assets/favicon.svg` / `favicon-32.png` / `apple-touch-icon.png` | Web & docs favicons |

## README Embed (Auto Light/Dark Mode)

Paste at the top of `README.md`:

```html
<p align="left">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/clause-logo-dark.svg">
    <source media="(prefers-color-scheme: light)" srcset="assets/clause-logo-light.svg">
    <img alt="clause" src="assets/clause-logo-light.svg" height="48">
  </picture>
</p>
```

## Color Palette

### Brand Mark
- **Cyan Highlight:** `#38BDF8`
- **Core Cyan:** `#06B6D4`
- **Ocean Blue:** `#0284C7`
- **Cobalt Fold:** `#2563EB`
- **Deep Indigo Shadow:** `#1E3A8A`
- **Ribbon White:** `#F8FAFC` → `#E2E8F0`

### Surfaces & Ink
- **Dark Canvas:** `#0D1117`
- **Dark Surface / Badge:** `#0F172A`
- **Light Mode Ink:** `#0F172A` (wordmark) / `#1E1B4B` (monochrome mark)
- **Dark Mode Ink:** `#F8FAFC`
- **Muted Copy:** `#94A3B8`

### Semantic Verdict Tokens
- **`Allow`:** `#10B981` (emerald)
- **`NeedsApproval`:** `#F59E0B` (amber)
- **`Deny`:** `#EF4444` (crimson)
