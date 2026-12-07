from datetime import timedelta

from django.contrib import messages
from django.contrib.auth import login, logout, get_user_model
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import AuthenticationForm
from django.db.models import Q
from django.shortcuts import render, redirect
from django.utils import timezone

from .decorators import role_required, home_for
from .forms import PatientRegistrationForm, UserProfileForm, ForgotPasswordForm

User = get_user_model()


ROLE_LABELS = {
    'seeker': 'Medicine seeker',
    'pharmacy': 'Pharmacy',
    'admin': 'Admin',
}


def landing_view(request):
    if request.user.is_authenticated:
        return redirect('dashboard')
    return redirect('login')


def register_view(request):
    if request.user.is_authenticated:
        return redirect(home_for(request.user))

    role = request.POST.get('role') or request.GET.get('as') or 'seeker'
    if role == 'pharmacist':
        role = 'pharmacy'
    if role not in PatientRegistrationForm.ALLOWED_ROLES:
        role = 'seeker'

    if request.method == 'POST':
        form = PatientRegistrationForm(request.POST, role=role)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(request, "Account created. Welcome to Medilynk!")
            return redirect(home_for(user))
        messages.error(request, "Please fix the errors below.")
    else:
        form = PatientRegistrationForm(role=role)

    return render(request, 'accounts/register.html', {
        'form': form,
        'role': role,
        'role_label': ROLE_LABELS[role],
    })


def login_view(request):
    if request.user.is_authenticated:
        return redirect(home_for(request.user))
    if request.method == 'POST':
        form = AuthenticationForm(request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
            login(request, user)
            messages.success(request, f"Welcome back, {user.username}!")
            return redirect(home_for(user))
        messages.error(request, "Invalid username or password.")
    else:
        form = AuthenticationForm()
    return render(request, 'accounts/login.html', {'form': form})


def forgot_password_view(request):
    if request.user.is_authenticated:
        return redirect(home_for(request.user))

    initial = {}
    if request.GET.get('u'):
        initial['identifier'] = request.GET.get('u', '').strip()

    if request.method == 'POST':
        form = ForgotPasswordForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, "Password updated successfully! You can now sign in with your new password.")
            return redirect('login')
    else:
        form = ForgotPasswordForm(initial=initial)

    return render(request, 'accounts/forgot_password.html', {'form': form})


@login_required
def logout_view(request):
    logout(request)
    return redirect('login')


@login_required
def profile_view(request):
    if request.method == 'POST':
        if request.POST.get('remove_avatar') == '1' and hasattr(request.user, 'avatar') and request.user.avatar:
            request.user.avatar.delete(save=False)
            request.user.avatar = None
            request.user.save(update_fields=['avatar'])
            messages.success(request, "Profile saved.")
            return redirect('profile')

        form = UserProfileForm(request.POST, request.FILES, instance=request.user)
        if form.is_valid():
            user = form.save(commit=False)
            if 'phone_number' in form.cleaned_data and hasattr(user, 'phone_number'):
                user.phone_number = form.cleaned_data['phone_number'].strip()
            if 'area' in form.cleaned_data and hasattr(user, 'area'):
                user.area = form.cleaned_data['area'].strip()
            user.save()
            messages.success(request, "Profile saved.")
            return redirect('profile')
        messages.error(request, "Please fix the errors below.")
    else:
        form = UserProfileForm(instance=request.user)

    role_label = ROLE_LABELS.get(getattr(request.user, 'role', 'seeker'), 'Medicine seeker')
    return render(request, 'accounts/profile.html', {
        'form': form,
        'role_label': role_label,
    })


def _build_seeker_context(request):
    from pharmacy.models import Medicine, Pharmacy

    base_qs = Medicine.objects.filter(pharmacy__is_active=True).select_related('pharmacy')
    q = request.GET.get('q', '').strip()
    status = request.GET.get('status', '').strip()
    pharmacy_id = request.GET.get('pharmacy', '').strip()
    location = request.GET.get('location', '').strip()
    sort_by = request.GET.get('sort', 'recent').strip()
    open_only = request.GET.get('open_only') == '1'

    filtered = base_qs
    if q:
        filtered = filtered.filter(
            Q(name__icontains=q) | Q(generic_name__icontains=q) | Q(strength__icontains=q)
        )
    if pharmacy_id.isdigit():
        filtered = filtered.filter(pharmacy_id=int(pharmacy_id))
    if location:
        filtered = filtered.filter(pharmacy__location__icontains=location)
    if open_only:
        filtered = filtered.exclude(pharmacy__opening_hours='').exclude(pharmacy__opening_hours__icontains='closed')

    counts = {
        'all': filtered.count(),
        'available': filtered.filter(status='available').count(),
        'low_stock': filtered.filter(status='low_stock').count(),
        'out_of_stock': filtered.filter(status='out_of_stock').count(),
    }

    if status in dict(Medicine.STATUS_CHOICES):
        filtered = filtered.filter(status=status)

    order_map = {
        'recent': '-availability_updated_at',
        'price_asc': 'price',
        'price_desc': '-price',
        'name': 'name',
    }
    filtered = filtered.order_by(order_map.get(sort_by, '-availability_updated_at'), 'name')

    locations = (
        Pharmacy.objects.filter(is_active=True)
        .exclude(location='')
        .values_list('location', flat=True)
        .distinct()
    )

    return {
        'medicines': filtered,
        'total_count': base_qs.count(),
        'counts': counts,
        'pharmacies': Pharmacy.objects.filter(is_active=True),
        'locations': locations,
        'statuses': Medicine.STATUS_CHOICES,
        'q': q,
        'status': status,
        'pharmacy_id': pharmacy_id,
        'location': location,
        'sort_by': sort_by,
        'open_only': open_only,
        'stale_cutoff': timezone.now() - timedelta(days=3),
    }


@role_required('seeker')
def patient_dashboard_view(request):
    return render(request, 'accounts/patient_dashboard.html', _build_seeker_context(request))


@role_required('pharmacy')
def pharmacy_dashboard_view(request):
    from pharmacy.models import Pharmacy

    pharmacy = Pharmacy.objects.filter(owner=request.user).first()
    ctx = {'pharmacy': pharmacy}
    if pharmacy:
        meds = pharmacy.medicines.all()
        stale_cutoff = timezone.now() - timedelta(days=3)
        needs_update_qs = meds.filter(availability_updated_at__lte=stale_cutoff).order_by('availability_updated_at')
        latest_med = meds.order_by('-availability_updated_at').first()
        ctx.update({
            'total': meds.count(),
            'available': meds.filter(status='available').count(),
            'low_stock': meds.filter(status='low_stock').count(),
            'out_of_stock': meds.filter(status='out_of_stock').count(),
            'recent_medicines': meds.order_by('-availability_updated_at')[:5],
            'latest_update': latest_med.availability_updated_at if latest_med else pharmacy.updated_at,
            'needs_update_medicines': needs_update_qs[:5],
            'needs_update_count': needs_update_qs.count(),
        })
    return render(request, 'accounts/pharmacy_dashboard.html', ctx)


@role_required('admin')
def admin_dashboard_view(request):
    from pharmacy.models import Medicine, Pharmacy

    now = timezone.now()
    last_24h = now - timedelta(hours=24)
    stale_7d = now - timedelta(days=7)

    active_meds = Medicine.objects.filter(pharmacy__is_active=True)
    recent_meds = Medicine.objects.select_related('pharmacy').order_by('-availability_updated_at')[:5]
    recent_activity = [
        {
            'icon': 'bi-check-circle',
            'title': f"{m.pharmacy.name} set {m.name} to {m.get_status_display()}",
            'meta': m.availability_updated_at,
        }
        for m in recent_meds
    ]

    return render(request, 'accounts/admin_dashboard.html', {
        'total_patients': User.objects.filter(role='seeker').count(),
        'total_pharmacies_accounts': User.objects.filter(role='pharmacy').count(),
        'total_pharmacies': Pharmacy.objects.count(),
        'total_users': User.objects.count(),
        'participating_pharmacies_count': Pharmacy.objects.filter(is_active=True).count(),
        'total_medicines': Medicine.objects.count(),
        'updated_last_24h': Medicine.objects.filter(availability_updated_at__gte=last_24h).count(),
        'avail_counts': {
            'available': active_meds.filter(status='available').count(),
            'low_stock': active_meds.filter(status='low_stock').count(),
            'out_of_stock': active_meds.filter(status='out_of_stock').count(),
        },
        'recent_activity': recent_activity,
        'inactive_pharmacies_count': Pharmacy.objects.filter(is_active=False).count(),
        'stale_listings_count': Medicine.objects.filter(availability_updated_at__lte=stale_7d).count(),
    })