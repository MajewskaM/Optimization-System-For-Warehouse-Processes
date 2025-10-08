from django.db import models

# Create your models here.
class Bin(models.Model):
    class Meta:
        permissions = [
            ("can_use_bin", "Can use bin utility app"),
        ]
