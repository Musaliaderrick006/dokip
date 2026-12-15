from decimal import Decimal
from django.contrib import admin
from .models import (
    BookingRequest,
    ContactInquiry,
    EventCategory,
    PlanningTier,
    PortfolioEvent,
    ServiceAddon,
)

admin.site.site_header = "Dokip Events Administration"
admin.site.site_title = "Dokip Events Admin"
admin.site.index_title = "Operations & Bookings"


@admin.register(EventCategory)
class EventCategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "starting_price", "is_featured", "display_order")
    list_editable = ("starting_price", "is_featured", "display_order")
    list_filter = ("is_featured",)
    prepopulated_fields = {"slug": ("name",)}
    search_fields = ("name", "tagline", "description")


@admin.register(PlanningTier)
class PlanningTierAdmin(admin.ModelAdmin):
    list_display = ("name", "base_fee", "price_per_guest", "is_active", "display_order")
    list_editable = ("base_fee", "price_per_guest", "is_active", "display_order")
    list_filter = ("is_active",)
    prepopulated_fields = {"slug": ("name",)}
    search_fields = ("name", "summary", "deliverables")


@admin.register(ServiceAddon)
class ServiceAddonAdmin(admin.ModelAdmin):
    list_display = ("name", "category_hint", "pricing_type", "rate", "is_active", "display_order")
    list_editable = ("pricing_type", "rate", "is_active", "display_order")
    list_filter = ("pricing_type", "is_active")
    search_fields = ("name", "category_hint", "description")


@admin.register(PortfolioEvent)
class PortfolioEventAdmin(admin.ModelAdmin):
    list_display = ("title", "category", "venue", "guest_count", "event_date", "client_name", "is_featured")
    list_editable = ("is_featured",)
    list_filter = ("category", "is_featured", "event_date")
    search_fields = ("title", "venue", "client_name", "summary")
    date_hierarchy = "event_date"


@admin.register(BookingRequest)
class BookingRequestAdmin(admin.ModelAdmin):
    list_display = (
        "reference_code",
        "event_title",
        "client_name",
        "client_phone",
        "category",
        "event_date",
        "guest_count",
        "estimated_total",
        "deposit_due",
        "deposit_paid_amount",
        "balance_due",
        "status",
    )
    list_filter = ("status", "category", "planning_tier", "event_date")
    search_fields = (
        "reference_code",
        "client_name",
        "client_email",
        "client_phone",
        "event_title",
        "location",
        "mpesa_checkout_id",
    )
    readonly_fields = ("reference_code", "balance_due", "created_at", "updated_at")
    filter_horizontal = ("addons",)
    date_hierarchy = "event_date"
    list_per_page = 25
    actions = [
        "recalculate_selected_quotes",
        "mark_quoted",
        "mark_deposit_paid",
        "mark_in_progress",
        "mark_completed",
        "mark_cancelled",
    ]
    fieldsets = (
        (
            "Booking & Status",
            {
                "fields": ("reference_code", "status", "event_title"),
            },
        ),
        (
            "Client Contact",
            {
                "fields": ("client_name", "client_email", "client_phone"),
            },
        ),
        (
            "Event Scope & Schedule",
            {
                "fields": (
                    "category",
                    "planning_tier",
                    "addons",
                    "event_date",
                    "event_end_date",
                    "location",
                    "guest_count",
                    "custom_budget",
                    "notes",
                ),
            },
        ),
        (
            "Pricing & M-Pesa Payment",
            {
                "fields": (
                    "estimated_total",
                    "deposit_due",
                    "deposit_paid_amount",
                    "balance_due",
                    "mpesa_checkout_id",
                ),
            },
        ),
        (
            "Timestamps",
            {
                "fields": ("created_at", "updated_at"),
            },
        ),
    )

    @admin.display(description="Balance Due")
    def balance_due(self, obj: BookingRequest) -> Decimal:
        total = obj.estimated_total or Decimal("0.00")
        paid = obj.deposit_paid_amount or Decimal("0.00")
        return max(total - paid, Decimal("0.00")).quantize(Decimal("0.01"))

    @admin.action(description="Recalculate estimated total and 30%% deposit")
    def recalculate_selected_quotes(self, request, queryset):
        count = 0
        for booking in queryset:
            booking.recalculate_totals()
            booking.save(skip_recalculate=True)
            count += 1
        self.message_user(request, f"Recalculated quote totals for {count} booking(s).")

    @admin.action(description="Mark selected bookings as Quote Sent")
    def mark_quoted(self, request, queryset):
        updated = queryset.update(status=BookingRequest.STATUS_QUOTED)
        self.message_user(request, f"Updated {updated} booking(s) to Quote Sent.")

    @admin.action(description="Mark selected bookings as Deposit Paid")
    def mark_deposit_paid(self, request, queryset):
        updated = queryset.update(status=BookingRequest.STATUS_DEPOSIT_PAID)
        self.message_user(request, f"Updated {updated} booking(s) to Deposit Paid.")

    @admin.action(description="Mark selected bookings as In Planning")
    def mark_in_progress(self, request, queryset):
        updated = queryset.update(status=BookingRequest.STATUS_IN_PROGRESS)
        self.message_user(request, f"Updated {updated} booking(s) to In Planning.")

    @admin.action(description="Mark selected bookings as Completed")
    def mark_completed(self, request, queryset):
        updated = queryset.update(status=BookingRequest.STATUS_COMPLETED)
        self.message_user(request, f"Updated {updated} booking(s) to Completed.")

    @admin.action(description="Mark selected bookings as Cancelled")
    def mark_cancelled(self, request, queryset):
        updated = queryset.update(status=BookingRequest.STATUS_CANCELLED)
        self.message_user(request, f"Updated {updated} booking(s) to Cancelled.")


@admin.register(ContactInquiry)
class ContactInquiryAdmin(admin.ModelAdmin):
    list_display = ("subject", "name", "email", "phone", "is_resolved", "created_at")
    list_filter = ("is_resolved", "created_at")
    list_editable = ("is_resolved",)
    search_fields = ("subject", "name", "email", "phone", "message")
    readonly_fields = ("created_at",)
    date_hierarchy = "created_at"
    actions = ["mark_resolved", "mark_unresolved"]

    @admin.action(description="Mark selected inquiries as Resolved")
    def mark_resolved(self, request, queryset):
        updated = queryset.update(is_resolved=True)
        self.message_user(request, f"Marked {updated} inquiry(ies) as resolved.")

    @admin.action(description="Mark selected inquiries as Unresolved")
    def mark_unresolved(self, request, queryset):
        updated = queryset.update(is_resolved=False)
        self.message_user(request, f"Marked {updated} inquiry(ies) as unresolved.")