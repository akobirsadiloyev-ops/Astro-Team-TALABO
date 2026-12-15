import base64

from django import template

register = template.Library()


@register.filter
def svg_uri(svg):
    """SVG ni <img> orqali ko'rsatish: ichidagi skript ishlamaydi, sahifa uslubiga aralashmaydi."""
    if not svg:
        return ""
    return "data:image/svg+xml;base64," + base64.b64encode(svg.encode("utf-8")).decode("ascii")


@register.filter
def level_label(skill, level):
    return skill.level_label(level)


@register.filter
def num(value, digits=1):
    """12.5 → «12,5», 12.0 → «12»."""
    if value is None:
        return "—"
    value = float(value)
    if value == int(value):
        return str(int(value))
    return f"{value:.{int(digits)}f}".replace(".", ",")


@register.filter
def som(value):
    """5000000 → «5 000 000 so'm»."""
    if not value:
        return "Kelishiladi"
    return f"{int(value):,}".replace(",", " ") + " so'm"


@register.filter
def mmss(seconds):
    seconds = max(0, int(seconds or 0))
    return f"{seconds // 60}:{seconds % 60:02d}"
