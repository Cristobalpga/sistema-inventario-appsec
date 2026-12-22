from django import template
from django.urls import reverse

register = template.Library()


@register.inclusion_tag("includes/nav_link.html", takes_context=True)
def nav_link(context, view_name, label, icon):
    """Enlace del menú. Se marca como actual en toda su sección, no solo en su página."""
    url = reverse(view_name)
    path = context["request"].path
    section = f"/{url.split('/')[1]}/"
    current = path == "/" if url == "/" else path.startswith(section)
    return {"url": url, "label": label, "icon": icon, "current": current}
