from django.core.exceptions import ValidationError
from django.db import models

# Report locations are picked as Campus > Block > Floor > Room (S02), so the
# tree is at most four levels deep. A report may stop at any level.
LEVEL_NAMES = ('campus', 'block', 'floor', 'room')


class Location(models.Model):
    name = models.CharField(max_length=150)
    description = models.TextField(blank=True, null=True)
    image_url = models.CharField(max_length=500, blank=True, null=True)
    parent = models.ForeignKey(
        'self', null=True, blank=True, on_delete=models.PROTECT,
        related_name='children')
    # Locations are deactivated, never deleted (NFR-06): old reports keep them.
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ('name', 'id')
        constraints = [
            models.UniqueConstraint(
                fields=('parent', 'name'), name='uniq_location_name_per_parent'),
            models.UniqueConstraint(
                fields=('name',), condition=models.Q(parent__isnull=True),
                name='uniq_root_location_name'),
        ]

    def ancestors(self):
        """Root first, excluding self. Safe even if a cycle was assigned in memory."""
        chain, node, seen = [], self.parent, {self.pk}
        while node is not None and node.pk not in seen:
            seen.add(node.pk)
            chain.append(node)
            node = node.parent
        return chain[::-1]

    @property
    def depth(self):
        """0 for a campus, 1 for a block, 2 for a floor, 3 for a room."""
        return len(self.ancestors())

    @property
    def level(self):
        return LEVEL_NAMES[min(self.depth, len(LEVEL_NAMES) - 1)]

    def is_selectable(self):
        """True when this location and all its parents are active.

        Report validation (Phase 3) must use this, not just ``is_active``.
        """
        return self.is_active and all(a.is_active for a in self.ancestors())

    def display_name(self):
        return ' › '.join([a.name for a in self.ancestors()] + [self.name])

    def _subtree_height(self):
        """Number of levels below this location (0 for a leaf)."""
        height, level_ids = 0, [self.pk]
        while level_ids:
            level_ids = list(Location.objects.filter(
                parent_id__in=level_ids).values_list('pk', flat=True))
            if level_ids:
                height += 1
        return height

    def clean(self):
        if self.parent_id is None:
            return
        node, seen = self.parent, set()
        while node is not None and node.pk not in seen:
            if self.pk is not None and node.pk == self.pk:
                raise ValidationError({'parent': 'A location cannot be inside itself.'})
            seen.add(node.pk)
            node = node.parent
        below = self._subtree_height() if self.pk is not None else 0
        if self.parent.depth + 1 + below >= len(LEVEL_NAMES):
            raise ValidationError(
                {'parent': 'Locations can only go as deep as campus, block, floor, room.'})

    def save(self, *args, **kwargs):
        self.clean()
        super().save(*args, **kwargs)

    def __str__(self):
        return self.display_name()


class Tag(models.Model):
    name = models.CharField(max_length=100, unique=True)
    description = models.TextField(blank=True, null=True)

    class Meta:
        ordering = ('id',)

    def __str__(self):
        return self.name
