from django.core.management.base import BaseCommand
from django.db import transaction

from apps.catalog.models import Location, Tag

# Tags match CATEGORIES in the frontend's constants/domain.js.
TAGS = [
    ('Electrical', 'Power, lighting, projectors and other electrical faults.'),
    ('Mechanical', 'Moving parts, elevators, doors, HVAC and machinery.'),
    ('Plumbing', 'Pipes, taps, toilets, leaks and drainage.'),
    ('IT / Network', 'Computers, Wi-Fi, network and other technology.'),
    ('Furniture', 'Chairs, desks, boards and other furniture.'),
    ('Other', 'Anything that does not fit another tag.'),
]

# campus -> block -> floor -> rooms. Sample data taken from the frontend mocks;
# the IT department edits the real list in Django admin.
LOCATIONS = {
    'Nguyen Van Cu': {
        'Block A': {'Floor 3': ['A.301'], 'Floor 5': ['Elevator 1']},
        'Block B': {'Floor 2': ['B.204', 'Restroom B2']},
        'Block C': {'Floor 1': ['C.12'], 'Floor 3': ['C.31']},
        'Block I': {'Floor 2': ['I.21'], 'Floor 4': ['I.42']},
    },
    'Linh Trung': {
        'Block E': {'Floor 1': ['E.101'], 'Floor 2': []},
        'Canteen': {'Floor 1': ['Kitchen']},
        'Dorm A': {'Floor 1': ['A.105']},
        'Library': {'Floor 3': ['Reading area']},
    },
}


class Command(BaseCommand):
    help = 'Create the default tags and a sample location tree. Safe to run repeatedly.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--tags-only', action='store_true', help='Skip the sample locations.')

    @transaction.atomic
    def handle(self, *args, tags_only=False, **options):
        for name, description in TAGS:
            Tag.objects.get_or_create(name=name, defaults={'description': description})
        self.stdout.write(f'Tags: {Tag.objects.count()}')
        if tags_only:
            return

        def ensure(name, parent):
            location, _ = Location.objects.get_or_create(name=name, parent=parent)
            return location

        for campus, blocks in LOCATIONS.items():
            campus_loc = ensure(campus, None)
            for block, floors in blocks.items():
                block_loc = ensure(block, campus_loc)
                for floor, rooms in floors.items():
                    floor_loc = ensure(floor, block_loc)
                    for room in rooms:
                        ensure(room, floor_loc)
        self.stdout.write(f'Locations: {Location.objects.count()}')
