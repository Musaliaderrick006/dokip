import json
from datetime import timedelta
from decimal import Decimal
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from unittest.mock import patch

from .models import (
    BookingRequest,
    ContactInquiry,
    EventCategory,
    PlanningTier,
    PortfolioEvent,
    ServiceAddon,
)
from .views import _normalize_kenya_phone


class DokipEventsTests(TestCase):
    def setUp(self):
        self.category = EventCategory.objects.create(
            name="Corporate & Conferences",
            slug="corporate-conferences",
            icon_class="fa-briefcase",
            starting_price=Decimal("20000.00"),
            is_featured=True,
            display_order=1,
        )
        self.tier = PlanningTier.objects.create(
            name="Partial Planning",
            slug="partial-planning",
            summary="Vendor sourcing and event-day coordination.",
            deliverables="Run of show\nVendor check-in",
            base_fee=Decimal("35000.00"),
            price_per_guest=Decimal("200.00"),
            is_active=True,
            display_order=1,
        )
        self.flat_addon = ServiceAddon.objects.create(
            name="Sound, Lighting & AV",
            category_hint="Audio/Visual",
            pricing_type=ServiceAddon.PRICING_FLAT,
            rate=Decimal("25000.00"),
            is_active=True,
            display_order=1,
        )
        self.per_guest_addon = ServiceAddon.objects.create(
            name="Catering & Bar Coordination",
            category_hint="Catering",
            pricing_type=ServiceAddon.PRICING_PER_GUEST,
            rate=Decimal("1500.00"),
            is_active=True,
            display_order=2,
        )
        self.portfolio_item = PortfolioEvent.objects.create(
            title="Nairobi Tech Leadership Forum",
            category=self.category,
            venue="Westlands, Nairobi",
            guest_count=150,
            summary="Full staging and speaker schedule execution.",
            client_quote="Seamless from start to finish.",
            client_name="Jane Mwangi",
            is_featured=True,
        )

    def test_public_pages_return_200(self):
        for url_name in ["home", "services", "portfolio", "quote_builder", "booking_status", "contact"]:
            resp = self.client.get(reverse(url_name))
            self.assertEqual(resp.status_code, 200)

        filtered_resp = self.client.get(
            reverse("portfolio"), {"category": self.category.slug}
        )
        self.assertEqual(filtered_resp.status_code, 200)
        self.assertContains(filtered_resp, self.portfolio_item.title)

    def test_quote_creation_calculates_totals_and_redirects(self):
        future_date = timezone.now().date() + timedelta(days=30)
        resp = self.client.post(
            reverse("quote_builder"),
            {
                "client_name": "Musalia Derrick",
                "client_email": "musalia@example.com",
                "client_phone": "0712345678",
                "event_title": "Annual Pharmacy & Health Expo",
                "category": self.category.id,
                "planning_tier": self.tier.id,
                "addons": [self.flat_addon.id, self.per_guest_addon.id],
                "event_date": future_date.isoformat(),
                "event_end_date": (future_date + timedelta(days=1)).isoformat(),
                "location": "Nairobi",
                "guest_count": 100,
                "notes": "Morning keynote and afternoon breakout rooms.",
            },
        )
        self.assertEqual(resp.status_code, 302)
        booking = BookingRequest.objects.get(event_title="Annual Pharmacy & Health Expo")
        self.assertTrue(booking.reference_code.startswith("DKP-"))
        self.assertEqual(resp["Location"], reverse("booking_detail", kwargs={"reference_code": booking.reference_code}))

        # Category 20,000 + Tier (35,000 + 100 * 200 = 55,000) + Flat 25,000 + Per-guest (100 * 1,500 = 150,000) = 250,000
        self.assertEqual(booking.estimated_total, Decimal("250000.00"))
        self.assertEqual(booking.deposit_due, Decimal("75000.00"))

        detail_resp = self.client.get(resp["Location"])
        self.assertEqual(detail_resp.status_code, 200)
        self.assertContains(detail_resp, booking.reference_code)

    def test_quote_rejects_past_event_date(self):
        past_date = timezone.now().date() - timedelta(days=2)
        resp = self.client.post(
            reverse("quote_builder"),
            {
                "client_name": "Test Client",
                "client_email": "test@example.com",
                "client_phone": "0711000111",
                "event_title": "Past Event",
                "category": self.category.id,
                "planning_tier": self.tier.id,
                "event_date": past_date.isoformat(),
                "location": "Nairobi",
                "guest_count": 50,
            },
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(BookingRequest.objects.count(), 0)

    def test_booking_status_lookup_matches_email_or_phone(self):
        future_date = timezone.now().date() + timedelta(days=14)
        booking = BookingRequest.objects.create(
            client_name="Client One",
            client_email="client1@example.com",
            client_phone="0722000111",
            event_title="Summit Planning",
            category=self.category,
            planning_tier=self.tier,
            event_date=future_date,
            location="Nairobi",
            guest_count=60,
        )
        ok_resp = self.client.get(
            reverse("booking_status"),
            {"reference_code": booking.reference_code.lower(), "contact_query": "CLIENT1@EXAMPLE.COM"},
        )
        self.assertEqual(ok_resp.status_code, 200)
        self.assertContains(ok_resp, booking.event_title)

        bad_resp = self.client.get(
            reverse("booking_status"),
            {"reference_code": booking.reference_code, "contact_query": "wrong@example.com"},
        )
        self.assertEqual(bad_resp.status_code, 200)
        self.assertNotContains(bad_resp, booking.event_title)

    def test_contact_inquiry_submission(self):
        resp = self.client.post(
            reverse("contact"),
            {
                "name": "Wanjiku",
                "email": "wanjiku@example.com",
                "phone": "0700112233",
                "subject": "Custom Gala Inquiry",
                "message": "Looking for venue and AV options.",
            },
        )
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(ContactInquiry.objects.count(), 1)
        self.assertEqual(ContactInquiry.objects.first().subject, "Custom Gala Inquiry")

    def test_kenya_phone_normalization(self):
        self.assertEqual(_normalize_kenya_phone("0712345678"), "254712345678")
        self.assertEqual(_normalize_kenya_phone("0112345678"), "254112345678")
        self.assertEqual(_normalize_kenya_phone("712345678"), "254712345678")
        self.assertEqual(_normalize_kenya_phone("254712345678"), "254712345678")

    @override_settings(MPESA_CONSUMER_KEY="", MPESA_CONSUMER_SECRET="")
    def test_pay_warns_when_daraja_credentials_missing(self):
        future_date = timezone.now().date() + timedelta(days=20)
        booking = BookingRequest.objects.create(
            client_name="Pay Client",
            client_email="pay@example.com",
            client_phone="0712345678",
            event_title="Launch Event",
            category=self.category,
            planning_tier=self.tier,
            event_date=future_date,
            location="Nairobi",
            guest_count=50,
        )
        resp = self.client.post(
            reverse("pay"),
            {
                "phone": "0712345678",
                "amount": "10000",
                "reference_code": booking.reference_code,
            },
            follow=True,
        )
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "MPESA_CONSUMER_KEY")

    @override_settings(MPESA_CONSUMER_KEY="test_key", MPESA_CONSUMER_SECRET="test_secret")
    @patch("events.views.MpesaClient")
    def test_pay_and_callback_update_deposit_and_status(self, mock_client_cls):
        future_date = timezone.now().date() + timedelta(days=25)
        booking = BookingRequest.objects.create(
            client_name="Callback Client",
            client_email="cb@example.com",
            client_phone="0712345678",
            event_title="Gala Dinner",
            category=self.category,
            planning_tier=self.tier,
            event_date=future_date,
            location="Nairobi",
            guest_count=50,
        )
        mock_client_cls.return_value.stk_push.return_value = {
            "CheckoutRequestID": "ws_CO_1512202609500012345"
        }

        pay_resp = self.client.post(
            reverse("pay"),
            {
                "phone": "0712345678",
                "amount": "15000",
                "reference_code": booking.reference_code,
            },
        )
        self.assertEqual(pay_resp.status_code, 302)
        booking.refresh_from_db()
        self.assertEqual(booking.mpesa_checkout_id, "ws_CO_1512202609500012345")

        callback_payload = {
            "Body": {
                "stkCallback": {
                    "CheckoutRequestID": "ws_CO_1512202609500012345",
                    "ResultCode": 0,
                    "ResultDesc": "The service request is processed successfully.",
                    "CallbackMetadata": {
                        "Item": [
                            {"Name": "Amount", "Value": 15000},
                            {"Name": "MpesaReceiptNumber", "Value": "T123456789"},
                        ]
                    },
                }
            }
        }
        cb_resp = self.client.post(
            reverse("mpesa_callback"),
            data=json.dumps(callback_payload),
            content_type="application/json",
        )
        self.assertEqual(cb_resp.status_code, 200)
        booking.refresh_from_db()
        self.assertEqual(booking.deposit_paid_amount, Decimal("15000.00"))
        self.assertEqual(booking.status, BookingRequest.STATUS_DEPOSIT_PAID)