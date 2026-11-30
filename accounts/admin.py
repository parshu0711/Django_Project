from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django.contrib.auth.models import User

from .models import Profile


class ProfileInline(admin.StackedInline):
    """Show the station details on the same admin page as the user."""

    model = Profile
    can_delete = False


class PolarUserAdmin(UserAdmin):
    inlines = [ProfileInline]
    list_display = ("username", "first_name", "last_name", "email", "is_active")
    list_filter = ("groups", "is_active", "profile__pending_approval", "profile__station")
    actions = ["approve_requests"]

    @admin.action(description="Approve selected account requests")
    def approve_requests(self, request, queryset):
        count = 0
        for user in queryset.filter(profile__pending_approval=True):
            user.is_active = True
            user.save()
            user.profile.pending_approval = False
            user.profile.save()
            count += 1
        self.message_user(request, f"Approved {count} account request(s).")


# replace Django's default User admin with ours (same pages, plus the profile and the action)
admin.site.unregister(User)
admin.site.register(User, PolarUserAdmin)
