from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import User


@admin.register(User)
class CustomUserAdmin(UserAdmin):

    fieldsets = UserAdmin.fieldsets + (
        ('ZUGU Information', {
            'fields': (
                'role',
                'phone_number',
                'profile_photo',
                'is_verified',
            )
        }),
    )

    list_display = (
        'username',
        'email',
        'role',
        'phone_number',
        'is_verified',
        'is_staff',
    )

    list_filter = ('role', 'is_verified', 'is_staff')