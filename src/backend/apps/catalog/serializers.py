from rest_framework import serializers

from .models import Location, Tag


class LocationSerializer(serializers.ModelSerializer):
    parentId = serializers.IntegerField(source='parent_id', read_only=True)
    imageUrl = serializers.CharField(source='image_url', read_only=True)
    level = serializers.CharField(read_only=True)
    hasChildren = serializers.SerializerMethodField()

    class Meta:
        model = Location
        fields = ('id', 'name', 'description', 'imageUrl', 'parentId', 'level', 'hasChildren')

    def get_hasChildren(self, obj):
        # Set by the view's annotation, so listing needs no extra query per row.
        return bool(getattr(obj, 'active_child_count', 0))


class TagSerializer(serializers.ModelSerializer):
    class Meta:
        model = Tag
        fields = ('id', 'name', 'description')
