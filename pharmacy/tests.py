from datetime import timedelta
from decimal import Decimal

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from pharmacy.models import Medicine, Pharmacy

PW = 'Str0ngPass!9'


class MedilynkHardeningTests(TestCase):
    def setUp(self):
        self.ph = User.objects.create_user('pharma', 'p@example.com', PW, role='pharmacy')
        self.ph2 = User.objects.create_user('pharma2', 'p2@example.com', PW, role='pharmacy')
        self.se = User.objects.create_user('seeker', 's@example.com', PW, role='seeker')
        self.ad = User.objects.create_user('boss', 'a@example.com', PW, role='admin')

    def login(self, username):
        self.client.logout()
        self.client.login(username=username, password=PW)

    # 1. Login required & role-based access control
    def test_login_required_and_role_isolation(self):
        self.client.logout()
        for url_name in ('medicine_search', 'pharmacist_medicines', 'my_pharmacy', 'admin_pharmacies'):
            resp = self.client.get(reverse(url_name))
            self.assertEqual(resp.status_code, 302)
            self.assertIn(reverse('login'), resp['Location'])

        self.login('seeker')
        for url_name in ('pharmacy_dashboard', 'admin_dashboard', 'pharmacist_medicines', 'my_pharmacy', 'admin_pharmacies'):
            self.assertEqual(self.client.get(reverse(url_name)).status_code, 403)

        self.login('pharma')
        for url_name in ('patient_dashboard', 'medicine_search', 'admin_pharmacies', 'admin_dashboard'):
            self.assertEqual(self.client.get(reverse(url_name)).status_code, 403)

    # 2. Registration & login flow + validation
    def test_register_login_and_validation(self):
        resp = self.client.post(reverse('register'), {
            'username': 'new_pharma',
            'email': 'new_pharma@example.com',
            'password1': PW,
            'password2': PW,
        })
        self.assertRedirects(resp, reverse('patient_dashboard'))

        self.client.logout()
        bad_resp = self.client.post(reverse('register'), {
            'username': 'dup_seeker',
            'email': 's@example.com',
            'password1': PW,
            'password2': 'WrongPass!9',
        })
        self.assertEqual(bad_resp.status_code, 200)
        self.assertContains(bad_resp, 'already registered')

    # 3. Valid pharmacy setup + opening hours
    def test_pharmacy_valid_input_and_opening_hours(self):
        self.login('pharma')
        resp = self.client.post(
            reverse('my_pharmacy'),
            {
                'name': 'Cebu Care Pharmacy',
                'location': 'Colon, Cebu City',
                'contact_number': '+63 32 255 0142',
                'opening_hours': 'Open today · 8:00 AM – 9:00 PM',
                'is_active': 'on',
            },
            follow=True,
        )
        self.assertRedirects(resp, reverse('pharmacist_medicines'))
        pharmacy = Pharmacy.objects.get(owner=self.ph)
        self.assertEqual(pharmacy.name, 'Cebu Care Pharmacy')
        self.assertEqual(pharmacy.opening_hours, 'Open today · 8:00 AM – 9:00 PM')

    # 4. Invalid pharmacy input (short name, bad phone, duplicate name)
    def test_pharmacy_invalid_input(self):
        Pharmacy.objects.create(owner=self.ph2, name='Mercury Drug', location='Cebu City')
        self.login('pharma')
        resp = self.client.post(reverse('my_pharmacy'), {
            'name': 'Mercury Drug',
            'location': 'x',
            'contact_number': 'invalid_phone',
            'opening_hours': '',
        })
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'A pharmacy with this name already exists.')
        self.assertContains(resp, 'Location must be at least 3 characters.')
        self.assertContains(resp, 'id="id_contact_number"')

    # 5. Valid medicine create, status update, and delete
    def test_medicine_valid_crud_and_status(self):
        pharmacy = Pharmacy.objects.create(owner=self.ph, name='Cebu Care', location='Cebu City')
        self.login('pharma')

        create_resp = self.client.post(
            reverse('medicine_create'),
            {
                'name': 'Paracetamol',
                'generic_name': 'Acetaminophen',
                'strength': '500mg',
                'price': '8.50',
                'description': 'Analgesic/antipyretic',
                'status': 'available',
            },
            follow=True,
        )
        self.assertRedirects(create_resp, reverse('pharmacist_medicines'))
        med = Medicine.objects.get(pharmacy=pharmacy, name='Paracetamol')
        self.assertEqual(med.price, Decimal('8.50'))

        old_time = timezone.now() - timedelta(days=3)
        Medicine.objects.filter(pk=med.pk).update(availability_updated_at=old_time)

        status_resp = self.client.post(
            reverse('medicine_status', args=[med.pk]),
            {'status': 'low_stock'},
            follow=True,
        )
        self.assertRedirects(status_resp, reverse('pharmacist_medicines'))
        med.refresh_from_db()
        self.assertEqual(med.status, 'low_stock')
        self.assertGreater(med.availability_updated_at, old_time + timedelta(days=2))

        del_resp = self.client.post(reverse('medicine_delete', args=[med.pk]), follow=True)
        self.assertRedirects(del_resp, reverse('pharmacist_medicines'))
        self.assertFalse(Medicine.objects.filter(pk=med.pk).exists())

    # 6. Invalid medicine input (negative price, duplicate medicine, invalid status)
    def test_medicine_invalid_input(self):
        pharmacy = Pharmacy.objects.create(owner=self.ph, name='Cebu Care', location='Cebu City')
        Medicine.objects.create(pharmacy=pharmacy, name='Biogesic', strength='500mg', status='available')
        self.login('pharma')

        neg_price_resp = self.client.post(reverse('medicine_create'), {
            'name': 'Amoxicillin',
            'strength': '500mg',
            'price': '-5.00',
            'status': 'available',
        })
        self.assertEqual(neg_price_resp.status_code, 200)
        self.assertContains(neg_price_resp, 'Price cannot be negative.')

        dup_resp = self.client.post(reverse('medicine_create'), {
            'name': 'Biogesic',
            'strength': '500mg',
            'price': '7.00',
            'status': 'available',
        })
        self.assertEqual(dup_resp.status_code, 200)
        self.assertEqual(Medicine.objects.filter(pharmacy=pharmacy, name='Biogesic').count(), 1)

        med = Medicine.objects.get(pharmacy=pharmacy, name='Biogesic')
        bad_status_resp = self.client.post(
            reverse('medicine_status', args=[med.pk]),
            {'status': 'invalid_status'},
            follow=True,
        )
        self.assertEqual(bad_status_resp.status_code, 200)
        med.refresh_from_db()
        self.assertEqual(med.status, 'available')

    # 7. Blocked access to another pharmacy's medicine record
    def test_blocked_access_to_another_users_medicine(self):
        other_pharmacy = Pharmacy.objects.create(owner=self.ph2, name='Other Pharmacy', location='Mandaue')
        other_med = Medicine.objects.create(pharmacy=other_pharmacy, name='Mefenamic Acid', strength='500mg')
        Pharmacy.objects.create(owner=self.ph, name='My Pharmacy', location='Cebu City')

        self.login('pharma')
        self.assertEqual(self.client.get(reverse('medicine_edit', args=[other_med.pk])).status_code, 404)
        self.assertEqual(
            self.client.post(reverse('medicine_status', args=[other_med.pk]), {'status': 'out_of_stock'}).status_code,
            404,
        )
        self.assertEqual(self.client.post(reverse('medicine_delete', args=[other_med.pk])).status_code, 404)
        self.assertTrue(Medicine.objects.filter(pk=other_med.pk).exists())

    # 8. Seeker search & inactive pharmacy filtering
    def test_seeker_search_and_inactive_pharmacy_hidden(self):
        active_p = Pharmacy.objects.create(owner=self.ph, name='Active Drug', location='Cebu City', is_active=True)
        inactive_p = Pharmacy.objects.create(owner=self.ph2, name='Inactive Drug', location='Cebu City', is_active=False)

        active_med = Medicine.objects.create(pharmacy=active_p, name='Cetirizine', strength='10mg', status='available')
        inactive_med = Medicine.objects.create(pharmacy=inactive_p, name='Cetirizine', strength='10mg', status='available')

        self.login('seeker')
        search_resp = self.client.get(reverse('medicine_search') + '?q=Cetirizine')
        self.assertEqual(search_resp.status_code, 200)
        self.assertContains(search_resp, 'Active Drug')
        self.assertNotContains(search_resp, 'Inactive Drug')

        self.assertEqual(self.client.get(reverse('medicine_detail', args=[active_med.pk])).status_code, 200)
        self.assertEqual(self.client.get(reverse('medicine_detail', args=[inactive_med.pk])).status_code, 404)

    # 9. Admin actions & self-protection rules
    def test_admin_actions_and_self_protection(self):
        pharmacy = Pharmacy.objects.create(owner=self.ph, name='Test Pharmacy', location='Cebu City', is_active=True)
        med = Medicine.objects.create(pharmacy=pharmacy, name='Losartan', strength='50mg')
        self.login('boss')

        toggle_resp = self.client.post(reverse('pharmacy_toggle', args=[pharmacy.pk]), follow=True)
        self.assertEqual(toggle_resp.status_code, 200)
        pharmacy.refresh_from_db()
        self.assertFalse(pharmacy.is_active)

        self_del_resp = self.client.post(reverse('admin_user_delete', args=[self.ad.pk]), follow=True)
        self.assertEqual(self_del_resp.status_code, 200)
        self.assertTrue(User.objects.filter(pk=self.ad.pk).exists())

        del_med_resp = self.client.post(reverse('admin_medicine_delete', args=[med.pk]), follow=True)
        self.assertEqual(del_med_resp.status_code, 200)
        self.assertFalse(Medicine.objects.filter(pk=med.pk).exists())

    # 10. Profile update & GET blocked on POST-only actions
    def test_profile_update_and_post_only_endpoints(self):
        self.login('seeker')
        prof_resp = self.client.post(
            reverse('profile'),
            {
                'first_name': 'Maria',
                'last_name': 'Santos',
                'email': 's@example.com',
                'phone_number': '+63 917 000 1111',
                'area': 'Cebu City',
            },
            follow=True,
        )
        self.assertRedirects(prof_resp, reverse('profile'))
        self.assertContains(prof_resp, 'Profile saved.')

        self.login('pharma')
        pharmacy = Pharmacy.objects.create(owner=self.ph, name='Post Check Pharmacy', location='Cebu City')
        med = Medicine.objects.create(pharmacy=pharmacy, name='Ibuprofen', strength='200mg')
        self.assertEqual(self.client.get(reverse('medicine_delete', args=[med.pk])).status_code, 405)
        self.assertEqual(self.client.get(reverse('medicine_status', args=[med.pk])).status_code, 405)