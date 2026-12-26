from django.db import models


class Meeting(models.Model):
    title = models.CharField(max_length=200)
    start = models.DateTimeField()
    end = models.DateTimeField()
    all_day = models.BooleanField(default=False)
    description = models.TextField(blank=True, default="")
    location = models.CharField(max_length=200, blank=True, default="")

    @property
    def calendar_id(self) -> str:
        return f"meetings:{self.pk}"
