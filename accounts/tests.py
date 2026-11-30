from django.contrib import admin
from django.contrib.auth.models import User
from django.core import mail
from django.test import override_settings
from django.urls import reverse

from core.testing import PASSWORD, PolarTestCase, make_user

from . import roles
from .models import Profile


class RoleTests(PolarTestCase):
    def test_role_comes_from_the_group(self):
        self.assertEqual(roles.role_of(self.hq), "Administrator")
        self.assertEqual(roles.role_of(self.mai_leader), "Station Leader")
        self.assertEqual(roles.role_of(self.mai_operator), "Operator")

    def test_ladder(self):
        self.assertTrue(roles.at_least_leader(self.hq))
        self.assertTrue(roles.at_least_leader(self.mai_leader))
        self.assertFalse(roles.at_least_leader(self.mai_operator))
        self.assertTrue(roles.at_least_operator(self.mai_operator))
        self.assertFalse(roles.is_admin(self.mai_leader))

    def test_superuser_counts_as_administrator(self):
        boss = make_user("boss", superuser=True)
        self.assertTrue(roles.is_admin(boss))

    def test_only_my_station(self):
        self.assertEqual(roles.my_stations(self.mai_operator).get(), self.mai)
        self.assertEqual(roles.my_stations(self.hq).count(), 3)


class LoginTests(PolarTestCase):
    def test_login_and_cookie(self):
        response = self.client.post(reverse("accounts:login"), {"username": "mai_leader", "password": PASSWORD})
        self.assertRedirects(response, reverse("core:dashboard"))
        self.assertEqual(response.cookies["last_username"].value, "mai_leader")
        # next time the login form is filled in from the cookie
        self.client.logout()
        self.client.cookies["last_username"] = "mai_leader"
        page = self.client.get(reverse("accounts:login"))
        self.assertEqual(page.context["form"].initial["username"], "mai_leader")

    def test_wrong_password(self):
        response = self.client.post(reverse("accounts:login"), {"username": "mai_leader", "password": "nope"})
        self.assertContains(response, "Incorrect username or password")
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_next_only_follows_links_inside_the_site(self):
        response = self.client.post(reverse("accounts:login"), {
            "username": "hq", "password": PASSWORD, "next": "https://evil.example.com/",
        })
        self.assertRedirects(response, reverse("core:dashboard"))

    def test_logout_needs_post(self):
        self.login(self.hq)
        self.assertEqual(self.client.get(reverse("accounts:logout")).status_code, 405)
        self.assertRedirects(self.client.post(reverse("accounts:logout")), reverse("core:landing"))

    def test_pages_need_login(self):
        url = reverse("core:dashboard")
        self.assertRedirects(self.client.get(url), f"{reverse('accounts:login')}?next={url}")


class SignUpTests(PolarTestCase):
    def data(self, **changes):
        data = {
            "first_name": "Meera", "last_name": "Iyer", "username": "meera", "email": "meera@example.org",
            "phone": "", "station": self.mai.pk, "role": "Operator",
            "password1": "Glacier-Core-2026!", "password2": "Glacier-Core-2026!",
        }
        data.update(changes)
        return data

    def test_signup_creates_a_waiting_account_and_tells_hq(self):
        response = self.client.post(reverse("accounts:signup"), self.data())
        self.assertRedirects(response, reverse("accounts:login"), fetch_redirect_response=False)
        user = User.objects.get(username="meera")
        self.assertFalse(user.is_active)
        self.assertTrue(user.profile.pending_approval)
        self.assertEqual(user.profile.station, self.mai)
        self.assertEqual(roles.role_of(user), "Operator")
        self.assertIn("hq@example.org", mail.outbox[0].to)

    def test_administrator_role_cannot_be_requested(self):
        response = self.client.post(reverse("accounts:signup"), self.data(role="Administrator"))
        self.assertIn("role", response.context["form"].errors)

    def test_decommissioned_station_is_not_offered(self):
        form = self.client.get(reverse("accounts:signup")).context["form"]
        self.assertNotIn(self.dkg, form.fields["station"].queryset)

    def test_duplicate_email_and_weak_password(self):
        response = self.client.post(reverse("accounts:signup"), self.data(email="HQ@example.org", password1="abc",
                                                                         password2="abc"))
        self.assertIn("email", response.context["form"].errors)
        self.assertIn("password2", response.context["form"].errors)

    def test_waiting_account_is_told_why_it_cannot_sign_in(self):
        self.client.post(reverse("accounts:signup"), self.data())
        response = self.client.post(reverse("accounts:login"), {"username": "meera", "password": "Glacier-Core-2026!"})
        self.assertContains(response, "waiting for approval")
        # a wrong password never reveals that the account exists
        response = self.client.post(reverse("accounts:login"), {"username": "meera", "password": "wrong-one"})
        self.assertNotContains(response, "waiting for approval")


class AccountRequestTests(PolarTestCase):
    def setUp(self):
        self.client.post(reverse("accounts:signup"), {
            "first_name": "Meera", "last_name": "Iyer", "username": "meera", "email": "meera@example.org",
            "station": self.mai.pk, "role": "Operator",
            "password1": "Glacier-Core-2026!", "password2": "Glacier-Core-2026!",
        })
        self.meera = User.objects.get(username="meera")

    def test_only_hq_sees_requests(self):
        self.login(self.mai_leader)
        self.assertEqual(self.client.get(reverse("accounts:requests")).status_code, 403)
        self.login(self.hq)
        self.assertContains(self.client.get(reverse("accounts:requests")), "Meera")

    def test_approve_with_role_and_station(self):
        self.login(self.hq)
        self.client.post(reverse("accounts:approve", args=[self.meera.pk]),
                         {"role": "Station Leader", "station": self.bha.pk})
        self.meera.refresh_from_db()
        self.assertTrue(self.meera.is_active)
        self.assertEqual(roles.role_of(self.meera), "Station Leader")
        self.assertEqual(self.meera.profile.station, self.bha)
        self.assertEqual(mail.outbox[-1].to, ["meera@example.org"])

    def test_reject_deletes_only_requests(self):
        self.login(self.hq)
        self.client.post(reverse("accounts:reject", args=[self.meera.pk]))
        self.assertFalse(User.objects.filter(username="meera").exists())
        response = self.client.post(reverse("accounts:reject", args=[self.mai_operator.pk]))
        self.assertEqual(response.status_code, 404)        # a real account can't be deleted here

    def test_admin_action_approves(self):
        user_admin = admin.site._registry[User]
        user_admin.message_user = lambda request, text: None
        user_admin.approve_requests(None, User.objects.filter(pk=self.meera.pk))
        self.assertFalse(Profile.objects.get(user=self.meera).pending_approval)


@override_settings(DEMO_MODE=True)
class DemoSwitchTests(PolarTestCase):
    def test_switch_to_a_demo_account(self):
        make_user("maitri_leader", "Station Leader", self.mai)
        response = self.client.post(reverse("accounts:switch"), {"username": "maitri_leader"})
        self.assertRedirects(response, reverse("core:dashboard"), fetch_redirect_response=False)
        self.assertEqual(self.client.get(reverse("core:dashboard")).context["my_role"], "Station Leader")

    def test_only_demo_accounts(self):
        response = self.client.post(reverse("accounts:switch"), {"username": "hq"})
        self.assertEqual(response.status_code, 403)

    @override_settings(DEMO_MODE=False)
    def test_off_outside_demo_mode(self):
        self.assertEqual(self.client.post(reverse("accounts:switch"), {"username": "hq_admin"}).status_code, 404)


class RolesPageTests(PolarTestCase):
    def test_page_marks_my_role(self):
        self.login(self.mai_operator)
        response = self.client.get(reverse("accounts:roles"))
        self.assertContains(response, "Roles &amp; access")
        self.assertEqual(response.context["my_role"], "Operator")
