import csv
from datetime import timedelta

from django.contrib import messages
from django.contrib.auth import get_user_model
from django.core.paginator import Paginator
from django.db import IntegrityError, transaction
from django.db.models import Count, Q
from django.http import HttpResponse
from django.shortcuts import render, redirect, get_object_or_404
from django.utils import timezone
from django.views.decorators.http import require_POST

from accounts.decorators import role_required
from accounts.views import _build_seeker_context
from .forms import MedicineForm, PharmacyForm
from .models import Medicine, Pharmacy

User = get_user_model()


@role_required('seeker')
def medicine_search(request):
    return render(request, 'pharmacy/medicine_search.html', _build_seeker_context(request))


@role_required('seeker')
def medicine_detail(request, pk):
    med = get_object_or_404(
        Medicine.objects.select_related('pharmacy'),
        pk=pk,
        pharmacy__is_active=True,
    )
    listings = (
        Medicine.objects.filter(
            pharmacy__is_active=True,
            name__iexact=med.name,
            strength__iexact=med.strength,
        )
        .select_related('pharmacy')
        .order_by('-availability_updated_at')
    )
    if not listings.exists():
        listings = Medicine.objects.filter(pk=med.pk).select_related('pharmacy')

    return render(request, 'pharmacy/medicine_detail.html', {
        'medicine': med,
        'listings': listings,
        'pharmacy_count': listings.values('pharmacy_id').distinct().count(),
        'available_count': listings.filter(status='available').count(),
        'low_stock_count': listings.filter(status='low_stock').count(),
        'out_of_stock_count': listings.filter(status='out_of_stock').count(),
        'stale_cutoff': timezone.now() - timedelta(days=3),
    })


def _my_pharmacy(user):
    return Pharmacy.objects.filter(owner=user).first()


@role_required('pharmacy')
def my_pharmacy(request):
    pharmacy = _my_pharmacy(request.user)
    if request.method == 'POST':
        form = PharmacyForm(request.POST, instance=pharmacy)
        if form.is_valid():
            try:
                with transaction.atomic():
                    obj = form.save(commit=False)
                    obj.owner = request.user
                    obj.save()
                messages.success(request, "Pharmacy profile saved.")
                return redirect('pharmacist_medicines')
            except IntegrityError:
                messages.error(request, "Could not save pharmacy profile due to a duplicate or invalid record.")
        else:
            messages.error(request, "Please fix the errors below.")
    else:
        form = PharmacyForm(instance=pharmacy)

    return render(request, 'pharmacy/my_pharmacy.html', {
        'form': form,
        'pharmacy': pharmacy,
    })


@role_required('pharmacy')
def pharmacist_medicines(request):
    pharmacy = _my_pharmacy(request.user)
    if not pharmacy:
        messages.info(request, "Set up your pharmacy first before managing medicines.")
        return redirect('my_pharmacy')

    meds = pharmacy.medicines.order_by('-availability_updated_at', 'name')
    q = request.GET.get('q', '').strip()
    status = request.GET.get('status', '').strip()
    if q:
        meds = meds.filter(Q(name__icontains=q) | Q(generic_name__icontains=q))
    if status in dict(Medicine.STATUS_CHOICES):
        meds = meds.filter(status=status)

    paginator = Paginator(meds, 8)
    page_obj = paginator.get_page(request.GET.get('page', 1))

    return render(request, 'pharmacy/pharmacist_medicines.html', {
        'pharmacy': pharmacy,
        'page_obj': page_obj,
        'medicines': page_obj.object_list,
        'total_filtered': paginator.count,
        'q': q,
        'status': status,
        'statuses': Medicine.STATUS_CHOICES,
        'stale_cutoff': timezone.now() - timedelta(days=3),
    })


@role_required('pharmacy')
def medicine_create(request):
    pharmacy = _my_pharmacy(request.user)
    if not pharmacy:
        messages.info(request, "Set up your pharmacy first before adding medicines.")
        return redirect('my_pharmacy')

    if request.method == 'POST':
        form = MedicineForm(request.POST, pharmacy=pharmacy)
        if form.is_valid():
            try:
                with transaction.atomic():
                    m = form.save(commit=False)
                    m.pharmacy = pharmacy
                    m.availability_updated_at = timezone.now()
                    m.save()
                    pharmacy.save(update_fields=['updated_at'])
                messages.success(request, f"{m.name} was added to your listing.")
                return redirect('pharmacist_medicines')
            except IntegrityError:
                messages.error(request, "This medicine already exists in your pharmacy listing.")
        else:
            messages.error(request, "Please fix the errors below.")
    else:
        form = MedicineForm(pharmacy=pharmacy)

    return render(request, 'pharmacy/form.html', {
        'form': form,
        'pharmacy': pharmacy,
        'title': 'Add medicine',
        'subtitle': 'Seekers will see this listing as soon as you save.',
        'breadcrumb_label': 'Add medicine',
        'back_url': 'pharmacist_medicines',
    })


@role_required('pharmacy')
def medicine_edit(request, pk):
    m = get_object_or_404(Medicine.objects.select_related('pharmacy'), pk=pk, pharmacy__owner=request.user)
    if request.method == 'POST':
        form = MedicineForm(request.POST, instance=m, pharmacy=m.pharmacy)
        if form.is_valid():
            try:
                with transaction.atomic():
                    med = form.save(commit=False)
                    med.availability_updated_at = timezone.now()
                    med.save()
                    med.pharmacy.save(update_fields=['updated_at'])
                messages.success(request, f"{med.name} was updated.")
                return redirect('pharmacist_medicines')
            except IntegrityError:
                messages.error(request, "A duplicate medicine with the same name and strength already exists.")
        else:
            messages.error(request, "Please fix the errors below.")
    else:
        form = MedicineForm(instance=m, pharmacy=m.pharmacy)

    return render(request, 'pharmacy/form.html', {
        'form': form,
        'pharmacy': m.pharmacy,
        'title': 'Edit medicine',
        'subtitle': 'Changes update your live listing immediately.',
        'breadcrumb_label': 'Edit medicine',
        'back_url': 'pharmacist_medicines',
    })


@role_required('pharmacy')
@require_POST
def medicine_status(request, pk):
    m = get_object_or_404(Medicine.objects.select_related('pharmacy'), pk=pk, pharmacy__owner=request.user)
    new_status = request.POST.get('status')
    if new_status not in dict(Medicine.STATUS_CHOICES):
        messages.error(request, "Invalid availability status.")
    else:
        with transaction.atomic():
            m.status = new_status
            m.availability_updated_at = timezone.now()
            m.save()
            m.pharmacy.save(update_fields=['updated_at'])
        messages.success(request, f"{m.name} status updated to {m.get_status_display()}.")

    next_url = request.POST.get('next')
    if next_url and next_url.startswith('/'):
        return redirect(next_url)
    return redirect('pharmacist_medicines')


@role_required('pharmacy')
@require_POST
def medicine_delete(request, pk):
    m = get_object_or_404(Medicine.objects.select_related('pharmacy'), pk=pk, pharmacy__owner=request.user)
    pharmacy = m.pharmacy
    med_name = m.name
    with transaction.atomic():
        m.delete()
        pharmacy.save(update_fields=['updated_at'])
    messages.success(request, f"{med_name} was removed from your listing.")
    return redirect('pharmacist_medicines')


@role_required('admin')
def admin_users(request):
    users = User.objects.order_by('-date_joined')
    q = request.GET.get('q', '').strip()
    role = request.GET.get('role', '').strip()
    status = request.GET.get('status', '').strip()

    if q:
        users = users.filter(Q(username__icontains=q) | Q(email__icontains=q))
    if role and hasattr(User, 'role'):
        users = users.filter(role=role)
    if status == 'active':
        users = users.filter(is_active=True)
    elif status == 'inactive':
        users = users.filter(is_active=False)

    paginator = Paginator(users, 10)
    page_obj = paginator.get_page(request.GET.get('page', 1))

    return render(request, 'pharmacy/admin_users.html', {
        'page_obj': page_obj,
        'users_list': page_obj.object_list,
        'total_filtered': paginator.count,
        'q': q,
        'role': role,
        'status': status,
    })


@role_required('admin')
@require_POST
def admin_user_create(request):
    username = request.POST.get('username', '').strip()
    email = request.POST.get('email', '').strip()
    password = request.POST.get('password', '')
    role = request.POST.get('role', 'seeker').strip()
    is_active = request.POST.get('is_active') == 'on'
    pharmacy_name = request.POST.get('pharmacy_name', '').strip()
    pharmacy_location = request.POST.get('pharmacy_location', '').strip()

    allowed_roles = {choice[0] for choice in User.ROLE_CHOICES}
    if role not in allowed_roles:
        role = 'seeker'

    if not username or not password:
        messages.error(request, "Username and password are required.")
        return redirect('admin_users')

    if len(password) < 8:
        messages.error(request, "Password must be at least 8 characters long.")
        return redirect('admin_users')

    if User.objects.filter(username__iexact=username).exists():
        messages.error(request, f"Username '{username}' is already taken.")
        return redirect('admin_users')

    if email and User.objects.filter(email__iexact=email).exists():
        messages.error(request, f"Email '{email}' is already registered.")
        return redirect('admin_users')

    if role == 'pharmacy':
        if not pharmacy_name or not pharmacy_location:
            messages.error(request, "Pharmacy name and location are required for Pharmacy accounts.")
            return redirect('admin_users')
        if Pharmacy.objects.filter(name__iexact=pharmacy_name).exists():
            messages.error(request, f"A pharmacy named '{pharmacy_name}' already exists.")
            return redirect('admin_users')

    try:
        with transaction.atomic():
            new_user = User.objects.create_user(
                username=username,
                email=email,
                password=password,
                role=role,
                is_active=is_active,
                is_staff=(role == 'admin'),
            )
            if role == 'pharmacy':
                Pharmacy.objects.create(
                    owner=new_user,
                    name=pharmacy_name,
                    location=pharmacy_location,
                    is_active=is_active,
                )
        messages.success(request, f"User '{new_user.username}' created successfully.")
    except IntegrityError:
        messages.error(request, "Could not create user due to duplicate account details.")

    return redirect('admin_users')

@role_required('admin')
@require_POST
def admin_user_toggle(request, pk):
    target = get_object_or_404(User, pk=pk)
    if target.pk == request.user.pk:
        messages.error(request, "You cannot change your own active status.")
    else:
        with transaction.atomic():
            target.is_active = not target.is_active
            target.save(update_fields=['is_active'])
        state_label = "activated" if target.is_active else "deactivated"
        messages.success(request, f"User {target.username} has been {state_label}.")
    return redirect('admin_users')


@role_required('admin')
@require_POST
def admin_user_delete(request, pk):
    target = get_object_or_404(User, pk=pk)
    if target.pk == request.user.pk:
        messages.error(request, "You cannot delete your own account.")
    else:
        username = target.username
        with transaction.atomic():
            target.delete()
        messages.success(request, f"User {username} has been deleted.")
    return redirect('admin_users')


@role_required('admin')
def admin_pharmacies(request):
    items = Pharmacy.objects.select_related('owner').annotate(med_count=Count('medicines')).order_by('-created_at', 'name')
    q = request.GET.get('q', '').strip()
    status = request.GET.get('status', '').strip()
    location = request.GET.get('location', '').strip()

    if q:
        items = items.filter(Q(name__icontains=q) | Q(owner__username__icontains=q))
    if status == 'active':
        items = items.filter(is_active=True)
    elif status == 'inactive':
        items = items.filter(is_active=False)
    if location:
        items = items.filter(location__icontains=location)

    locations = Pharmacy.objects.exclude(location='').values_list('location', flat=True).distinct()
    paginator = Paginator(items, 8)
    page_obj = paginator.get_page(request.GET.get('page', 1))

    return render(request, 'pharmacy/admin_pharmacies.html', {
        'page_obj': page_obj,
        'pharmacies': page_obj.object_list,
        'total_filtered': paginator.count,
        'locations': locations,
        'q': q,
        'status': status,
        'location': location,
    })


@role_required('admin')
@require_POST
def pharmacy_toggle(request, pk):
    p = get_object_or_404(Pharmacy, pk=pk)
    with transaction.atomic():
        p.is_active = not p.is_active
        p.save(update_fields=['is_active'])
    state_label = "activated" if p.is_active else "deactivated"
    messages.success(request, f"Pharmacy {p.name} has been {state_label}.")
    return redirect('admin_pharmacies')


@role_required('admin')
def admin_medicines(request):
    meds = Medicine.objects.select_related('pharmacy').order_by('-availability_updated_at', 'name')
    q = request.GET.get('q', '').strip()
    pharmacy_id = request.GET.get('pharmacy', '').strip()
    status = request.GET.get('status', '').strip()

    if q:
        meds = meds.filter(Q(name__icontains=q) | Q(generic_name__icontains=q))
    if pharmacy_id.isdigit():
        meds = meds.filter(pharmacy_id=int(pharmacy_id))
    if status in dict(Medicine.STATUS_CHOICES):
        meds = meds.filter(status=status)

    paginator = Paginator(meds, 8)
    page_obj = paginator.get_page(request.GET.get('page', 1))

    return render(request, 'pharmacy/admin_medicines.html', {
        'page_obj': page_obj,
        'medicines': page_obj.object_list,
        'total_filtered': paginator.count,
        'pharmacies': Pharmacy.objects.order_by('name'),
        'statuses': Medicine.STATUS_CHOICES,
        'q': q,
        'pharmacy_id': pharmacy_id,
        'status': status,
    })


@role_required('admin')
@require_POST
def admin_medicine_delete(request, pk):
    m = get_object_or_404(Medicine.objects.select_related('pharmacy'), pk=pk)
    med_name = m.name
    pharmacy = m.pharmacy
    with transaction.atomic():
        m.delete()
        pharmacy.save(update_fields=['updated_at'])
    messages.success(request, f"{med_name} was deleted.")
    return redirect('admin_medicines')


@role_required('admin')
def admin_system_records(request):
    q = request.GET.get('q', '').strip()
    record_type = request.GET.get('type', 'all').strip()
    date_range = request.GET.get('range', '7d').strip()

    records = []
    now = timezone.now()
    cutoff = None
    if date_range == '24h':
        cutoff = now - timedelta(hours=24)
    elif date_range == '7d':
        cutoff = now - timedelta(days=7)
    elif date_range == '30d':
        cutoff = now - timedelta(days=30)

    med_qs = Medicine.objects.select_related('pharmacy', 'pharmacy__owner').order_by('-availability_updated_at')
    if cutoff:
        med_qs = med_qs.filter(availability_updated_at__gte=cutoff)
    for m in med_qs[:100]:
        actor = getattr(m.pharmacy.owner, 'username', 'pharmacy')
        records.append({
            'dt': m.availability_updated_at,
            'actor': actor,
            'actor_role': 'Pharmacy',
            'type': 'Status change',
            'details': f"{m.name}{(' ' + m.strength) if m.strength else ''}: {m.get_status_display()}",
        })

    user_qs = User.objects.order_by('-date_joined')
    if cutoff:
        user_qs = user_qs.filter(date_joined__gte=cutoff)
    for u in user_qs[:100]:
        role_map = {'seeker': 'Medicine seeker', 'pharmacy': 'Pharmacy', 'admin': 'Administrator'}
        records.append({
            'dt': u.date_joined,
            'actor': u.username,
            'actor_role': role_map.get(getattr(u, 'role', 'seeker'), 'Medicine seeker'),
            'type': 'Registration',
            'details': 'Account created',
        })

    if record_type != 'all':
        records = [r for r in records if r['type'].lower() == record_type.lower()]

    if q:
        ql = q.lower()
        records = [
            r for r in records
            if ql in r['actor'].lower() or ql in r['details'].lower() or ql in r['type'].lower()
        ]

    records.sort(key=lambda r: r['dt'], reverse=True)

    if request.GET.get('export') == 'csv':
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = 'attachment; filename="medilynk_system_records.csv"'
        writer = csv.writer(response)
        writer.writerow(['Date and time', 'Performed by', 'Role', 'Type', 'Details'])
        for r in records:
            writer.writerow([
                r['dt'].strftime('%Y-%m-%d %H:%M'),
                r['actor'],
                r['actor_role'],
                r['type'],
                r['details'],
            ])
        return response

    paginator = Paginator(records, 8)
    page_obj = paginator.get_page(request.GET.get('page', 1))

    return render(request, 'pharmacy/admin_system_records.html', {
        'page_obj': page_obj,
        'records': page_obj.object_list,
        'total_filtered': paginator.count,
        'q': q,
        'record_type': record_type,
        'date_range': date_range,
    })