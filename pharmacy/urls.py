from django.urls import path
from . import views

urlpatterns = [
    # Seeker
    path('search/', views.medicine_search, name='medicine_search'),
    path('medicines/<int:pk>/', views.medicine_detail, name='medicine_detail'),

    # Pharmacy
    path('my-pharmacy/', views.my_pharmacy, name='my_pharmacy'),
    path('my-medicines/', views.pharmacist_medicines, name='pharmacist_medicines'),
    path('my-medicines/add/', views.medicine_create, name='medicine_create'),
    path('my-medicines/<int:pk>/edit/', views.medicine_edit, name='medicine_edit'),
    path('my-medicines/<int:pk>/status/', views.medicine_status, name='medicine_status'),
    path('my-medicines/<int:pk>/delete/', views.medicine_delete, name='medicine_delete'),

    # Admin
    path('manage/users/', views.admin_users, name='admin_users'),
    path('manage/users/add/', views.admin_user_create, name='admin_user_create'),
    path('manage/users/<int:pk>/toggle/', views.admin_user_toggle, name='admin_user_toggle'),
    path('manage/users/<int:pk>/delete/', views.admin_user_delete, name='admin_user_delete'),
    path('manage/pharmacies/', views.admin_pharmacies, name='admin_pharmacies'),
    path('manage/pharmacies/<int:pk>/toggle/', views.pharmacy_toggle, name='pharmacy_toggle'),
    path('manage/medicines/', views.admin_medicines, name='admin_medicines'),
    path('manage/medicines/<int:pk>/delete/', views.admin_medicine_delete, name='admin_medicine_delete'),
    path('manage/system-records/', views.admin_system_records, name='admin_system_records'),
]