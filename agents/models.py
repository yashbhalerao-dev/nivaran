"""Our own trace store. Every agent run is persisted here *and* exported to Langfuse when keys are set."""
from django.db import models


class TraceRecord(models.Model):
    trace_id = models.CharField(max_length=40, primary_key=True)
    name = models.CharField(max_length=80)
    grievance_ref = models.CharField(max_length=30, blank=True, db_index=True)
    session_id = models.CharField(max_length=40, blank=True)
    started_at = models.DateTimeField()
    ended_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=12, default="ok")
    input = models.JSONField(null=True, blank=True)
    output = models.JSONField(null=True, blank=True)
    metadata = models.JSONField(default=dict, blank=True)
    langfuse_exported = models.BooleanField(default=False)

    class Meta:
        ordering = ["-started_at"]

    def __str__(self) -> str:
        return f"{self.name} {self.trace_id[:8]}"

    @property
    def duration_ms(self):
        if self.ended_at:
            return int((self.ended_at - self.started_at).total_seconds() * 1000)
        return None


class SpanRecord(models.Model):
    trace = models.ForeignKey(TraceRecord, on_delete=models.CASCADE, related_name="spans")
    span_id = models.CharField(max_length=40)
    parent_id = models.CharField(max_length=40, blank=True)
    seq = models.PositiveIntegerField(default=0)
    name = models.CharField(max_length=80)
    agent = models.CharField(max_length=60, blank=True)
    kind = models.CharField(max_length=12, default="span")  # span | generation | tool | retrieval
    started_at = models.DateTimeField()
    ended_at = models.DateTimeField(null=True, blank=True)
    level = models.CharField(max_length=10, default="DEFAULT")
    input = models.JSONField(null=True, blank=True)
    output = models.JSONField(null=True, blank=True)
    metadata = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["trace_id", "seq"]

    @property
    def duration_ms(self):
        if self.ended_at:
            return int((self.ended_at - self.started_at).total_seconds() * 1000)
        return None
