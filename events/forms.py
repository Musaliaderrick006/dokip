from django import forms
from django.utils import timezone
from .models import (
    BookingRequest,
    ContactInquiry,
    EventCategory,
    PlanningTier,
    ServiceAddon,
)


class BookingQuoteForm(forms.ModelForm):
    class Meta:
        model = BookingRequest
        fields = [
            "client_name",
            "client_email",
            "client_phone",
            "event_title",
            "category",
            "planning_tier",
            "addons",
            "event_date",
            "event_end_date",
            "location",
            "guest_count",
            "custom_budget",
            "notes",
        ]
        widgets = {
            "client_name": forms.TextInput(attrs={"class": "form-control", "placeholder": "Your full name"}),
            "client_email": forms.EmailInput(attrs={"class": "form-control", "placeholder": "you@example.com"}),
            "client_phone": forms.TextInput(attrs={"class": "form-control", "placeholder": "e.g. 07XXXXXXXX or 2547XXXXXXXX"}),
            "event_title": forms.TextInput(attrs={"class": "form-control", "placeholder": "e.g. Annual Tech Summit, Garden Wedding, 25th Gala"}),
            "category": forms.Select(attrs={"class": "form-control"}),
            "planning_tier": forms.Select(attrs={"class": "form-control"}),
            "addons": forms.CheckboxSelectMultiple(),
            "event_date": forms.DateInput(attrs={"class": "form-control", "type": "date"}),
            "event_end_date": forms.DateInput(attrs={"class": "form-control", "type": "date"}),
            "location": forms.TextInput(attrs={"class": "form-control", "placeholder": "City, town, or preferred venue"}),
            "guest_count": forms.NumberInput(attrs={"class": "form-control", "min": "1", "value": "50"}),
            "custom_budget": forms.NumberInput(attrs={"class": "form-control", "step": "0.01", "placeholder": "Optional target budget"}),
            "notes": forms.Textarea(attrs={"class": "form-control", "rows": 4, "placeholder": "Theme, schedule, special setup, or custom requests..."}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["category"].queryset = EventCategory.objects.order_by("display_order", "name")
        self.fields["planning_tier"].queryset = PlanningTier.objects.filter(is_active=True).order_by("display_order", "base_fee")
        self.fields["addons"].queryset = ServiceAddon.objects.filter(is_active=True).order_by("display_order", "name")
        self.fields["category"].empty_label = "Select event category"
        self.fields["planning_tier"].empty_label = "Select planning tier (optional)"

    def clean_event_date(self):
        event_date = self.cleaned_data.get("event_date")
        if event_date and event_date < timezone.now().date():
            raise forms.ValidationError("Event date cannot be in the past.")
        return event_date

    def clean(self):
        cleaned = super().clean()
        start_date = cleaned.get("event_date")
        end_date = cleaned.get("event_end_date")
        if start_date and end_date and end_date < start_date:
            self.add_error("event_end_date", "End date cannot be earlier than the start date.")
        return cleaned


class BookingLookupForm(forms.Form):
    reference_code = forms.CharField(
        max_length=24,
        widget=forms.TextInput(attrs={
            "class": "form-control",
            "placeholder": "e.g. DKP-2026-A1B2C3",
        }),
    )
    contact_query = forms.CharField(
        max_length=150,
        label="Email or Phone Number",
        widget=forms.TextInput(attrs={
            "class": "form-control",
            "placeholder": "Email or phone used when booking",
        }),
    )


class ContactInquiryForm(forms.ModelForm):
    class Meta:
        model = ContactInquiry
        fields = ["name", "email", "phone", "subject", "message"]
        widgets = {
            "name": forms.TextInput(attrs={"class": "form-control", "placeholder": "Your name"}),
            "email": forms.EmailInput(attrs={"class": "form-control", "placeholder": "you@example.com"}),
            "phone": forms.TextInput(attrs={"class": "form-control", "placeholder": "Optional phone number"}),
            "subject": forms.TextInput(attrs={"class": "form-control", "placeholder": "How can Dokip Events help?"}),
            "message": forms.Textarea(attrs={"class": "form-control", "rows": 4, "placeholder": "Tell us about your event or question..."}),
        }