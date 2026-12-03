# Quant PaperBase Design System (`DESIGN.md`)

> Single Source of Truth for the visual language, layout grammar, and interaction contract of **Quant Investing & End-to-End AI PaperBase**. Directly inherits and reuses the `slm-paperbase` editorial design language.

## 1. Design Philosophy

- **Positioning**: A calm, high-density academic reading and cross-paper synthesis workspace for quantitative investing, empirical asset pricing, and end-to-end AI research.
- **Core Principle — Tonal Depth over Borders**: Establish visual hierarchy through whitespace, typographic scale, and subtle tonal surface shifts — never by drawing boxes around every element.

## 2. Hard Anti-Patterns (Strict Red Lines)

1. **No Wireframe Aesthetic**: Never wrap inputs, filters, list rows, metadata blocks, or sections in visible `1px solid` outlines.
2. **No Cards-Inside-Cards**: Maximum surface elevation nesting is **1 level**: `Canvas -> Reading Sheet`. Never nest bordered/shadowed cards inside the reading sheet.
3. **No Marketing Slop**: No hero gradients, glassmorphism, rainbow neon badges, or distracting animations.
4. **Zero External Runtime Dependencies**: System fonts + browser-native vanilla JavaScript + single static CSS file for instant GitHub Pages loading.

## 3. Color & Surface Tokens

Identical warm editorial light & warm charcoal dark tokens as `slm-paperbase`:
- Light: `--bg-canvas: #F7F6F2`, `--bg-surface: #FFFFFF`, `--bg-subtle: #EFECE5`, `--bg-accent-soft: #EAF0F8`, `--ink-primary: #181817`, `--ink-secondary: #57554E`, `--ink-muted: #858278`, `--accent: #1E3A5F`, `--accent-hover: #142947`, `--divider: rgba(24, 24, 23, 0.08)`, `--mark-bg: #FBE8A6`.
- Dark: `--bg-canvas: #141413`, `--bg-surface: #1C1B19`, `--bg-subtle: #262522`, `--bg-accent-soft: rgba(137, 180, 232, 0.14)`, `--ink-primary: #ECEAE4`, `--ink-secondary: #A6A298`, `--ink-muted: #747169`, `--accent: #89B4E8`, `--accent-hover: #A8C9F0`, `--divider: rgba(236, 234, 228, 0.09)`, `--mark-bg: rgba(245, 208, 97, 0.28)`.

## 4. Navigation & Workspace Grammar

- **Top Header (Single Quiet Bar)**:
  - Left: Wordmark (`Quant PaperBase`) + two primary views:
    - `全部文献` (`#catalog`) with count
    - `跨篇综述` (`#synthesis`) with count (5 battlefield cross-paper essays + 1 overall cross-battlefield strategic comparison)
  - Right: Dark/Light theme toggle.
- **Compact Filter Strip (`#catalog`)**:
  - Row 1: Borderless soft-filled search bar (`/` shortcut) + borderless dropdowns (`年份`, `优先级`, `排序`) + `仅看开源代码` chip + `导师团队` chip + live status & `清除`.
  - Row 2: Horizontal tonal topic chips (`全部专题` + **5 大战场专题** with counts).
- **Split Reading Workspace (`minmax(340px, 0.42fr)` + `minmax(0, 0.58fr)`)**:
  - **In `#catalog`**: Left continuous editorial paper stream; right sticky reading sheet with header meta, flat action row (`原文 ↗`, `代码 ↗`, local `PDF ↗`, `复制 BibTeX`, `复制链接`), TL;DR callout strip, inline specs (`模型与底座`, `数据集与基准`, `关键词`), and 5 structured deep-review chapters.
  - **In `#synthesis`**: Same split workspace! Left continuous list of the 6 synthesis essays (`S01`–`S06`); right sticky reading sheet rendering rich prose, bullet lists, hairline comparison tables (no heavy box borders!), and clickable `#Q01`–`Q25` deep-links that jump directly into the paper reader.
- **Keyboard & Deep Linking**:
  - `/` focuses search, `j`/`k` navigate items, `Esc` clears or returns on mobile.
  - `#Q06` opens paper `Q06`; `#synthesis/S01` opens synthesis essay `S01`.
