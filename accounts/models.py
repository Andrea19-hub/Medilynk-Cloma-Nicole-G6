from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    ROLE_CHOICES = (
        ('seeker', 'Medicine seeker'),
        ('pharmacy', 'Pharmacy'),
        ('admin', 'Admin'),
    )
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default='seeker')
    phone_number = models.CharField(max_length=30, blank=True, default="")
    area = models.CharField(max_length=120, blank=True, default="")
    avatar = models.ImageField(upload_to='avatars/', blank=True, null=True)