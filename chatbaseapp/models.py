from django.db import models
from datetime import datetime
from django.contrib.auth.models import AbstractUser


class User(AbstractUser):
    is_tenant = models.IntegerField(default=-1)

    
class Verification(models.Model):
    email = models.CharField(max_length=50, default="")
    password = models.CharField(max_length=100, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    modified_at = models.DateTimeField(auto_now=True)


class Decision(models.Model):
    year = models.IntegerField()
    month = models.IntegerField()