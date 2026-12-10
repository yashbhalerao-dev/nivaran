"""Template helpers: {% t "key" %} and {% t "key" n=3 %}, plus names of categories, departments and talukas."""
from django import template

from core import i18n

register = template.Library()


@register.simple_tag(takes_context=True)
def t(context, key, **kw):
    return i18n.tr(key, context.get("LANG", "en"), **kw)


@register.simple_tag(takes_context=True)
def cat(context, category):
    return i18n.category_label(category, context.get("LANG", "en"))


@register.simple_tag(takes_context=True)
def dept(context, department):
    return i18n.department_name(department, context.get("LANG", "en"))
