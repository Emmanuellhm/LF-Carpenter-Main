from django.contrib import admin
from .models import Interaccion


@admin.register(Interaccion)
class InteraccionAdmin(admin.ModelAdmin):
    list_display = ('user', 'carpenter', 'action', 'created_at')
    list_filter = ('action', 'created_at')
    search_fields = ('user__username', 'carpenter__user__username')
