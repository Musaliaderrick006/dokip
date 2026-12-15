from django.urls import path
from . import views

urlpatterns = [
    path("", views.home, name="home"),
    path("services/", views.services, name="services"),
    path("portfolio/", views.portfolio, name="portfolio"),
    path("quote/", views.quote_builder, name="quote_builder"),
    path("booking/status/", views.booking_status, name="booking_status"),
    path("booking/<str:reference_code>/", views.booking_detail, name="booking_detail"),
    path("contact/", views.contact, name="contact"),
    path("pay/", views.lipa_na_mpesa_online, name="pay"),
    path("mpesa/callback/", views.mpesa_callback, name="mpesa_callback"),
]