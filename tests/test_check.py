"""Each test breaks valid data in one way and expects the matching message. Run: python3 -m unittest discover tests"""
import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from build import DIAGRAMS, load  # noqa: E402
from c4.check import check_all  # noqa: E402

C2 = 'c2-container.json'


class CheckTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.valid = {name: load(name) for name, _ in DIAGRAMS.values()}
        cls.valid_details = load('details.json')

    def setUp(self):
        self.diagrams = copy.deepcopy(self.valid)
        self.details = copy.deepcopy(self.valid_details)
        self.c2 = self.diagrams[C2]

    def node(self, name):
        return next(node for node in self.c2['nodes'] if node['name'] == name)

    def arrow(self, source, target):
        return next(arrow for arrow in self.c2['arrows'] if (arrow['from'], arrow['to']) == (source, target))

    def assert_error(self, expected):
        errors = check_all(self.diagrams, self.details)
        self.assertTrue(any(expected in error for error in errors), f'"{expected}" not in {errors}')

    def test_current_data_is_valid(self):
        self.assertEqual(check_all(self.diagrams, self.details), [])

    def test_unknown_key(self):
        self.node('Redis')['colour'] = 'red'
        self.assert_error("unknown ['colour']")

    def test_unknown_kind(self):
        self.node('Redis')['kind'] = 'cache'
        self.assert_error('kind must be one of')

    def test_missing_icon(self):
        self.node('Redis')['icon'] = 'nothing'
        self.assert_error('icon "nothing" not found')

    def test_duplicate_name(self):
        self.node('Redis')['name'] = 'MinIO'
        self.assert_error('the name is used twice')

    def test_arrow_to_unknown_node(self):
        self.arrow('unichat-be', 'Redis')['to'] = 'Memcached'
        self.assert_error('there is no node named "Memcached"')

    def test_diagonal_path(self):
        self.arrow('unichat-be', 'Redis')['path'] = 'M720,616 L475,1090'
        self.assert_error('path must look like')

    def test_moved_node_leaves_its_arrow_behind(self):
        self.node('Redis')['box'][0] = 480
        self.assert_error('does not touch its "to" node')

    def test_path_through_node(self):
        self.arrow('unichat-be', 'Redis')['path'] = 'M720,616 V735 H475 V1090'
        self.assert_error('runs through node "unichat-zalo-personal"')

    def test_overlapping_nodes(self):
        self.node('RabbitMQ')['box'][0] = 560
        self.assert_error('overlaps node')

    def test_node_sticks_out_of_zone(self):
        self.node('Redis')['box'][1] = 1130
        self.assert_error('sticks out of zone')

    def test_text_too_long(self):
        self.node('Redis')['text'] = ['A very long description that cannot fit']
        self.assert_error('shorten it or widen the box')

    def test_too_many_lines(self):
        self.node('Redis')['text'] = ['a', 'b', 'c', 'd']
        self.assert_error('the content needs a height of')

    def test_label_on_node(self):
        self.arrow('unichat-be', 'Redis')['label_at'] = [475, 1120]
        self.assert_error('covers node "Redis"')

    def test_label_on_line(self):
        self.arrow('unichat-be', 'Redis')['label_at'] = [745, 990]
        self.assert_error('sits on the line of')

    def test_missing_detail(self):
        del self.details['Redis']
        self.assert_error('no entry for node "Redis"')

    def test_unused_detail(self):
        self.details['Kafka'] = {'notes': []}
        self.assert_error('entry "Kafka" matches no node')

    def test_sensitive_data(self):
        self.details['Redis']['notes'] = ['Runs at 10.0.0.1']
        self.assert_error('contains an IP address')
        self.details['Redis']['notes'] = ['See service.example.internal']
        self.assert_error('contains an internal host name')
        self.details['Redis']['notes'] = ['password: hunter2']
        self.assert_error('contains a credential')


if __name__ == '__main__':
    unittest.main()
