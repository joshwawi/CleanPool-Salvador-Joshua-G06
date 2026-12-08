from datetime import timedelta
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from accounts.models import User
from pools.models import Pool, PoolMembership, PricingTier, Service

PASSWORD = "CleanPool#2026"


class Command(BaseCommand):
    help = "Create demo accounts and sample services/pools (safe to run more than once)."

    @transaction.atomic
    def handle(self, *args, **opts):
        def user(email, name, role, **extra):
            u, _ = User.objects.get_or_create(email=email, defaults={"full_name": name, "role": role, **extra})
            # Running the command again restores access to the demo accounts.
            u.set_password(PASSWORD)
            u.status, u.failed_login_count, u.locked_until = "active", 0, None
            u.save()
            return u

        user("admin@cleanpool.test", "Demo Admin", User.ROLE_ADMIN, is_staff=True, is_superuser=True)
        prov = user("provider@cleanpool.test", "Sparkle Cleaners", User.ROLE_PROVIDER, is_verified=True)
        c1 = user("client1@cleanpool.test", "Maria Santos", User.ROLE_CLIENT)
        c2 = user("client2@cleanpool.test", "Juan Dela Cruz", User.ROLE_CLIENT)

        def service(title, category, area, price, description, tiers):
            svc, made = Service.objects.get_or_create(provider=prov, title=title, defaults={
                "category": category, "service_area": area, "price_per_sqm": Decimal(price),
                "description": description, "is_published": True})
            if made:
                for minimum, percent in tiers:
                    PricingTier.objects.create(service=svc, min_participants=minimum, discount_percent=percent)
            return svc

        office = service("Office deep cleaning", "office", "Cebu IT Park", "80.00",
                         "Floors, workstations, restrooms and pantry.", [(2, 10), (4, 20)])
        kitchen = service("Restaurant kitchen degreasing", "restaurant", "Mango Avenue", "120.00",
                          "Hoods, grease traps, floors and food preparation areas.", [(2, 8), (3, 15)])

        santos = (c1, "Santos Trading", "120")
        delacruz = (c2, "Dela Cruz Printing", "80")
        today = timezone.localdate()

        def pool(title, svc, location, days, status, members):
            p, made = Pool.objects.get_or_create(title=title, defaults={
                "created_by": members[0][0], "service": svc, "location": location, "max_participants": 5,
                "scheduled_date": today + timedelta(days=days), "status": status})
            if made:
                for client, business, area in members:
                    PoolMembership.objects.create(pool=p, client=client, business_name=business,
                                                  area_sqm=Decimal(area))

        # Dates are far ahead so the open pools stay usable while the project is being graded.
        pool("IT Park Friday cleaning", office, "Cebu IT Park, Tower 2", 90, Pool.STATUS_OPEN, [santos, delacruz])
        pool("Mango Avenue kitchen cleaning", kitchen, "Mango Avenue, Cebu City", 120, Pool.STATUS_OPEN, [delacruz])
        pool("Quarterly office cleaning", office, "Cebu Business Park", 75, Pool.STATUS_CONFIRMED, [santos, delacruz])
        pool("November office cleaning", office, "Cebu IT Park, Tower 1", -14, Pool.STATUS_COMPLETED,
             [santos, delacruz])
        self.stdout.write(self.style.SUCCESS(f"Demo data ready. All demo accounts use password: {PASSWORD}"))
