import re
from rest_framework import serializers
from core.websites import WebsiteField
from .models import Customer, Person, Contact, Location, Opportunity, Activity


class Strict(serializers.ModelSerializer):
    def to_internal_value(self, data):
        if not isinstance(data, dict):
            raise serializers.ValidationError({"detail":"Expected an object."})
        if set(data) - {f.field_name for f in self._writable_fields}:
            raise serializers.ValidationError({"detail":"Unsupported or protected field."})
        return super().to_internal_value(data)


class PhoneFields(Strict):
    def validate_phone(self, value):
        if not value:
            return value
        digits = re.sub(r"[^0-9]", "", value)
        if not re.fullmatch(r"\+?[0-9().\s-]+", value) or not 3 <= len(digits) <= 15:
            raise serializers.ValidationError("Enter a phone number with 3 to 15 digits.")
        return value


class Profile(PhoneFields):
    website = WebsiteField(required=False, allow_blank=True, max_length=200)

    def validate(self, attrs):
        from foundation.catalog import SOURCES
        ref=attrs.get("referrer",getattr(self.instance,"referrer",None))
        category=attrs.get("acquisition",getattr(self.instance,"acquisition",SOURCES[0]))
        if ref:
            if ref==self.instance or category not in SOURCES[1:3]:
                raise serializers.ValidationError("Choose a different customer and a referral source.")
            if hasattr(ref,"retirement") and getattr(self.instance,"referrer_id",None)!=ref.pk:
                raise serializers.ValidationError("Select the current customer record.")
        return attrs

    def validate_tags(self, value):
        unique = {}
        for part in value.split(","):
            tag = part.strip()
            if tag:
                unique.setdefault(tag.casefold(), tag)
        result = ", ".join(unique.values())
        if len(result) > 250:
            raise serializers.ValidationError("Formatted tags must fit within 250 characters.")
        return result

    class Meta:
        model = Customer
        fields = ["id", "number", "version", "created", "updated", "name", "kind", "status",
                  "legal_name", "industry", "website", "email", "phone", "source", "acquisition", "referrer", "preferences", "hours", "appointments",
                  "tags", "notes"]


class PersonData(PhoneFields):
    class Meta:
        model = Person
        fields = ["id", "name", "email", "phone"]


RESPONSIBILITIES = {
    "Business": {"primary":"Primary point of contact", "owner":"Owner / decision maker",
                 "office":"Office manager / administration", "billing":"Billing / accounts payable",
                 "agreements":"Agreements / authorized signer","purchasing":"Purchasing / quote approval"},
    "Project": {"coordinator":"Project coordinator", "approval":"Design / final approval",
                "media":"Photos, video & brand assets", "content":"Website content / copy",
                "marketing":"Marketing / social media"},
    "Technical and site": {"it":"IT support / technology contact","web":"Website / domain / hosting administrator",
                           "access":"Location manager / site access"},
    "Other": {"other":"Other"},
}
DUTIES = {k:v for group in RESPONSIBILITIES.values() for k,v in group.items()}


class ContactData(Strict):
    responsibilities = serializers.ListField(child=serializers.ChoiceField(choices=DUTIES),
                                               source="duties",required=False,max_length=len(DUTIES))
    locations = serializers.PrimaryKeyRelatedField(many=True,read_only=True)

    def to_representation(self, instance):
        row = super().to_representation(instance)
        if instance.billing:
            row["responsibilities"].append("billing")
        row["locations"] = sorted(map(str,row["locations"]))
        return row

    def validate(self, attrs):
        duties = attrs.get("duties",getattr(self.instance,"duties",[]))
        if "duties" in attrs:
            billing = "billing" in duties
            if len(set(duties)) != len(duties) or attrs.get("billing",billing) != billing:
                raise serializers.ValidationError("Select each responsibility once with matching billing.")
            attrs.update(duties=[k for k in DUTIES if k in duties and k!="billing"],billing=billing)
        if "other" in duties:
            if not attrs.get("other",getattr(self.instance,"other","")).strip():
                raise serializers.ValidationError("Describe the other responsibility.")
        elif attrs.get("other"):
            raise serializers.ValidationError("Select Other before describing it.")
        else:
            attrs["other"]=""
        if attrs.get("affiliation",getattr(self.instance,"affiliation","unspecified"))!="external":
            if attrs.get("provider"):
                raise serializers.ValidationError("Select External provider first.")
            attrs["provider"]=""
        return attrs

    person = PersonData(read_only=True)
    shared = serializers.SerializerMethodField()

    def get_shared(self, record):
        if hasattr(record,"is_shared"):
            return record.is_shared
        return record.person.customers.filter(retirement__isnull=True).count() > 1

    class Meta:
        model = Contact
        fields = ["id", "person", "shared", "role", "responsibilities","other","affiliation","provider","locations", "billing", "archived", "notes"]
        validators = []  # Customer is scoped by URL. The service verifies the pair.


class SiteData(Strict):
    fileCount = serializers.IntegerField(read_only=True)
    class Meta:
        model = Location
        fields = ["id", "fileCount", "hours", "service_site", "arrival", "access", "parking", "name", "address", "city", "region", "postal", "country",
                  "billing", "notes", "archived"]


class DealData(Strict):
    value = serializers.DecimalField(max_digits=14, decimal_places=2, required=False,
                                     allow_null=True, min_value=0)

    class Meta:
        model = Opportunity
        fields = ["id", "name", "stage", "value", "next_step", "follow_up", "notes", "archived"]


class History(serializers.ModelSerializer):
    actor = serializers.CharField(source="actor.username")
    origin = serializers.CharField(source="customer.number")

    class Meta:
        model = Activity
        fields = ["id", "created", "actor", "origin", "subject", "version", "action", "changes", "reason"]
