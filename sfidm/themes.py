"""The same 6 dark themes as the Android app."""

THEMES = {
    "Midnight Cyber":   {"bg": "#0B0F19", "card": "#151C2C", "accent": "#00D2FF", "text": "#F1F5F9", "muted": "#94A3B8"},
    "Obsidian Gold":    {"bg": "#09090B", "card": "#18181B", "accent": "#F5B041", "text": "#FAFAFA", "muted": "#A1A1AA"},
    "Crimson Stealth":  {"bg": "#0A0A0C", "card": "#16161A", "accent": "#FF2E51", "text": "#F4F4F5", "muted": "#9CA3AF"},
    "Emerald Terminal": {"bg": "#060D0A", "card": "#0F1D17", "accent": "#00E676", "text": "#ECFDF5", "muted": "#86A397"},
    "Vapor Violet":     {"bg": "#0D0A1A", "card": "#1A1430", "accent": "#A855F7", "text": "#F5F3FF", "muted": "#A59BC4"},
    "AMOLED Mono":      {"bg": "#000000", "card": "#141414", "accent": "#FFFFFF", "text": "#FFFFFF", "muted": "#8E8E93"},
}

STATUS_COLORS = {"completed": "#10B981", "paused": "#F59E0B", "failed": "#EF4444"}

CATEGORY_COLORS = {
    "Videos": "#3B82F6", "Audio": "#EC4899", "Images": "#14B8A6", "Documents": "#F59E0B",
    "Archives": "#8B5CF6", "Programs": "#22C55E", "Others": "#64748B",
}
CATEGORY_ICONS = {
    "Videos": "▶", "Audio": "♪", "Images": "▣", "Documents": "≡",
    "Archives": "▦", "Programs": "⚙", "Others": "•",
}


def mix(c1, c2, t):
    """Blend two #RRGGBB colours (t=0 → c1, t=1 → c2)."""
    a = [int(c1[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(c2[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(x + (y - x) * t):02X}" for x, y in zip(a, b))


def on_accent(theme):
    """Text colour that reads well on the accent colour."""
    c = theme["accent"]
    r, g, b = (int(c[i:i + 2], 16) for i in (1, 3, 5))
    return "#000000" if (0.299 * r + 0.587 * g + 0.114 * b) > 150 else "#FFFFFF"
