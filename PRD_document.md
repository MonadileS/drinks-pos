# 📄 Product Requirements Document (PRD) – Customizable POS System (MVP)

## 1. Overview  
**Problem:** Existing POS systems are generic and not tailored to specific business types.  
**Solution (MVP):** A local-first POS system for **Moroccan alcohol shops** with:  
- A guided setup flow  
- Preloaded alcohol database  
- Widget-based customizable UI (constrained, not breakable)  
- Offline-first design  

---

## 2. Goals & Non-Goals  

### Goals  
- Local-first POS (offline, no internet dependency).  
- Setup flow for business type → stock upload (CSV/manual).  
- MVP tailored for Moroccan alcohol shops.  
- Widget-based UI customization with constraints.  
- Clean Laravel-inspired UI (Flask + TailwindCSS + Heroicons).  

### Non-Goals (Future)  
- Cloud sync / multi-device support.  
- Barcode scanner mobile app.  
- Multi-business support (restaurants, cafés, retail).  
- Advanced analytics & reporting.  

---

## 3. Target Users  
- **Primary:** Small-to-medium alcohol shop owners in Morocco.  
- **Secondary:** Staff with limited technical literacy (UI must be intuitive and quick to learn).  

---

## 4. Core Features (MVP)  

### 4.1 Setup Flow  
- Select business type (**Alcohol Shop** preset).  
- Upload stock via CSV (`sku, product_name, brand, category, size_ml, price, cost, stock, tax, barcode`).  
- Option to manually add/edit products.  
- Local-only account creation/login (SQLite).  

### 4.2 POS Core  
- Sales screen with:  
  - Product list (preloaded Moroccan alcohol brands).  
  - Search/filter by name, brand, or category.  
  - Cart view + checkout.  
- Offline transaction recording in SQLite.  
- Basic reporting: daily totals, simple sales log.  

### 4.3 Customizable UI (Widgets)  
- Default layout provided.  
- Widgets: Product Grid, Category Tiles, Cart, Search, Daily Totals, Quick Actions.  
- Drag & drop with grid snapping.  
- Constrained customization to prevent breaking the flow.  
- Save/restore layout per local account.  

---

## 5. Moroccan Alcohol Database (Preload for MVP)  

*(To be expanded into full CSV; initial seed dataset for MVP includes these brands.)*  

- **Beer:** Flag Spéciale, Heineken Morocco, Casablanca, Stork.  
- **Wine:** Domaine Ouled Thaleb, Boulaouane, Volubilia, Château Roslane.  
- **Vodka:** Smirnoff, Grey Goose.  
- **Whisky:** Johnnie Walker, Label 5.  
- **Gin:** Bombay Sapphire, Beefeater.  
- **Rum:** Bacardi, Havana Club.  
- **Local/Traditional:** Mahia (fig spirit).  

---

## 6. Tech Stack  
- **Backend:** Python (Flask)  
- **Frontend:** TailwindCSS (CDN), Heroicons (CDN)  
- **Database:** SQLite (local-first)  
- **Font:** Instrument Sans (Google Fonts)  
- **Style Reference:** Laravel website (typography + color system)  

---

## 7. Design Tokens & UI Guidelines  

### 7.1 Typography Scale  

| Element                  | Font Size (rem) | Font Size (px) | Font Weight | Line Height |
|--------------------------|----------------:|---------------:|------------:|------------:|
| h1 (Main headings)       | 3.75            | 60             | 700 (bold)  | 1.2         |
| h2 (Section headings)    | 3.00            | 48             | 600         | 1.3         |
| h3 (Subheadings)         | 2.25            | 36             | 600         | 1.4         |
| h4 (Minor headings)      | 1.875           | 30             | 500         | 1.5         |
| Body text                | 1.125           | 18             | 400         | 1.6         |
| Small text (captions)    | 0.875           | 14             | 400         | 1.5         |
| Code / Monospace         | 1.00            | 16             | 400         | 1.5         |

**Notes:**  
- Base font-size: `16px` (1rem).  
- Scale ratio ≈ 1.25 (Minor Third).  
- Responsive: headings scale down ~20% for `<640px`.  
- Use `font-smooth: antialiased;` and `letter-spacing: tight` for headings.  

---

### 7.2 Color Palette  

| Color Name          | HEX      | RGB            | Usage |
|---------------------|---------:|---------------:|-------|
| Primary (Brand Red) | `#fb503b` | 251, 80, 59    | Primary buttons, accents, links |
| Accent (Hover)      | `#e53e2a` | 229, 62, 42    | Hover/active states |
| Secondary Gray      | `#6c6c6c` | 108, 108, 108  | Subtle text, borders, icons |
| Light Background    | `#ffffff` | 255, 255, 255  | Main background (light mode) |
| Light Text          | `#111827` | 17, 24, 39     | Primary text (light mode) |
| Dark Background     | `#111827` | 17, 24, 39     | Main background (dark mode) |
| Dark Text           | `#f9fafb` | 249, 250, 251  | Primary text (dark mode) |
| Neutral Gray Light  | `#f3f4f6` | 243, 244, 246  | Cards, light sections |
| Neutral Gray Dark   | `#1f2937` | 31, 41, 55     | Cards, dark sections |

---

### 7.3 Implementation Snippets  

#### Google Font Import (Instrument Sans)  
```html
<link href="https://fonts.googleapis.com/css2?family=Instrument+Sans:wght@400;500;600;700&display=swap" rel="stylesheet">
<style>
  body {
    font-family: "Instrument Sans", system-ui, sans-serif;
    -webkit-font-smoothing: antialiased;
    -moz-osx-font-smoothing: grayscale;
  }
</style>
