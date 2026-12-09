from django.urls import path
from . import views

urlpatterns = [
    path('', views.landing_view, name='landing'),
    path('register/', views.register_view, name='register'),
    path('login/', views.login_view, name='login'),
    path('forgot-password/', views.forgot_password_view, name='forgot_password'),
    path('logout/', views.logout_view, name='logout'),
    path('profile/', views.profile_view, name='profile'),
    path('dashboard/', views.dashboard_redirect_view, name='dashboard'),
    path('patient-dashboard/', views.patient_dashboard_view, name='patient_dashboard'),
    path('pharmacy-dashboard/', views.pharmacy_dashboard_view, name='pharmacy_dashboard'),
    path('admin-dashboard/', views.admin_dashboard_view, name='admin_dashboard'),
]
