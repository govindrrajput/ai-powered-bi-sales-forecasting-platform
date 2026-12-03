"""Serializers for organizations."""
from rest_framework import serializers

from apps.organizations.models import Organization


class OrganizationSerializer(serializers.ModelSerializer):
    """Full representation of an organization."""

    class Meta:
        model = Organization
        fields = [
            "id",
            "name",
            "slug",
            "email",
            "phone",
            "address",
            "currency",
            "timezone",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]


class OrganizationCreateSerializer(serializers.ModelSerializer):
    """Serializer for Super Admin organization creation."""

    slug = serializers.SlugField(required=False, allow_blank=True)

    class Meta:
        model = Organization
        fields = ["name", "slug", "email", "phone", "address", "currency", "timezone"]
