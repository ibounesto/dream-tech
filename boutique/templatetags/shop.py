from django import template

register = template.Library()


@register.filter
def gnf(value):
    return f"{value:,}".replace(",", "\u202f") + " GNF"
