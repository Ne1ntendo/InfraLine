from django.contrib import admin
from django.core.exceptions import ValidationError
from django.db.models import ProtectedError
from django.db.utils import IntegrityError
from django.test import TestCase
from rest_framework.test import APITestCase

from apps.accounts.models import User

from .models import Location, Tag


def make(name, parent=None, **kwargs):
    return Location.objects.create(name=name, parent=parent, **kwargs)


class LocationApiTests(APITestCase):
    def setUp(self):
        user = User.objects.create_user('an', 'an@example.com', 'Passw0rd!', full_name='An')
        self.client.force_authenticate(user)
        self.campus = make('Nguyen Van Cu')
        self.block = make('Block A', self.campus)
        self.floor = make('Floor 3', self.block)
        self.room = make('A.301', self.floor)

    def names(self, response):
        return [item['name'] for item in response.json()]

    def test_requires_login(self):
        self.client.force_authenticate(None)
        self.assertEqual(self.client.get('/api/locations').status_code, 401)
        self.assertEqual(self.client.get('/api/tags').status_code, 401)

    def test_roots_are_campuses_with_level_and_children_flag(self):
        make('Linh Trung')
        response = self.client.get('/api/locations')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.names(response), ['Linh Trung', 'Nguyen Van Cu'])
        by_name = {i['name']: i for i in response.json()}
        self.assertEqual(by_name['Nguyen Van Cu']['level'], 'campus')
        self.assertTrue(by_name['Nguyen Van Cu']['hasChildren'])
        self.assertFalse(by_name['Linh Trung']['hasChildren'])
        self.assertIsNone(by_name['Nguyen Van Cu']['parentId'])

    def test_children_levels_walk_down_the_tree(self):
        for parent, name, level in [
                (self.campus, 'Block A', 'block'),
                (self.block, 'Floor 3', 'floor'),
                (self.floor, 'A.301', 'room')]:
            item = self.client.get(f'/api/locations?parent={parent.id}').json()[0]
            self.assertEqual((item['name'], item['level'], item['parentId']),
                             (name, level, parent.id))
        self.assertEqual(
            self.client.get(f'/api/locations?parent={self.room.id}').json(), [])

    def test_empty_parent_means_roots(self):
        self.assertEqual(self.names(self.client.get('/api/locations?parent=')),
                         ['Nguyen Van Cu'])

    def test_inactive_locations_are_hidden(self):
        self.room.is_active = False
        self.room.save()
        self.assertEqual(
            self.client.get(f'/api/locations?parent={self.floor.id}').json(), [])
        # an inactive parent hides its whole subtree
        self.block.is_active = False
        self.block.save()
        self.assertEqual(
            self.client.get(f'/api/locations?parent={self.block.id}').json(), [])
        self.assertEqual(
            self.client.get(f'/api/locations?parent={self.campus.id}').json(), [])
        self.assertFalse(self.client.get('/api/locations').json()[0]['hasChildren'])

    def test_bad_parent_is_a_validation_error(self):
        response = self.client.get('/api/locations?parent=abc')
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()['error']['code'], 'validation_error')
        self.assertEqual(self.client.get('/api/locations?parent=99999').json(), [])

    def test_list_does_not_query_per_row(self):
        for i in range(10):
            make(f'Campus {i}')
        with self.assertNumQueries(1):
            self.client.get('/api/locations')


class LocationModelTests(TestCase):
    def test_depth_is_limited_to_four_levels(self):
        room = make('R', make('F', make('B', make('C'))))
        with self.assertRaises(ValidationError):
            make('Too deep', room)

    def test_cannot_move_a_branch_below_the_depth_limit(self):
        campus = make('C')
        block = make('B', campus)
        make('F', block)
        other = make('Other campus')
        other_block = make('OB', other)
        # campus (3 levels) under a block would need 5 levels
        campus.parent = other_block
        with self.assertRaises(ValidationError):
            campus.save()

    def test_cannot_move_a_location_inside_itself(self):
        campus = make('C')
        block = make('B', campus)
        campus.parent = block
        with self.assertRaises(ValidationError):
            campus.save()
        campus.parent = campus
        with self.assertRaises(ValidationError):
            campus.save()

    def test_names_are_unique_per_parent_including_campuses(self):
        campus = make('C')
        make('B', campus)
        with self.assertRaises(IntegrityError):
            make('B', campus)

    def test_duplicate_campus_names_are_rejected(self):
        make('C')
        with self.assertRaises(IntegrityError):
            make('C')

    def test_locations_with_children_cannot_be_deleted(self):
        campus = make('C')
        make('B', campus)
        with self.assertRaises(ProtectedError):
            campus.delete()

    def test_is_selectable_checks_ancestors(self):
        campus = make('C')
        block = make('B', campus)
        self.assertTrue(block.is_selectable())
        campus.is_active = False
        campus.save()
        block.refresh_from_db()
        self.assertFalse(block.is_selectable())

    def test_display_name(self):
        room = make('R', make('F', make('B', make('C'))))
        self.assertEqual(room.display_name(), 'C › B › F › R')

    def test_admin_cannot_delete(self):
        for model in (Location, Tag):
            self.assertFalse(admin.site._registry[model].has_delete_permission(None))
            self.assertIsNone(admin.site._registry[model].actions)


class TagTests(APITestCase):
    def setUp(self):
        user = User.objects.create_user('an', 'an@example.com', 'Passw0rd!', full_name='An')
        self.client.force_authenticate(user)

    def test_default_tags_match_frontend_categories(self):
        response = self.client.get('/api/tags')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            [t['name'] for t in response.json()],
            ['Electrical', 'Mechanical', 'Plumbing', 'IT / Network', 'Furniture', 'Other'])
        self.assertEqual(set(response.json()[0]), {'id', 'name', 'description'})

    def test_tags_are_read_only(self):
        self.assertEqual(self.client.post('/api/tags', {'name': 'X'}).status_code, 405)
