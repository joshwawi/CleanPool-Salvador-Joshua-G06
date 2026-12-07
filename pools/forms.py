from datetime import timedelta
from decimal import Decimal

from django import forms
from django.utils import timezone

from .models import Pool, PoolMembership, PricingTier, Service

MAX_DAYS_AHEAD = 365
MAX_AREA_SQM = Decimal("100000")


def active_pool_on(user, day, exclude_pool=None):
    """Business rule (no double booking): a client may be in only one active pool per date."""
    qs = PoolMembership.objects.filter(client=user, pool__scheduled_date=day,
                                       pool__status__in=[Pool.STATUS_OPEN, Pool.STATUS_CONFIRMED])
    if exclude_pool is not None:
        qs = qs.exclude(pool=exclude_pool)
    return qs.exists()


class ServiceForm(forms.ModelForm):
    class Meta:
        model = Service
        fields = ["title", "category", "service_area", "price_per_sqm", "description", "is_published"]
        widgets = {"description": forms.Textarea(attrs={"rows": 4})}

    def __init__(self, *args, provider=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.provider = provider

    def clean_title(self):
        title = self.cleaned_data["title"].strip()
        if len(title) < 5:
            raise forms.ValidationError("Title must be at least 5 characters.")
        return title

    def clean_service_area(self):
        area = self.cleaned_data["service_area"].strip()
        if len(area) < 2:
            raise forms.ValidationError("Enter the city or district you serve.")
        return area

    def clean_is_published(self):
        publish = self.cleaned_data.get("is_published")
        # BR-06: only admin-verified providers may publish services.
        if publish and self.provider is not None and not self.provider.is_verified:
            raise forms.ValidationError(
                "Your provider account has not been verified by an administrator yet, so you cannot publish services.")
        return publish


class PricingTierForm(forms.ModelForm):
    class Meta:
        model = PricingTier
        fields = ["min_participants", "discount_percent"]

    def __init__(self, *args, service=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.service = service

    def clean_min_participants(self):
        n = self.cleaned_data["min_participants"]
        if self.service and self.service.tiers.filter(min_participants=n).exists():
            raise forms.ValidationError("A tier for this number of businesses already exists.")
        return n

    def clean(self):
        data = super().clean()
        n, pct = data.get("min_participants"), data.get("discount_percent")
        if self.service and n is not None and pct is not None:
            # Bigger pools must get a bigger discount, otherwise the tiers make no sense.
            lower = self.service.tiers.filter(min_participants__lt=n, discount_percent__gte=pct).first()
            higher = self.service.tiers.filter(min_participants__gt=n, discount_percent__lte=pct).first()
            if lower:
                self.add_error("discount_percent",
                               f"Discount must be higher than the {lower.discount_percent}% given for {lower.min_participants}+ businesses.")
            elif higher:
                self.add_error("discount_percent",
                               f"Discount must be lower than the {higher.discount_percent}% given for {higher.min_participants}+ businesses.")
        return data


class PoolForm(forms.ModelForm):
    # Only used when creating: the creator's own share is saved as the first membership.
    business_name = forms.CharField(max_length=120, label="Your business name", required=False)
    area_sqm = forms.DecimalField(min_value=Decimal("10"), max_digits=8, decimal_places=2, required=False,
                                  label="Your area to clean (sqm)")

    class Meta:
        model = Pool
        fields = ["service", "title", "location", "scheduled_date", "max_participants", "notes"]
        widgets = {"scheduled_date": forms.DateInput(attrs={"type": "date"}), "notes": forms.Textarea(attrs={"rows": 3})}

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user
        self.creating = self.instance.pk is None
        self.fields["service"].queryset = Service.objects.filter(is_published=True, provider__is_verified=True)
        self.fields["service"].label_from_instance = lambda s: f"{s.title} – {s.service_area} (₱{s.price_per_sqm}/sqm)"
        if self.creating:
            self.fields["business_name"].required = True
            self.fields["area_sqm"].required = True
        else:
            del self.fields["business_name"], self.fields["area_sqm"]
            self.fields["service"].disabled = True  # cannot switch provider after members joined
            self.fields["service"].queryset = Service.objects.filter(pk=self.instance.service_id)

    def clean_title(self):
        title = self.cleaned_data["title"].strip()
        if len(title) < 5:
            raise forms.ValidationError("Title must be at least 5 characters.")
        return title

    def clean_location(self):
        loc = self.cleaned_data["location"].strip()
        if len(loc) < 3:
            raise forms.ValidationError("Location must be at least 3 characters.")
        return loc

    def clean_business_name(self):
        name = self.cleaned_data.get("business_name", "").strip()
        if self.creating and len(name) < 2:
            raise forms.ValidationError("Enter your business name.")
        return name

    def clean_area_sqm(self):
        area = self.cleaned_data.get("area_sqm")
        if area is not None and area > MAX_AREA_SQM:
            raise forms.ValidationError(f"Area cannot be more than {MAX_AREA_SQM:,} sqm.")
        return area

    def clean_scheduled_date(self):
        d = self.cleaned_data["scheduled_date"]
        today = timezone.localdate()
        if d <= today:
            raise forms.ValidationError("Choose a date in the future.")
        if d > today + timedelta(days=MAX_DAYS_AHEAD):
            raise forms.ValidationError(f"Pools can be scheduled at most {MAX_DAYS_AHEAD} days ahead.")
        return d

    def clean(self):
        data = super().clean()
        day, title, service = data.get("scheduled_date"), data.get("title"), data.get("service")
        if self.user is not None and day:
            exclude = None if self.creating else self.instance
            if active_pool_on(self.user, day, exclude_pool=exclude):
                self.add_error("scheduled_date", "Your business is already in an active pool on this date.")
            elif self.creating and title and service:
                dup = Pool.objects.filter(created_by=self.user, service=service, scheduled_date=day,
                                          title__iexact=title, status__in=[Pool.STATUS_OPEN, Pool.STATUS_CONFIRMED])
                if dup.exists():
                    self.add_error("title", "You already created a pool with this title for that service and date.")
        return data

    def clean_max_participants(self):
        n = self.cleaned_data["max_participants"]
        if not self.creating and n < self.instance.participant_count:
            raise forms.ValidationError(f"{self.instance.participant_count} businesses already joined; cannot go below that.")
        return n


class MembershipForm(forms.ModelForm):
    class Meta:
        model = PoolMembership
        fields = ["business_name", "area_sqm", "notes"]

    def clean_business_name(self):
        name = self.cleaned_data["business_name"].strip()
        if len(name) < 2:
            raise forms.ValidationError("Enter your business name.")
        return name

    def clean_area_sqm(self):
        area = self.cleaned_data["area_sqm"]
        if area > MAX_AREA_SQM:
            raise forms.ValidationError(f"Area cannot be more than {MAX_AREA_SQM:,} sqm.")
        return area
