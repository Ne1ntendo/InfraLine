from django.db.models import Count, Q
from rest_framework.exceptions import ValidationError
from rest_framework.generics import ListAPIView

from .models import Location, Tag
from .serializers import LocationSerializer, TagSerializer


class LocationListView(ListAPIView):
    """Children of ?parent=<id>, or the campuses when parent is missing/empty.

    Not paginated: it feeds the cascading dropdowns of S02/S04.
    """
    serializer_class = LocationSerializer
    pagination_class = None

    def get_queryset(self):
        parent = self.request.query_params.get('parent')
        # order_by is explicit: Meta.ordering is ignored on annotated (GROUP BY) queries.
        locations = Location.objects.filter(is_active=True).annotate(
            active_child_count=Count('children', filter=Q(children__is_active=True))
        ).order_by('name', 'id')
        if parent in (None, ''):
            return locations.filter(parent__isnull=True)
        if not parent.isdigit():
            raise ValidationError({'parent': ['Must be a location id.']})
        # An inactive or unknown parent simply has no selectable children.
        return locations.filter(parent_id=int(parent), parent__is_active=True)


class TagListView(ListAPIView):
    serializer_class = TagSerializer
    pagination_class = None
    queryset = Tag.objects.all()
