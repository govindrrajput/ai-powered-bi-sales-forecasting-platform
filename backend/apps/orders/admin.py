"""Admin registration for Order, OrderItem, and Payment."""
from django.contrib import admin

from apps.orders.models import Order, OrderItem, Payment


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ("order_number", "customer", "status", "payment_status", "total_amount", "ordered_at")
    list_filter = ("status", "payment_status", "organization")
    search_fields = ("order_number", "customer__name")
    inlines = [OrderItemInline]


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ("order", "amount", "method", "status", "paid_at")
    list_filter = ("method", "status", "organization")
