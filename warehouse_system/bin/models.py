from django.db import models

class Bin(models.Model):
    class Meta:
        permissions = [
            ("can_use_bin", "Can use bin utility app"),
        ]
