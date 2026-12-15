import json
from decimal import Decimal
from django.conf import settings
from django.contrib import messages
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.csrf import csrf_exempt
from django_daraja.mpesa.core import MpesaClient

from .forms import BookingLookupForm, BookingQuoteForm, ContactInquiryForm
from .models import (
    BookingRequest,
    EventCategory,
    PlanningTier,
    PortfolioEvent,
    ServiceAddon,
)


def home(request):
    categories = EventCategory.objects.filter(is_featured=True)[:6]
    tiers = PlanningTier.objects.filter(is_active=True)[:3]
    portfolio_events = PortfolioEvent.objects.filter(is_featured=True)[:6]
    return render(
        request,
        "events/home.html",
        {
            "categories": categories,
            "tiers": tiers,
            "portfolio_events": portfolio_events,
        },
    )


def services(request):
    categories = EventCategory.objects.all()
    tiers = PlanningTier.objects.filter(is_active=True)
    addons = ServiceAddon.objects.filter(is_active=True)
    return render(
        request,
        "events/services.html",
        {
            "categories": categories,
            "tiers": tiers,
            "addons": addons,
        },
    )


def portfolio(request):
    category_slug = request.GET.get("category", "").strip()
    categories = EventCategory.objects.all()
    events_qs = PortfolioEvent.objects.select_related("category").all()
    selected_category = None
    if category_slug:
        selected_category = get_object_or_404(EventCategory, slug=category_slug)
        events_qs = events_qs.filter(category=selected_category)

    return render(
        request,
        "events/portfolio.html",
        {
            "categories": categories,
            "selected_category": selected_category,
            "portfolio_events": events_qs,
        },
    )


def quote_builder(request):
    initial = {}
    category_slug = request.GET.get("category")
    tier_slug = request.GET.get("tier")
    if category_slug:
        initial["category"] = EventCategory.objects.filter(slug=category_slug).first()
    if tier_slug:
        initial["planning_tier"] = PlanningTier.objects.filter(slug=tier_slug).first()

    if request.method == "POST":
        form = BookingQuoteForm(request.POST)
        if form.is_valid():
            booking = form.save(commit=False)
            booking.save(skip_recalculate=True)
            form.save_m2m()
            booking.recalculate_totals()
            booking.save(skip_recalculate=True)
            messages.success(
                request,
                f"Quote created! Your booking reference is {booking.reference_code}.",
            )
            return redirect("booking_detail", reference_code=booking.reference_code)
    else:
        form = BookingQuoteForm(initial=initial)

    categories_data = [
        {"id": c.id, "name": c.name, "starting_price": float(c.starting_price)}
        for c in EventCategory.objects.all()
    ]
    tiers_data = [
        {
            "id": t.id,
            "name": t.name,
            "base_fee": float(t.base_fee),
            "price_per_guest": float(t.price_per_guest),
        }
        for t in PlanningTier.objects.filter(is_active=True)
    ]
    addons_data = [
        {
            "id": a.id,
            "name": a.name,
            "pricing_type": a.pricing_type,
            "rate": float(a.rate),
        }
        for a in ServiceAddon.objects.filter(is_active=True)
    ]

    return render(
        request,
        "events/quote_builder.html",
        {
            "form": form,
            "pricing_json": json.dumps(
                {
                    "categories": categories_data,
                    "tiers": tiers_data,
                    "addons": addons_data,
                    "deposit_ratio": 0.30,
                }
            ),
        },
    )


def booking_detail(request, reference_code):
    booking = get_object_or_404(
        BookingRequest.objects.select_related("category", "planning_tier").prefetch_related("addons"),
        reference_code=reference_code.upper(),
    )
    guest_count = max(int(booking.guest_count or 0), 0)
    addon_items = []
    for addon in booking.addons.all():
        addon_items.append(
            {
                "addon": addon,
                "subtotal": addon.calculate_cost(guest_count),
            }
        )

    return render(
        request,
        "events/booking_detail.html",
        {
            "booking": booking,
            "addon_items": addon_items,
        },
    )


def booking_status(request):
    booking = None
    form = BookingLookupForm(request.GET or None)
    if request.GET and form.is_valid():
        ref = form.cleaned_data["reference_code"].strip().upper()
        contact = form.cleaned_data["contact_query"].strip().lower()
        candidate = BookingRequest.objects.filter(reference_code=ref).first()
        if candidate and contact in (
            candidate.client_email.strip().lower(),
            candidate.client_phone.strip().lower(),
        ):
            booking = candidate
        else:
            messages.error(
                request,
                "No matching booking found. Check your reference code and email or phone number.",
            )

    return render(
        request,
        "events/booking_status.html",
        {
            "form": form,
            "booking": booking,
        },
    )


def contact(request):
    if request.method == "POST":
        form = ContactInquiryForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(
                request,
                "Thanks for reaching out to Dokip Events! Our team will respond shortly.",
            )
            return redirect("contact")
    else:
        form = ContactInquiryForm()

    return render(request, "events/contact.html", {"form": form})


def _normalize_kenya_phone(raw_phone: str) -> str:
    digits = "".join(ch for ch in (raw_phone or "") if ch.isdigit())
    if digits.startswith("254") and len(digits) == 12:
        return digits
    if digits.startswith("0") and len(digits) == 10:
        return "254" + digits[1:]
    if len(digits) == 9 and digits[0] in ("7", "1"):
        return "254" + digits
    return digits


def lipa_na_mpesa_online(request):
    if request.method != "POST":
        return HttpResponse("Invalid request", status=405)

    phone_number = _normalize_kenya_phone(request.POST.get("phone", ""))
    raw_amount = request.POST.get("amount", "0").strip()
    reference_code = request.POST.get("reference_code", "DOKIP").strip().upper()

    if len(phone_number) != 12 or not phone_number.startswith("254"):
        messages.error(request, "Enter a valid Kenyan M-Pesa phone number (e.g., 07XXXXXXXX or 2547XXXXXXXX).")
        if reference_code and reference_code != "DOKIP":
            return redirect("booking_detail", reference_code=reference_code)
        return redirect("quote_builder")

    try:
        amount = max(int(Decimal(raw_amount)), 1)
    except Exception:
        messages.error(request, "Enter a valid payment amount.")
        if reference_code and reference_code != "DOKIP":
            return redirect("booking_detail", reference_code=reference_code)
        return redirect("quote_builder")

    booking = BookingRequest.objects.filter(reference_code=reference_code).first()
    callback_url = (getattr(settings, "MPESA_CALLBACK_URL", "") or "").strip()
    if not callback_url:
        callback_url = request.build_absolute_uri(reverse("mpesa_callback"))

    transaction_desc = f"Dokip Events {reference_code}"

    if not getattr(settings, "MPESA_CONSUMER_KEY", "") or not getattr(settings, "MPESA_CONSUMER_SECRET", ""):
        messages.warning(
            request,
            "M-Pesa Daraja credentials (MPESA_CONSUMER_KEY / MPESA_CONSUMER_SECRET) are not configured yet. STK Push was not dispatched.",
        )
        if booking:
            return redirect("booking_detail", reference_code=booking.reference_code)
        return redirect("quote_builder")

    try:
        cl = MpesaClient()
        response = cl.stk_push(
            phone_number, amount, reference_code, transaction_desc, callback_url
        )
    except Exception as exc:
        messages.error(request, f"Could not initiate M-Pesa STK Push: {exc}")
        if booking:
            return redirect("booking_detail", reference_code=booking.reference_code)
        return redirect("quote_builder")

    checkout_id = getattr(response, "checkout_request_id", None)
    if not checkout_id and isinstance(response, dict):
        checkout_id = response.get("CheckoutRequestID")

    if booking and checkout_id:
        booking.mpesa_checkout_id = str(checkout_id)
        booking.save(skip_recalculate=True)

    messages.success(
        request,
        f"STK Push sent to {phone_number} for KES {amount:,}. Complete the prompt on your phone to confirm {reference_code}.",
    )
    if booking:
        return redirect("booking_detail", reference_code=booking.reference_code)
    return HttpResponse(response)


@csrf_exempt
def mpesa_callback(request):
    if request.method != "POST":
        return JsonResponse({"status": "failure", "detail": "Method not allowed"}, status=405)

    try:
        payload = json.loads(request.body.decode("utf-8") or "{}")
    except Exception:
        return JsonResponse({"status": "failure", "detail": "Invalid JSON"}, status=400)

    stk_callback = (
        payload.get("Body", {}).get("stkCallback")
        if isinstance(payload, dict)
        else None
    )
    if not isinstance(stk_callback, dict):
        return JsonResponse({"ResultCode": 0, "ResultDesc": "Accepted"})

    checkout_request_id = str(stk_callback.get("CheckoutRequestID") or "").strip()
    result_code = stk_callback.get("ResultCode")

    booking = None
    if checkout_request_id:
        booking = BookingRequest.objects.filter(mpesa_checkout_id=checkout_request_id).first()

    if booking and int(result_code) == 0:
        amount_paid = None
        items = stk_callback.get("CallbackMetadata", {}).get("Item", [])
        for item in items:
            if isinstance(item, dict) and item.get("Name") == "Amount":
                try:
                    amount_paid = Decimal(str(item.get("Value"))).quantize(Decimal("0.01"))
                except Exception:
                    amount_paid = None
                break

        if amount_paid is not None:
            booking.deposit_paid_amount = (booking.deposit_paid_amount or Decimal("0.00")) + amount_paid
        elif booking.deposit_due:
            booking.deposit_paid_amount = booking.deposit_due

        booking.status = BookingRequest.STATUS_DEPOSIT_PAID
        booking.save(skip_recalculate=True)

    return JsonResponse({"ResultCode": 0, "ResultDesc": "Accepted"})