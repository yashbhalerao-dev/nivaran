"""Reference data: the three reference datasets live in these tables.

* Category  = grievance_category_master.csv  -> the *source of truth* for policy.
* Department = department_directory.csv
* HistoricalCase = mock_grievance_history.csv -> RAG corpus + SLA statistics.
"""
from django.db import models

PRIORITY_CHOICES = [("LOW", "Low"), ("MEDIUM", "Medium"), ("HIGH", "High"), ("CRITICAL", "Critical")]
PRIORITY_RANK = {"LOW": 1, "MEDIUM": 2, "HIGH": 3, "CRITICAL": 4}


class Department(models.Model):
    department_id = models.CharField(max_length=10, primary_key=True)
    name = models.CharField(max_length=160)
    service_scope = models.TextField(blank=True)
    jurisdiction_type = models.CharField(max_length=60, blank=True)
    jurisdiction_mapping = models.TextField(blank=True)
    contact_email_demo = models.CharField(max_length=160, blank=True)
    contact_channel = models.CharField(max_length=120, blank=True)
    mock_webhook_id = models.CharField(max_length=60, blank=True)
    is_real_contact = models.BooleanField(default=False)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["department_id"]

    def __str__(self) -> str:
        return f"{self.department_id} {self.name}"


class Category(models.Model):
    category_id = models.CharField(max_length=10, primary_key=True)
    category = models.CharField(max_length=120)
    subcategory = models.CharField(max_length=160)
    department = models.ForeignKey(Department, on_delete=models.PROTECT, related_name="categories")
    default_assignee = models.CharField(max_length=200)
    sla_days = models.PositiveSmallIntegerField()
    sensitive = models.BooleanField(default=False)
    identity_hiding = models.BooleanField(default=False)
    default_priority = models.CharField(max_length=10, choices=PRIORITY_CHOICES, default="MEDIUM")
    auto_resolution_allowed = models.BooleanField(default=True)
    policy_note = models.TextField(blank=True)

    class Meta:
        ordering = ["category_id"]
        verbose_name_plural = "categories"

    def __str__(self) -> str:
        return f"{self.category_id} {self.category} / {self.subcategory}"

    @property
    def label(self) -> str:
        return f"{self.category} / {self.subcategory}"


class HistoricalCase(models.Model):
    grievance_id = models.CharField(max_length=20, primary_key=True)
    complaint_text = models.TextField()
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name="history")
    department = models.ForeignKey(Department, on_delete=models.PROTECT, related_name="history")
    taluka = models.CharField(max_length=60, db_index=True)
    locality = models.CharField(max_length=80, blank=True)
    submission_date = models.DateField()
    resolution_date = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=30)
    resolution_text = models.TextField(blank=True)
    citizen_feedback = models.CharField(max_length=60, blank=True)
    priority = models.CharField(max_length=10, choices=PRIORITY_CHOICES)
    sla_days = models.PositiveSmallIntegerField()
    sensitive = models.BooleanField(default=False)
    identity_hiding = models.BooleanField(default=False)
    resolution_actor = models.CharField(max_length=30, blank=True)
    ai_auto_closed = models.BooleanField(default=False)
    data_origin = models.CharField(max_length=30, blank=True)
    embedding = models.JSONField(null=True, blank=True)
    embedding_model = models.CharField(max_length=80, blank=True)

    class Meta:
        ordering = ["grievance_id"]

    def __str__(self) -> str:
        return self.grievance_id

    @property
    def days_to_resolve(self):
        if self.resolution_date:
            return (self.resolution_date - self.submission_date).days
        return None
