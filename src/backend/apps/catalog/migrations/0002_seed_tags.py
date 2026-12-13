from django.db import migrations

TAGS = [
    ('Electrical', 'Power, lighting, projectors and other electrical faults.'),
    ('Mechanical', 'Moving parts, elevators, doors, HVAC and machinery.'),
    ('Plumbing', 'Pipes, taps, toilets, leaks and drainage.'),
    ('IT / Network', 'Computers, Wi-Fi, network and other technology.'),
    ('Furniture', 'Chairs, desks, boards and other furniture.'),
    ('Other', 'Anything that does not fit another tag.'),
]


def seed_tags(apps, schema_editor):
    Tag = apps.get_model('catalog', 'Tag')
    for name, description in TAGS:
        Tag.objects.get_or_create(name=name, defaults={'description': description})


class Migration(migrations.Migration):
    dependencies = [('catalog', '0001_initial')]
    # Tags are never removed on rollback: reports may already use them.
    operations = [migrations.RunPython(seed_tags, migrations.RunPython.noop)]
