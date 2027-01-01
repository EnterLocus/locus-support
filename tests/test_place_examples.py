"""Contracts for the public Place example downloads and their Gallery surfaces."""
import copy
import json
from pathlib import Path
import re
import shutil
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import build_site
import localization
import place_examples
import render_gallery

FIXTURE = ROOT / 'tests' / 'fixtures' / 'place-examples.json'
SHA256 = re.compile(r'[0-9a-f]{64}')


def fixture():
    return json.loads(FIXTURE.read_text())


def gallery():
    return json.loads((ROOT / 'data' / 'gallery.json').read_text())


def example(manifest, package_id):
    return next(item for item in manifest['examples'] if item['packageID'] == package_id)


class PublishedManifestTests(unittest.TestCase):
    """The committed manifest is public data for people and coding agents."""

    def setUp(self):
        self.manifest = json.loads((ROOT / 'data' / 'place-examples.json').read_text())

    def test_manifest_is_valid_and_published_at_a_stable_url(self):
        place_examples.validate(self.manifest)
        self.assertNotIn('data', build_site.EXCLUDED)
        self.assertEqual(place_examples.PUBLIC_URL, 'https://enterlocus.com/data/place-examples.json')

    def test_sakura_tutorial_matches_approved_downloads_and_gallery_filters(self):
        page = (ROOT / 'sakura-coast/index.html').read_text()
        guide = (ROOT / 'examples/sakura-coast/README.md').read_text()
        self.assertIn('../examples/sakura-coast/README.md', page)
        self.assertIn('../schemas/view-ambient-animations-v1.schema.json', page)
        for package_id, animated, sound in [
            ('destination.sakura-coast', 'true', 'false'),
            ('space.sakura-express', 'false', 'true'),
        ]:
            item = example(self.manifest, package_id)
            package = item['package']
            with self.subTest(package=package_id):
                self.assertIn(f'href="{package["url"]}" download="{package["fileName"]}"', page)
                self.assertIn(package['fileName'], guide)
                self.assertIn(package['sha256'], guide)
                self.assertIn('Technical preview', item['notes'])
                card = render_gallery.extra_example_card(item, 'en')
                self.assertIn(f'data-animated="{animated}" data-sound="{sound}"', card)

    def test_downloads_need_exact_redistribution_review(self):
        place_examples.load()
        for role in ('package', 'source'):
            for field, value in [('sha256', 'a' * 64), ('byteCount', 1)]:
                with self.subTest(role=role, field=field), tempfile.TemporaryDirectory() as temp:
                    manifest = copy.deepcopy(self.manifest)
                    manifest['examples'][0][role][field] = value
                    path = Path(temp) / 'place-examples.json'
                    path.write_text(json.dumps(manifest))
                    with self.assertRaisesRegex(ValueError, 'redistribution review'):
                        place_examples.load(path)

    def test_no_implicit_clearance_for_upcoming_or_relicensed_files(self):
        reviews = json.loads((ROOT / '.github/place-redistribution.json').read_text())
        entry = self.manifest['examples'][0]
        entry['upcoming'] = copy.deepcopy(entry)
        entry['upcoming']['source']['sha256'] = '0' * 64
        with self.assertRaisesRegex(ValueError, 'review for source'):
            place_examples.check_redistribution(self.manifest, reviews)
        del entry['upcoming']
        entry['license'] = 'LicenseRef-EnterLocus-Example'
        with self.assertRaisesRegex(ValueError, 'review for package'):
            place_examples.check_redistribution(self.manifest, reviews)

    def test_every_record_meets_the_data_contract(self):
        self.assertEqual(self.manifest['formatVersion'], 1)
        for license_id, url in self.manifest['licenses'].items():
            self.assertEqual(place_examples.LICENSES[license_id], url)
        for item in self.manifest['examples']:
            with self.subTest(example=item.get('packageID')):
                self.assertTrue({'packageID', 'kind', 'title', 'license', 'features',
                                 'package', 'source'} <= set(item))
                self.assertIn(item['kind'], {'room', 'view'})
                self.assertIn(item['license'], place_examples.LICENSES)
                self.assertTrue(set(item['features']) <= set(place_examples.FEATURES))
                files = place_examples.files(item)
                for record in files:
                    self.assertTrue(record['url'].startswith(
                        f'https://media.enterlocus.net/examples/{item["packageID"]}/'))
                    self.assertTrue(record['url'].endswith('/' + record['fileName']))
                    self.assertRegex(record['sha256'], SHA256)
                    self.assertGreater(record['byteCount'], 0)

    def test_gallery_examples_are_free_places(self):
        places = {place['id']: place for place in gallery()['places']}
        by_place, _extras = place_examples.match(gallery(), self.manifest)
        for place_id in by_place:
            with self.subTest(place=place_id):
                self.assertEqual(places[place_id]['access'], 'free')

    def test_upcoming_revisions_still_wait_for_their_app(self):
        # At release closeout the upcoming revision becomes the main entry.
        reader = place_examples.version(gallery()['appVersion'])
        for item in self.manifest['examples']:
            if item.get('upcoming'):
                with self.subTest(example=item['packageID']):
                    self.assertGreater(place_examples.version(item['upcoming']['appVersion']), reader,
                                       'promote the upcoming revision to the main entry')

    def test_no_placeholder_hashes(self):
        for item in self.manifest['examples']:
            for record in place_examples.files(item):
                with self.subTest(url=record['url']):
                    self.assertNotEqual(set(record['sha256']), {'0'}, 'replace the placeholder SHA-256')

    def test_notes_are_translated_in_every_catalog(self):
        notes = place_examples.all_notes(self.manifest)
        for locale in localization.TRANSLATED_LOCALES:
            catalog = localization.load_catalog(ROOT, locale)
            for note in notes:
                with self.subTest(locale=locale, note=note):
                    self.assertTrue(localization.has_translation(note, catalog))


class ValidationTests(unittest.TestCase):
    def assert_rejected(self, mutate, message):
        manifest = fixture()
        mutate(manifest)
        with self.assertRaisesRegex(ValueError, message):
            place_examples.validate(manifest)

    def test_fixture_is_valid(self):
        place_examples.validate(fixture())

    def test_rejects_wrong_host_scheme_or_path(self):
        for url in ['http://media.enterlocus.net/examples/space.hilltop-villa/space.hilltop-villa-1.0.14.locusplace',
                    'https://example.com/examples/space.hilltop-villa/space.hilltop-villa-1.0.14.locusplace',
                    'https://media.enterlocus.net/examples/space.other/space.hilltop-villa-1.0.14.locusplace']:
            with self.subTest(url=url):
                self.assert_rejected(lambda m: m['examples'][0]['package'].__setitem__('url', url), 'url must be')

    def test_rejects_bad_sha_size_and_versions(self):
        self.assert_rejected(lambda m: m['examples'][0]['package'].__setitem__('sha256', 'A' * 64), 'sha256')
        self.assert_rejected(lambda m: m['examples'][0]['source'].__setitem__('sha256', '…'), 'sha256')
        self.assert_rejected(lambda m: m['examples'][0]['package'].__setitem__('byteCount', 0), 'byteCount')
        self.assert_rejected(lambda m: m['examples'][0]['package'].__setitem__('contentVersion', 'v1'), 'version')

    def test_rejects_unknown_license_feature_and_fields(self):
        self.assert_rejected(lambda m: m['examples'][0].__setitem__('license', 'MIT'), 'license')
        self.assert_rejected(lambda m: m['licenses'].__setitem__('MIT', 'https://opensource.org/license/mit'),
                             'licenses')
        self.assert_rejected(lambda m: m['examples'][0]['features'].append('fog'), 'features')
        self.assert_rejected(lambda m: m['examples'][0]['features'].append('music'), 'features')
        self.assert_rejected(lambda m: m['examples'][0].__setitem__('thumbnail', 'x.jpg'), 'Each example')
        self.assert_rejected(lambda m: m['examples'][0]['source'].pop('blenderVersion'), 'source must have')

    def test_cc_by_is_reserved_for_the_demo_rooms(self):
        self.assert_rejected(lambda m: m['examples'][0].__setitem__('license', 'CC-BY-4.0'), 'demo Rooms')

    def test_rejects_kind_mismatch_and_duplicates(self):
        self.assert_rejected(lambda m: m['examples'][0].__setitem__('kind', 'view'), 'does not match')
        self.assert_rejected(lambda m: m['examples'].append(copy.deepcopy(m['examples'][0])), 'Duplicate')

    def test_upcoming_revision_rules(self):
        def upcoming(m):
            return example(m, 'space.hilltop-villa')['upcoming']
        self.assert_rejected(lambda m: upcoming(m).__setitem__('appVersion', '1.4.5'), 'appVersion must be newer')
        self.assert_rejected(lambda m: upcoming(m)['package'].__setitem__('contentVersion', '1.0.14'),
                             'contentVersion must be newer')
        self.assert_rejected(lambda m: upcoming(m)['package'].__setitem__('minimumAppVersion', '1.5.1'),
                             'newer App than its appVersion')
        self.assert_rejected(lambda m: upcoming(m)['package'].__setitem__('url', 'https://example.com/x.locusplace'),
                             'url must be')
        self.assert_rejected(lambda m: upcoming(m)['package'].__setitem__('sha256', 'X' * 64), 'sha256')
        self.assert_rejected(lambda m: upcoming(m)['features'].append('fog'), 'features')
        self.assert_rejected(lambda m: upcoming(m).__setitem__('contentVersion', '1.0.17'), 'upcoming must have')
        self.assert_rejected(lambda m: upcoming(m).__setitem__('source', example(m, 'space.hilltop-villa')['source']),
                             'differ from the current')

    def test_missing_manifest_means_no_examples(self):
        with tempfile.TemporaryDirectory() as directory:
            self.assertEqual(place_examples.load(Path(directory) / 'absent.json')['examples'], [])


class MatchRuleTests(unittest.TestCase):
    def setUp(self):
        self.gallery = gallery()
        self.manifest = fixture()

    def test_shows_current_or_older_installable_revisions_only(self):
        places = {place['id']: place for place in self.gallery['places']}
        manifest = copy.deepcopy(self.manifest)
        example(manifest, 'space.hilltop-villa')['package']['contentVersion'] = places['space.hilltop-villa']['contentVersion']
        by_place, extras = place_examples.match(self.gallery, manifest)
        # Hilltop Villa's package is the Gallery revision; Lakeside Cabin's is older.
        self.assertEqual(by_place['space.hilltop-villa']['package']['contentVersion'],
                         places['space.hilltop-villa']['contentVersion'])
        self.assertLess(place_examples.version(by_place['space.lakeside-cabin']['package']['contentVersion']),
                        place_examples.version(places['space.lakeside-cabin']['contentVersion']))
        # Newer than the Gallery snapshot, or not installable by the public App: hidden.
        self.assertNotIn('space.sunlit-cafe', by_place)
        self.assertNotIn('space.cloudvault-retreat', by_place)
        self.assertEqual([item['packageID'] for item in extras], ['space.minimal-study'])

    def test_built_in_places_only_check_installability(self):
        # A built-in Place ships in the App; its example is a separate package.
        demo = example(self.manifest, 'space.atrium-loft')
        demo['package']['contentVersion'] = '9.9.9'
        by_place, _extras = place_examples.match(self.gallery, self.manifest)
        self.assertIn('space.atrium-loft', by_place)
        demo['package']['minimumAppVersion'] = '9.0'
        by_place, _extras = place_examples.match(self.gallery, self.manifest)
        self.assertNotIn('space.atrium-loft', by_place)

    def test_version_comparison_is_numeric(self):
        self.assertGreater(place_examples.version('1.10.3'), place_examples.version('1.9.9'))
        self.assertEqual(place_examples.version('1.4'), place_examples.version('1.4.0'))


class RenderingTests(unittest.TestCase):
    def setUp(self):
        self.gallery = gallery()
        self.manifest = fixture()
        self.places = {place['id']: place for place in self.gallery['places']}

    def test_detail_shows_package_and_source_with_a_different_revision(self):
        item = example(self.manifest, 'space.hilltop-villa')
        page = render_gallery.place_page(self.places['space.hilltop-villa'], self.gallery, 'en', item)
        self.assertIn(item['package']['url'], page)
        self.assertIn(item['source']['url'], page)
        self.assertIn('1.0.14 · ZIP file (.locusplace) · 117.8 MB · Locus\u00a01.4.5 or later', page)
        self.assertIn('For version 1.0.17 · Blender 5.0.1 · 1.4 GB', page)
        self.assertIn('Light layers', page)
        self.assertIn('href="/asset-rights/#example-license">Locus Example License</a>', page)

    def test_upcoming_revision_shows_before_its_app_is_public(self):
        item = example(self.manifest, 'space.hilltop-villa')
        prior_gallery = copy.deepcopy(self.gallery)
        prior_gallery['appVersion'] = '1.4.7'
        self.assertLess(place_examples.version(prior_gallery['appVersion']), place_examples.version('1.5.0'))
        page = render_gallery.place_page(self.places['space.hilltop-villa'], prior_gallery, 'en', item)
        self.assertIn('>Coming in Locus 1.5.0</h3>', page)
        self.assertIn('1.0.17 · ZIP file (.locusplace) · 118.3 MB · Locus\u00a01.5.0 or later', page)
        self.assertIn(item['upcoming']['source']['url'], page)
        self.assertIn('Adds two Room TVs.', page)
        self.assertIn('Room TV', page)
        # The current revision stays first and keeps its own floor.
        self.assertLess(page.index(item['package']['url']), page.index(item['upcoming']['package']['url']))
        self.assertIn('Locus\u00a01.4.5 or later', page)
        zh = render_gallery.place_page(self.places['space.hilltop-villa'], self.gallery, 'zh-Hans', item)
        self.assertIn('将在 Locus 1.5.0 推出', zh)
        self.assertIn('Room 电视', zh)

    def test_upcoming_feature_line_only_when_features_differ(self):
        item = copy.deepcopy(example(self.manifest, 'space.hilltop-villa'))
        item['upcoming']['features'] = list(item['features'])
        page = render_gallery.place_page(self.places['space.hilltop-villa'], self.gallery, 'en', item)
        self.assertEqual(page.count('class="gallery-example-features"'), 1)

    def test_detail_with_package_only_and_matching_source_revision(self):
        lakeside = render_gallery.place_page(self.places['space.lakeside-cabin'], self.gallery, 'en',
                                             example(self.manifest, 'space.lakeside-cabin'))
        self.assertIn('Place package', lakeside)
        self.assertNotIn('Blender source', lakeside)
        atrium = render_gallery.place_page(self.places['space.atrium-loft'], self.gallery, 'en',
                                           example(self.manifest, 'space.atrium-loft'))
        self.assertIn('>Blender 4.5.3 · 21.4 MB<', atrium)
        self.assertIn('href="/asset-rights/#demo-room-notices">Creative Commons CC BY 4.0</a>', atrium)

    def test_detail_copy_is_localized(self):
        item = example(self.manifest, 'space.hilltop-villa')
        for locale in render_gallery.LOCALES:
            with self.subTest(locale=locale):
                page = render_gallery.place_page(self.places['space.hilltop-villa'], self.gallery, locale, item)
                copy_ = render_gallery.EXAMPLE_COPY[locale]
                for key in ('files', 'package', 'zip', 'source', 'license'):
                    self.assertIn(copy_[key], page)
                self.assertIn(render_gallery.FEATURE_COPY[locale]['generated-furniture'], page)
                prefix = '' if locale == 'en' else f'/{locale}'
                self.assertIn(f'href="{prefix}/asset-rights/#example-license"', page)
        self.assertIn('117,8 Mo', render_gallery.place_page(self.places['space.hilltop-villa'], self.gallery, 'fr', item))

    def test_withheld_example_explains_and_links_related_place(self):
        self.assertEqual(set(render_gallery.WITHHELD_COPY), set(render_gallery.LOCALES))
        for locale in render_gallery.LOCALES:
            with self.subTest(locale=locale):
                self.assertIn('{link}', render_gallery.WITHHELD_COPY[locale])
                page = render_gallery.place_page(self.places['destination.lakeshore-water-lab'], self.gallery, locale)
                self.assertIn('data-gallery-example-withheld="destination.lakeshore-water-lab"', page)
                prefix = '' if locale == 'en' else f'/{locale}'
                self.assertIn(f'href="{prefix}/gallery/place/cloud-garden-isles/"', page)
                self.assertNotIn('media.enterlocus.net/examples/', page)
        other = render_gallery.place_page(self.places['destination.golden-gate-hills'], self.gallery, 'en')
        self.assertNotIn('data-gallery-example-withheld', other)

    def test_every_locale_has_every_example_string_and_feature(self):
        for locale in render_gallery.LOCALES:
            with self.subTest(locale=locale):
                self.assertEqual(set(render_gallery.EXAMPLE_COPY[locale]), set(render_gallery.EXAMPLE_COPY['en']))
                self.assertEqual(set(render_gallery.FEATURE_COPY[locale]), set(place_examples.FEATURES))
                self.assertIn('{version}', render_gallery.EXAMPLE_COPY[locale]['minimum'])

    def test_gallery_filter_marks_example_places_and_lists_the_rest(self):
        page = render_gallery.gallery_page(self.gallery, 'en', self.manifest)
        self.assertIn('data-gallery-filter="example"', page)
        self.assertEqual(page.count('data-example="true" data-search'), 4 + 1)  # Gallery cards + one extra
        self.assertIn('data-gallery-more-examples hidden', page)
        self.assertIn('Minimal Study', page)
        self.assertNotIn('space.sunlit-cafe-9.0.0', page)

    def test_without_examples_there_is_no_download_ui(self):
        for manifest in (None, place_examples.empty_manifest()):
            page = render_gallery.gallery_page(self.gallery, 'en', manifest)
            self.assertNotIn('data-gallery-filter="example"', page)
            self.assertNotIn('data-gallery-more-examples', page)
            self.assertNotIn('data-example="true"', page)
        detail = render_gallery.place_page(self.places['space.hilltop-villa'], self.gallery, 'en')
        self.assertNotIn('gallery-example', detail)

    def test_build_renders_examples_and_tolerates_an_absent_manifest(self):
        with tempfile.TemporaryDirectory() as directory:
            root, output = Path(directory) / 'root', Path(directory) / 'out'
            (root / 'data').mkdir(parents=True)
            output.mkdir()
            shutil.copyfile(ROOT / 'data' / 'gallery.json', root / 'data' / 'gallery.json')
            shutil.copyfile(ROOT / 'sitemap.xml', output / 'sitemap.xml')
            render_gallery.build(root, output)
            self.assertNotIn('gallery-example', (output / 'gallery/place/hilltop-villa/index.html').read_text())
            shutil.copyfile(place_examples.MANIFEST_PATH, root / 'data' / 'place-examples.json')
            render_gallery.build(root, output)
            detail = (output / 'ja/gallery/place/hilltop-villa/index.html').read_text()
            self.assertIn(render_gallery.EXAMPLE_COPY['ja']['source'], detail)
            self.assertIn('data-gallery-filter="example"', (output / 'gallery/index.html').read_text())


class GuideTests(unittest.TestCase):
    def test_tutorials_point_people_and_agents_to_the_examples(self):
        for page in ['build-a-room', 'make-a-room', 'build-a-view', 'make-a-view', 'create-your-own-place']:
            with self.subTest(page=page):
                text = (ROOT / page / 'index.html').read_text()
                self.assertIn('href="../gallery/?examples"', text)
                self.assertIn('href="../data/place-examples.json"', text)
        guide = (ROOT / 'reference' / 'locusplace-format.md').read_text()
        for term in ['https://enterlocus.com/data/place-examples.json', '../gallery/?examples', 'Blender file', 'sha256',
                     '../asset-rights/#example-license']:
            self.assertIn(term, guide)

    def test_skills_explain_manifest_features_fetching_and_license_limits(self):
        for skill in ['build-original-locus-room', 'build-a-view']:
            with self.subTest(skill=skill):
                text = (ROOT / '.agents' / 'skills' / skill / 'SKILL.md').read_text()
                for term in ['https://enterlocus.com/data/place-examples.json', 'features', 'sha256',
                             'validate_locusplace.py', 'LicenseRef-EnterLocus-Example', 'template',
                             'including commercially', 're-upload', 'room-tv', '`upcoming`',
                             'https://enterlocus.com/asset-rights/#example-license']:
                    self.assertIn(term, text)

    def test_license_surfaces_agree(self):
        text = (ROOT / 'LICENSES' / 'LicenseRef-EnterLocus-Example.txt').read_text()
        self.assertTrue(text.startswith('Locus Example License (LicenseRef-EnterLocus-Example), version 1.1'))
        rights = (ROOT / 'asset-rights' / 'index.html').read_text()
        self.assertIn('id="example-license"', rights)
        self.assertIn('href="../LICENSES/LicenseRef-EnterLocus-Example.txt"', rights)
        self.assertNotIn('not licensed for redistribution, sublicensing, sale, or reuse elsewhere', rights)
        # Version 1.1 dropped the AI-training and outside-Locus bans; no surface may still state them.
        for path in ['asset-rights/index.html', 'LICENSE.md', 'README.md', 'reference/locusplace-format.md',
                     '.agents/skills/build-original-locus-room/SKILL.md', '.agents/skills/build-a-view/SKILL.md']:
            text = (ROOT / path).read_text()
            with self.subTest(path=path):
                self.assertNotRegex(text, r'(?i)train(?:ing)? (?:or fine-tune )?(?:an )?AI models?|outside Locus')
        self.assertIn('Use what you make anywhere, including commercially.', rights)
        self.assertIn('Re-upload the original example files.', rights)
        license_map = (ROOT / 'LICENSE.md').read_text()
        self.assertIn('## Locus Example License', license_map)
        self.assertIn('LICENSES/LicenseRef-EnterLocus-Example.txt', license_map)
        self.assertIn('Blender source', license_map)
        readme = (ROOT / 'docs' / 'site-maintenance.md').read_text()
        self.assertNotIn('Place-package download links', readme)
        self.assertIn('## Place example downloads', readme)


if __name__ == '__main__':
    unittest.main()
