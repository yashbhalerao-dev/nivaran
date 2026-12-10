"""Pick the officer who should look at a case first: the least-loaded officer of the department.

This is routing, not a decision: it never changes status or priority, and any officer can take the case over.
"""
from __future__ import annotations

from django.contrib.auth import get_user_model
from django.db.models import Count, Q

from accounts.models import Role
from grievances.models import Status


def least_loaded_officer(department):
    if department is None:
        return None, 0
    User = get_user_model()
    qs = (User.objects.filter(is_active=True, profile__role=Role.OFFICER, profile__department=department)
          .annotate(load=Count("assigned_grievances", filter=~Q(assigned_grievances__status=Status.CLOSED)))
          .order_by("load", "id"))
    u = qs.first()
    return (u, u.load) if u else (None, 0)
