import uuid
from decimal import Decimal
from django.db import models
from django.utils import timezone


class EventCategory(models.Model):
    name = models.CharField(max_length=120, unique=True)
    slug = models.SlugField(max_length=140, unique=True)
    tagline = models.CharField(max_length=255, blank=True)
    description = models.TextField(blank=True)
    icon_class = models.CharField(
        max_length=80,
        default="fa-calendar",
        help_text="Font Awesome icon class, e.g. fa-heart, fa-briefcase, fa-music",
    )
    starting_price = models.DecimalField(
        max_digits=12, decimal_places=2, default=Decimal("0.00")
    )
    is_featured = models.BooleanField(default=True)
    display_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["display_order", "name"]
        verbose_name_plural = "Event categories"

    def __str__(self):
        return self.name


class PlanningTier(models.Model):
    name = models.CharField(max_length=120, unique=True)
    slug = models.SlugField(max_length=140, unique=True)
    summary = models.CharField(max_length=255)
    deliverables = models.TextField(help_text="Enter one included deliverable per line.")
    base_fee = models.DecimalField(max_digits=12, decimal_places=2)
    price_per_guest = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal("0.00"),
        help_text="Additional planning/coordination cost per estimated guest.",
    )
    is_active = models.BooleanField(default=True)
    display_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["display_order", "base_fee"]

    def __str__(self):
        return f"{self.name} (Base: {self.base_fee})"

    def deliverable_list(self):
        return [line.strip() for line in self.deliverables.splitlines() if line.strip()]


class ServiceAddon(models.Model):
    PRICING_FLAT = "flat"
    PRICING_PER_GUEST = "per_guest"
    PRICING_TYPE_CHOICES = [
        (PRICING_FLAT, "Flat Rate"),
        (PRICING_PER_GUEST, "Per Guest"),
    ]

    name = models.CharField(max_length=140, unique=True)
    category_hint = models.CharField(
        max_length=120,
        blank=True,
        help_text="Optional note like Decor, Audio/Visual, Catering, Media, Logistics",
    )
    description = models.TextField(blank=True)
    pricing_type = models.CharField(
        max_length=20, choices=PRICING_TYPE_CHOICES, default=PRICING_FLAT
    )
    rate = models.DecimalField(max_digits=12, decimal_places=2)
    is_active = models.BooleanField(default=True)
    display_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["display_order", "name"]

    def __str__(self):
        unit = "/guest" if self.pricing_type == self.PRICING_PER_GUEST else " flat"
        return f"{self.name} ({self.rate}{unit})"

    def calculate_cost(self, guest_count: int) -> Decimal:
        guests = max(int(guest_count or 0), 0)
        if self.pricing_type == self.PRICING_PER_GUEST:
            return (self.rate * Decimal(guests)).quantize(Decimal("0.01"))
        return self.rate.quantize(Decimal("0.01"))


class PortfolioEvent(models.Model):
    title = models.CharField(max_length=200)
    category = models.ForeignKey(
        EventCategory,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="portfolio_events",
    )
    event_date = models.DateField(null=True, blank=True)
    venue = models.CharField(max_length=200)
    guest_count = models.PositiveIntegerField(default=0)
    summary = models.TextField()
    highlights = models.TextField(
        blank=True,
        help_text="Key execution highlights, one per line.",
    )
    client_quote = models.TextField(blank=True)
    client_name = models.CharField(max_length=120, blank=True)
    is_featured = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-event_date", "-created_at"]

    def __str__(self):
        return f"{self.title} - {self.venue}"

    def highlight_list(self):
        return [line.strip() for line in self.highlights.splitlines() if line.strip()]


class BookingRequest(models.Model):
    STATUS_NEW = "new"
    STATUS_QUOTED = "quoted"
    STATUS_DEPOSIT_PAID = "deposit_paid"
    STATUS_IN_PROGRESS = "in_progress"
    STATUS_COMPLETED = "completed"
    STATUS_CANCELLED = "cancelled"

    STATUS_CHOICES = [
        (STATUS_NEW, "New Inquiry"),
        (STATUS_QUOTED, "Quote Sent"),
        (STATUS_DEPOSIT_PAID, "Deposit Paid"),
        (STATUS_IN_PROGRESS, "In Planning"),
        (STATUS_COMPLETED, "Completed"),
        (STATUS_CANCELLED, "Cancelled"),
    ]

    reference_code = models.CharField(max_length=24, unique=True, editable=False)
    client_name = models.CharField(max_length=150)
    client_email = models.EmailField()
    client_phone = models.CharField(max_length=40)

    event_title = models.CharField(max_length=200)
    category = models.ForeignKey(
        EventCategory,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="bookings",
    )
    planning_tier = models.ForeignKey(
        PlanningTier,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="bookings",
    )
    addons = models.ManyToManyField(ServiceAddon, blank=True, related_name="bookings")

    event_date = models.DateField()
    event_end_date = models.DateField(null=True, blank=True)
    location = models.CharField(max_length=200, help_text="City, town, or venue")
    guest_count = models.PositiveIntegerField(default=50)
    custom_budget = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
        help_text="Optional target budget if requesting a custom quote.",
    )
    notes = models.TextField(blank=True)

    estimated_total = models.DecimalField(
        max_digits=12, decimal_places=2, default=Decimal("0.00")
    )
    deposit_due = models.DecimalField(
        max_digits=12, decimal_places=2, default=Decimal("0.00")
    )
    deposit_paid_amount = models.DecimalField(
        max_digits=12, decimal_places=2, default=Decimal("0.00")
    )
    mpesa_checkout_id = models.CharField(max_length=120, blank=True)

    status = models.CharField(
        max_length=20, choices=STATUS_CHOICES, default=STATUS_NEW
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.reference_code} - {self.event_title} ({self.client_name})"

    def _generate_reference(self):
        year = timezone.now().year
        suffix = uuid.uuid4().hex[:6].upper()
        return f"DKP-{year}-{suffix}"

    def compute_quote_total(self) -> Decimal:
        total = Decimal("0.00")
        guests = max(int(self.guest_count or 0), 0)

        if self.category and self.category.starting_price:
            total += self.category.starting_price

        if self.planning_tier:
            total += self.planning_tier.base_fee
            total += self.planning_tier.price_per_guest * Decimal(guests)

        if self.pk:
            for addon in self.addons.filter(is_active=True):
                total += addon.calculate_cost(guests)

        return total.quantize(Decimal("0.01"))

    def recalculate_totals(self, deposit_ratio: Decimal = Decimal("0.30")):
        self.estimated_total = self.compute_quote_total()
        self.deposit_due = (self.estimated_total * deposit_ratio).quantize(Decimal("0.01"))

    def save(self, *args, **kwargs):
        skip_recalc = kwargs.pop("skip_recalculate", False)
        if not self.reference_code:
            code = self._generate_reference()
            while BookingRequest.objects.filter(reference_code=code).exists():
                code = self._generate_reference()
            self.reference_code = code

        if self.pk and not skip_recalc:
            self.recalculate_totals()
        elif not self.pk and self.estimated_total == Decimal("0.00"):
            guests = max(int(self.guest_count or 0), 0)
            cat_base = self.category.starting_price if self.category else Decimal("0.00")
            tier_total = (
                self.planning_tier.base_fee
                + (self.planning_tier.price_per_guest * Decimal(guests))
                if self.planning_tier
                else Decimal("0.00")
            )
            self.estimated_total = (cat_base + tier_total).quantize(Decimal("0.01"))
            self.deposit_due = (self.estimated_total * Decimal("0.30")).quantize(
                Decimal("0.01")
            )

        super().save(*args, **kwargs)


class ContactInquiry(models.Model):
    name = models.CharField(max_length=150)
    email = models.EmailField()
    phone = models.CharField(max_length=40, blank=True)
    subject = models.CharField(max_length=200)
    message = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    is_resolved = models.BooleanField(default=False)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.subject} - {self.name}"