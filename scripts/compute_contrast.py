"""
WCAG 2.1 Contrast Ratio Calculator
Uses official W3C relative luminance formula:
L = 0.2126 * R + 0.7152 * G + 0.0722 * B
where R, G, B are gamma-expanded sRGB components.
Contrast ratio = (L1 + 0.05) / (L2 + 0.05) where L1 >= L2.
"""

def hex_to_rgb(hex_str: str):
    hex_str = hex_str.lstrip('#')
    return tuple(int(hex_str[i:i+2], 16) for i in (0, 2, 4))

def srgb_channel_to_linear(c_255: int) -> float:
    c = c_255 / 255.0
    if c <= 0.04045:
        return c / 12.92
    else:
        return ((c + 0.055) / 1.055) ** 2.4

def relative_luminance(rgb) -> float:
    r, g, b = rgb
    rl = srgb_channel_to_linear(r)
    gl = srgb_channel_to_linear(g)
    bl = srgb_channel_to_linear(b)
    return 0.2126 * rl + 0.7152 * gl + 0.0722 * bl

def contrast_ratio(hex1: str, hex2: str) -> float:
    l1 = relative_luminance(hex_to_rgb(hex1))
    l2 = relative_luminance(hex_to_rgb(hex2))
    lighter = max(l1, l2)
    darker = min(l1, l2)
    return (lighter + 0.05) / (darker + 0.05)

def main():
    pairs = [
        ("Primary text (#0f172a, slate-900) on white (#ffffff)", "#0f172a", "#ffffff"),
        ("Secondary text (#475569, slate-600) on white (#ffffff)", "#475569", "#ffffff"),
        ("Secondary text (#64748b, slate-500) on white (#ffffff)", "#64748b", "#ffffff"),
        ("Secondary text (#334155, slate-700) on white (#ffffff)", "#334155", "#ffffff"),
        ("Accent red (#b91c1c, red-700) on white (#ffffff)", "#b91c1c", "#ffffff"),
        ("Accent red (#991b1b, red-800) on white (#ffffff)", "#991b1b", "#ffffff"),
        ("Amber callout text (#78350f, amber-900) on amber-50 (#fffbeb)", "#78350f", "#fffbeb"),
        ("Amber callout text (#451a03, amber-950) on amber-50 (#fffbeb)", "#451a03", "#fffbeb"),
        ("Amber callout text (#78350f, amber-900) on white (#ffffff)", "#78350f", "#ffffff"),
        ("Tier 1 badge (#b91c1c, red-700) on red-50 (#fef2f2)", "#b91c1c", "#fef2f2"),
    ]

    print(f"{'Color Pair / Description':<60} | {'Ratio':<8} | {'WCAG AA (>=4.5)':<15} | {'WCAG AAA (>=7.0)':<15}")
    print("-" * 105)
    for desc, c1, c2 in pairs:
        cr = contrast_ratio(c1, c2)
        aa = "PASS" if cr >= 4.5 else "FAIL"
        aaa = "PASS" if cr >= 7.0 else "FAIL"
        print(f"{desc:<60} | {cr:6.2f}:1 | {aa:<15} | {aaa:<15}")

if __name__ == '__main__':
    main()
