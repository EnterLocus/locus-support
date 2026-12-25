"""The sample index covers everything the Gallery offers and finds samples by field."""
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import sample_index  # noqa: E402


class SampleIndexTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.index = sample_index.load()

    def test_every_downloadable_room_view_and_scene_is_listed(self):
        self.assertEqual(sample_index.check(self.index), [])
        scenes = json.loads((ROOT / 'data/gallery-scenes.json').read_text())['scenes']
        offered = {scene['exampleID'] for scene in scenes if scene.get('download')}
        listed = {sample['id'] for sample in self.index['samples'] if sample['kind'] == 'scene'}
        self.assertTrue(offered)
        self.assertLessEqual(offered, listed)

    def test_a_changed_or_withdrawn_download_is_reported(self):
        changed = json.loads(json.dumps(self.index))
        published = [sample for sample in changed['samples'] if 'url' in sample]
        published[0]['sha256'] = '0' * 64
        published[1]['id'] = 'space.gone'
        problems = '\n'.join(sample_index.check(changed))
        self.assertIn(published[0]['id'], problems)
        self.assertIn('no longer offered: space.gone', problems)

    def test_features_without_a_gallery_place_have_a_sample(self):
        for field, kind in (('midground.water.surf', 'view'), ('cloudSea.cumulus', 'view'), ('shore.swell', 'view'),
                            ('midground.sunShadowMap.projectCasters', 'view'), ('pointLights', 'view'),
                            ('waterShimmer.flowMap', 'view'), ('sky.body', 'view'), ('interactiveStates', 'view'),
                            ('midground.flowingWater', 'view'), ('textureFlow', 'room'),
                            ('fireworks.cues[].pistil', 'scene'), ('overrides.viewSoundAdjustments', 'scene')):
            with self.subTest(field=field):
                self.assertTrue(sample_index.find(self.index, field, kind))

    def test_fields_name_list_items_and_author_chosen_keys(self):
        found = sample_index.fields({'a': [{'b': 1}], 'lightsByID': {'desk': {'on': True}},
                                     'localizations': {'ja': {'title': 'x'}}})
        self.assertEqual(found, {'a', 'a[].b', 'lightsByID', 'lightsByID.<id>', 'lightsByID.<id>.on',
                                 'localizations'})

    def test_a_download_is_checked_before_it_is_unpacked(self):
        data = io.BytesIO()
        with zipfile.ZipFile(data, 'w') as package:
            package.writestr('catalog/scenes/scene.x/scene.json', '{}')
        data = data.getvalue()
        sample = {'id': 'scene.x', 'kind': 'scene', 'url': 'https://example.com/x', 'byteCount': len(data),
                  'sha256': sample_index.hashlib.sha256(data).hexdigest()}
        with tempfile.TemporaryDirectory() as folder:
            with mock.patch.object(sample_index, 'urlopen', lambda *_, **__: io.BytesIO(data)):
                bad = {'samples': [{**sample, 'sha256': '0' * 64}]}
                with self.assertRaisesRegex(ValueError, 'intact'):
                    sample_index.get(bad, 'scene.x', folder)
                self.assertEqual(list(Path(folder).iterdir()), [])
                target = sample_index.get({'samples': [sample]}, 'scene.x', folder)
                self.assertTrue((target / 'catalog/scenes/scene.x/scene.json').is_file())
                with self.assertRaisesRegex(ValueError, 'already exists'):
                    sample_index.get({'samples': [sample]}, 'scene.x', folder)


if __name__ == '__main__':
    unittest.main()
