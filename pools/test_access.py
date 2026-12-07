"""Access-control tests for the core feature (login required, roles, other users' records)."""
from datetime import date, timedelta
from decimal import Decimal

from django.test import TestCase
from django.urls import reverse

from accounts.models import User

from .models import Pool, PoolMembership, PricingTier, Service

PW = "StrongPass!234"


def mk(email, role):
    return User.objects.create_user(email, PW, full_name=email.split("@")[0], role=role,
                                    is_verified=(role == "provider"))


class CoreFeatureAccessTests(TestCase):
    def setUp(self):
        self.prov = mk("ap@test.com", "provider")
        self.prov2 = mk("ap2@test.com", "provider")
        self.owner = mk("ao@test.com", "client")
        self.member = mk("am@test.com", "client")
        self.outsider = mk("ax@test.com", "client")
        self.admin = mk("aa@test.com", "admin")
        self.svc = Service.objects.create(provider=self.prov, title="Access svc", service_area="X",
                                          price_per_sqm=Decimal("10"), is_published=True)
        self.tier = PricingTier.objects.create(service=self.svc, min_participants=2, discount_percent=10)
        self.pool = Pool.objects.create(created_by=self.owner, service=self.svc, title="Access pool", location="Loc",
                                        scheduled_date=date.today() + timedelta(days=9))
        self.m_owner = PoolMembership.objects.create(pool=self.pool, client=self.owner, business_name="Owner Biz",
                                                     area_sqm=Decimal("20"))
        self.m_member = PoolMembership.objects.create(pool=self.pool, client=self.member, business_name="Member Biz",
                                                      area_sqm=Decimal("30"))

    def login(self, user):
        self.client.logout()
        self.client.login(username=user.email, password=PW)

    def test_every_core_page_requires_login(self):
        urls = [reverse("pools:service_list"), reverse("pools:service_create"), reverse("pools:pool_list"),
                reverse("pools:my_pools"), reverse("pools:pool_create"), reverse("pools:provider_pools"),
                reverse("pools:admin_pools"), reverse("pools:service_detail", args=[self.svc.pk]),
                reverse("pools:pool_detail", args=[self.pool.pk]), reverse("pools:pool_edit", args=[self.pool.pk]),
                reverse("pools:pool_delete", args=[self.pool.pk]),
                reverse("pools:membership_edit", args=[self.m_owner.pk]),
                reverse("accounts:admin_providers")]
        for url in urls:
            r = self.client.get(url)
            self.assertEqual(r.status_code, 302, url)
            self.assertIn(reverse("accounts:login"), r.url, url)

    def test_post_actions_require_login(self):
        for url in (reverse("pools:pool_join", args=[self.pool.pk]), reverse("pools:pool_cancel", args=[self.pool.pk]),
                    reverse("pools:pool_action", args=[self.pool.pk, "confirm"]),
                    reverse("pools:tier_delete", args=[self.tier.pk]),
                    reverse("pools:membership_leave", args=[self.m_member.pk])):
            r = self.client.post(url)
            self.assertEqual(r.status_code, 302, url)
            self.assertIn(reverse("accounts:login"), r.url, url)
        self.assertEqual(self.pool.memberships.count(), 2)

    def test_roles_are_checked_in_the_view(self):
        self.login(self.owner)  # client
        for name in ("service_list", "service_create", "provider_pools", "admin_pools"):
            self.assertEqual(self.client.get(reverse(f"pools:{name}")).status_code, 403, name)
        self.login(self.prov)  # provider
        for name in ("pool_list", "my_pools", "pool_create", "admin_pools"):
            self.assertEqual(self.client.get(reverse(f"pools:{name}")).status_code, 403, name)
        self.login(self.admin)
        for name in ("pool_list", "my_pools", "service_list", "provider_pools"):
            self.assertEqual(self.client.get(reverse(f"pools:{name}")).status_code, 403, name)

    def test_client_cannot_edit_or_delete_another_clients_records(self):
        self.login(self.outsider)
        self.assertEqual(self.client.get(reverse("pools:pool_edit", args=[self.pool.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse("pools:pool_cancel", args=[self.pool.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse("pools:pool_delete", args=[self.pool.pk])).status_code, 404)
        self.assertEqual(self.client.get(reverse("pools:membership_edit", args=[self.m_owner.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse("pools:membership_leave", args=[self.m_owner.pk])).status_code, 404)
        self.pool.refresh_from_db()
        self.assertEqual(self.pool.status, Pool.STATUS_OPEN)
        self.assertEqual(self.pool.memberships.count(), 2)

    def test_member_cannot_edit_the_organisers_pool_or_share(self):
        self.login(self.member)
        self.assertEqual(self.client.get(reverse("pools:pool_edit", args=[self.pool.pk])).status_code, 404)
        self.assertEqual(self.client.get(reverse("pools:membership_edit", args=[self.m_owner.pk])).status_code, 404)

    def test_non_member_cannot_see_participants_but_member_can(self):
        self.login(self.outsider)
        self.assertNotContains(self.client.get(reverse("pools:pool_detail", args=[self.pool.pk])), "Member Biz")
        self.login(self.member)
        self.assertContains(self.client.get(reverse("pools:pool_detail", args=[self.pool.pk])), "Member Biz")

    def test_closed_pool_is_hidden_from_non_members(self):
        self.pool.status = Pool.STATUS_CONFIRMED
        self.pool.save()
        self.login(self.outsider)
        self.assertEqual(self.client.get(reverse("pools:pool_detail", args=[self.pool.pk])).status_code, 403)
        self.login(self.member)
        self.assertEqual(self.client.get(reverse("pools:pool_detail", args=[self.pool.pk])).status_code, 200)

    def test_other_provider_cannot_touch_pool_or_service(self):
        self.login(self.prov2)
        self.assertEqual(self.client.post(reverse("pools:pool_action", args=[self.pool.pk, "confirm"])).status_code, 403)
        self.assertEqual(self.client.get(reverse("pools:pool_detail", args=[self.pool.pk])).status_code, 403)
        self.assertEqual(self.client.get(reverse("pools:service_detail", args=[self.svc.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse("pools:tier_delete", args=[self.tier.pk])).status_code, 404)
        self.pool.refresh_from_db()
        self.assertEqual(self.pool.status, Pool.STATUS_OPEN)

    def test_wrong_role_cannot_run_status_actions(self):
        for who in (self.owner, self.outsider):
            self.login(who)
            self.assertEqual(self.client.post(reverse("pools:pool_action", args=[self.pool.pk, "confirm"])).status_code, 403)
        self.login(self.prov)  # provider may not use the admin-only action
        self.assertEqual(self.client.post(reverse("pools:pool_action", args=[self.pool.pk, "cancel"])).status_code, 403)
        self.login(self.admin)  # admin may not confirm
        self.assertEqual(self.client.post(reverse("pools:pool_action", args=[self.pool.pk, "confirm"])).status_code, 403)

    def test_provider_full_flow_confirm_then_complete(self):
        self.login(self.prov)
        self.client.post(reverse("pools:pool_action", args=[self.pool.pk, "confirm"]))
        self.pool.refresh_from_db()
        self.assertEqual(self.pool.status, Pool.STATUS_CONFIRMED)
        self.client.post(reverse("pools:pool_action", args=[self.pool.pk, "complete"]))
        self.pool.refresh_from_db()
        self.assertEqual(self.pool.status, Pool.STATUS_COMPLETED)

    def test_standard_features_still_work(self):
        """Registration -> login -> role dashboard -> profile -> logout (PD1 features)."""
        self.client.logout()
        self.client.post(reverse("accounts:register"), {"full_name": "Fresh", "email": "fresh@test.com", "phone": "",
                                                        "role": "client", "password1": PW, "password2": PW})
        self.assertTrue(User.objects.filter(email="fresh@test.com").exists())
        self.client.post(reverse("accounts:login"), {"email": "fresh@test.com", "password": PW})
        self.assertEqual(self.client.get(reverse("accounts:client_dashboard")).status_code, 200)
        self.assertEqual(self.client.get(reverse("accounts:profile")).status_code, 200)
        self.client.post(reverse("accounts:logout"))
        self.assertEqual(self.client.get(reverse("accounts:profile")).status_code, 302)
