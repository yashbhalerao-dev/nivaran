from django.urls import path

from accounts import views as account_views

from . import views

urlpatterns = [
    path("", views.home, name="home"),
    path("track/", views.track_form, name="track_form"),
    path("track/<str:ref>/", views.track, name="track"),
    path("officer/login/", account_views.staff_login_view, name="officer_login"),
    path("lang/", views.set_language, name="set_language"),
    path("i18n/<str:lang>.json", views.i18n_json, name="i18n_json"),
    path("officer/insights/", views.insights, name="insights"),
    path("my/", views.my_complaints, name="my"),
    path("transparency/", views.transparency, name="transparency"),
    path("officer/map/", views.officer_map, name="officer_map"),
    path("offline/", views.offline, name="offline"),
    path("manifest.webmanifest", views.manifest, name="manifest"),
    path("sw.js", views.service_worker, name="service_worker"),
    path("about/", views.about, name="about"),
    path("faq/", views.faq, name="faq"),
    path("contact/", views.contact, name="contact"),
    path("officer/", views.officer_desk, name="officer_desk"),
    path("officer/g/<str:ref>/", views.officer_case, name="officer_case"),
    path("media/p/<str:token>/", views.photo, name="photo"),
    path("officer/ai-activity/", views.traces, name="traces"),
    path("officer/ai-activity/<str:trace_id>/", views.trace_detail, name="trace_detail"),
]
