"""Gallery rendering contracts for the public static site."""
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))


class GallerySiteTests(unittest.TestCase):
    def setUp(self):
        self.manifest = json.loads((ROOT / "data" / "gallery.json").read_text())

    def test_lowpoly_pairs_are_exposed_in_their_public_series(self):
        from tools import external_assets
        groups = {
            "low-poly-cabins": {"space.cloud-garden-cabin", "space.root-library", "space.layered-lodge"},
            "low-poly-landscapes": {"destination.cloud-garden-isles", "destination.ancient-forest",
                                    "destination.jungle-terraces"},
        }
        places = {place["id"]: place for place in self.manifest["places"]}
        series = {group["id"]: group for group in self.manifest["series"]}
        assets = external_assets.load_manifest()
        by_url = {asset["url"]: asset for asset in assets.values()}
        for group, members in groups.items():
            self.assertEqual(set(series[group]["members"]), members)
            for identity in members:
                place = places[identity]
                self.assertNotIn("previewRelease", place)
                self.assertEqual(place["image"]["sha256"], by_url[place["image"]["url"]]["sha256"])
                self.assertTrue(place["image"]["url"].startswith("https://media.enterlocus.net/gallery/"))

    def test_build_writes_localized_place_and_series_pages_with_seo(self):
        from tools import build_site, render_gallery
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            shutil.copyfile(ROOT / 'sitemap.xml', output / 'sitemap.xml')
            catalogs = {locale: build_site.load_catalog(ROOT, locale) for locale in build_site.LOCALES}
            render_gallery.build(ROOT, output, catalogs, build_site._translate_document)
            for locale in build_site.LOCALES:
                prefix = output if locale == "en" else output / locale
                gallery = (prefix / "gallery" / "index.html").read_text()
                self.assertIn('data-gallery', gallery)
                self.assertIn('data-gallery-search', gallery)
                from tools.render_gallery import PREVIEW_COPY
                self.assertIn(PREVIEW_COPY[locale]["still"], gallery)
                self.assertIn(f'hreflang="{locale}"', gallery)
                for place in self.manifest["places"]:
                    self.assertTrue((prefix / "gallery" / "place" / place["slug"] / "index.html").is_file())
                for series in self.manifest["series"]:
                    self.assertTrue((prefix / "gallery" / "series" / series["id"] / "index.html").is_file())
            sitemap = (output / "sitemap.xml").read_text()
            self.assertIn("https://enterlocus.com/gallery/", sitemap)
            first = self.manifest["places"][0]
            self.assertIn(f'https://enterlocus.com/fr/gallery/place/{first["slug"]}/', sitemap)

    def test_detail_keeps_public_attribution_and_no_install_or_deep_link(self):
        from tools import render_gallery
        place = next(item for item in self.manifest["places"] if item["title"] == "Event Horizon: Ring")
        rendered = render_gallery.place_page(place, self.manifest, "en")
        self.assertIn("NASA, ESA, CSA, and STScI", rendered)
        self.assertIn('href="https://creativecommons.org/licenses/by/4.0/"', rendered)
        self.assertIn("https://esawebb.org/images/weic2212a/", rendered)
        self.assertIn("Get Locus on the App Store", rendered)
        self.assertNotIn("locus://", rendered)
        self.assertNotIn("Download", rendered)

    def test_folded_series_use_first_owner_and_recent_mixed_order(self):
        from tools import render_gallery
        def place(identifier, title, kind, date):
            return {"id": identifier, "slug": identifier, "type": kind, "title": title,
                    "description": "", "image": {"url": "/image.jpg", "width": 4, "height": 2},
                    "access": "free", "addedAt": date, "searchTerms": [], "localizations": {}}
        places = [place("one", "First", "view", "2026-10-04T00:00:00Z"),
                  place("two", "Second", "view", "2026-10-03T00:00:00Z"),
                  place("three", "Third", "room", "2026-10-05T00:00:00Z"),
                  place("four", "Fourth", "room", "2026-10-02T00:00:00Z")]
        series = [{"id": "first", "title": "Alpha", "members": ["one", "two"], "localizations": {}},
                  {"id": "duplicate", "title": "Duplicate", "members": ["one", "two"], "localizations": {}},
                  {"id": "mixed", "title": "Mixed", "type": "view", "members": ["one", "three"], "localizations": {}},
                  {"id": "rooms", "title": "Rooms", "members": ["three", "four"], "localizations": {}}]
        groups = render_gallery.eligible_series(places, series)
        self.assertEqual([group["series"]["id"] for group in groups], ["first", "rooms"])
        order = render_gallery.collection_order(places, series)
        self.assertEqual([item.get("series", {}).get("id") or item["place"]["id"] for item in order],
                         ["rooms", "first"])
        rendered = render_gallery.gallery_page({"places": places, "series": series}, "en")
        self.assertEqual(rendered.count('data-gallery-series-card'), 2)
        self.assertIn('data-series-member="true"', rendered)
        self.assertIn('data-search="first alpha"', rendered)

    def test_series_card_prefers_curated_cover_members(self):
        from tools import render_gallery
        members = [
            {"id": "newest", "image": {"url": "/newest.jpg", "width": 4, "height": 2}},
            {"id": "cover", "image": {"url": "/cover.jpg", "width": 4, "height": 2}},
            {"id": "older", "image": {"url": "/older.jpg", "width": 4, "height": 2}},
            {"id": "last", "image": {"url": "/last.jpg", "width": 4, "height": 2}},
        ]
        self.assertEqual([member["id"] for member in render_gallery.card_cover_members(
            {"cover": ["cover", "older"]}, members)], ["cover", "older", "newest"])

    def test_localized_series_title_is_searchable_from_its_member_cards(self):
        from tools import render_gallery
        rendered = render_gallery.gallery_page(self.manifest, "de")
        self.assertIn('bei nacht', rendered.lower())
        # The App accepts every author-provided Series title in any UI locale.
        self.assertRegex(rendered, r'data-search="[^"]*after dark[^"]*bei nacht[^"]*"')

    def test_series_detail_keeps_members_in_newest_first_order(self):
        from tools import render_gallery
        first = {"id": "first", "slug": "first", "type": "view", "title": "First", "description": "",
                 "image": {"url": "/first.jpg", "width": 4, "height": 2}, "access": "free", "addedAt": "2026-10-01T00:00:00Z"}
        newest = {**first, "id": "newest", "slug": "newest", "title": "Newest", "image": {"url": "/newest.jpg", "width": 4, "height": 2}, "updatedAt": "2026-10-02T00:00:00Z"}
        rendered = render_gallery.series_page({"id": "test", "title": "Test", "members": ["first", "newest"]}, [first, newest], "en")
        self.assertLess(rendered.index("Newest"), rendered.index("First"))

    def test_recent_sort_normalizes_timestamp_offsets(self):
        from tools import render_gallery
        older = {"id": "older", "title": "Older", "addedAt": "2026-10-02T00:30:00+01:00"}
        newer = {"id": "newer", "title": "Newer", "addedAt": "2026-10-01T23:45:00Z"}
        self.assertEqual([item["id"] for item in render_gallery.newest_first([older, newer])], ["newer", "older"])

    def test_series_member_links_carry_only_their_series_context(self):
        from tools import render_gallery
        series = next(item for item in self.manifest["series"] if item["id"] == "mansions")
        rendered = render_gallery.series_page(series, self.manifest["places"], "zh-Hans")
        self.assertIn('?series=mansions', rendered)
        place = next(item for item in self.manifest["places"] if item["id"] in series["members"])
        detail = render_gallery.place_page(place, self.manifest, "zh-Hans")
        self.assertIn('data-gallery-return-options=', detail)
        self.assertIn('/zh-Hans/gallery/series/mansions/', detail)
        self.assertIn('返回豪宅系列', detail)

    def test_release_preview_copy_is_localized_and_does_not_claim_current_availability(self):
        from tools import render_gallery
        place = self.manifest["places"][0].copy()
        place["previewRelease"] = "1.4.4"
        for locale in render_gallery.LOCALES:
            rendered = render_gallery.place_page(place, self.manifest, locale)
            self.assertIn(render_gallery.RELEASE_PREVIEW_COPY[locale]["available"].format(version="1.4.4"), rendered)
            self.assertNotIn('class="gallery-cta"', rendered)
            self.assertIn('release-preview', rendered)

    def test_photo_gallery_prepends_localized_cover_without_mutating_native_captures(self):
        from tools import render_gallery
        place = next(item for item in self.manifest["places"] if item["title"] == "Event Horizon: Ring").copy()
        base = "https://media.enterlocus.net/gallery/"
        place["image"] = {"url": base + "cover.jpg", "width": 1200, "height": 800,
                          "sha256": "c" * 64, "captureKind": "visionos-simulator"}
        place["photos"] = [
            {"url": base + "capture-front.jpg", "width": 1000, "height": 800,
             "sha256": "a" * 64, "label": "front", "captureKind": "visionos-simulator"},
            {"url": base + "capture-left.jpg", "width": 1000, "height": 800,
             "sha256": "b" * 64, "label": "left", "captureKind": "visionos-simulator"},
        ]
        album = render_gallery.display_album(place, "en")
        self.assertEqual([photo["url"] for photo in album], [
            base + "cover.jpg", base + "capture-front.jpg", base + "capture-left.jpg"])
        self.assertEqual(album[0]["caption"], "Cover image")
        self.assertNotIn("captureKind", album[0])
        self.assertEqual(album[1]["captureKind"], "visionos-simulator")
        self.assertNotIn("caption", place["image"])
        self.assertNotIn("isCover", place["photos"][0])
        rendered = render_gallery.place_page(place, self.manifest, "en")
        self.assertIn('data-gallery-photos', rendered)
        self.assertIn('data-gallery-photo-caption>Cover image', rendered)
        self.assertIn(base + 'capture-front.jpg', rendered)
        self.assertIn('Rendered in Locus · Simulator', rendered)
        self.assertIn('data-gallery-photo-dialog', rendered)
        self.assertIn('data-template="Photo {current} of {total}"', rendered)
        self.assertIn('data-template="Open photo {current} of {total}"', rendered)
        card = render_gallery.place_card(place, "en")
        self.assertIn(place["image"]["url"], card)
        self.assertNotIn(base + 'capture-front.jpg', card)
        series_card = render_gallery.series_card({"id": "test", "title": "Test"}, [place], place["type"], "en")
        self.assertIn(place["image"]["url"], series_card)
        self.assertNotIn(base + 'capture-front.jpg', series_card)
        no_photos = place.copy()
        no_photos.pop("photos")
        self.assertEqual(len(render_gallery.display_album(no_photos, "en")), 1)
        self.assertIn('data-gallery-photos', render_gallery.place_page(no_photos, self.manifest, "en"))

    def test_display_album_deduplicates_cover_by_url_or_sha(self):
        from tools import render_gallery
        place = {"image": {"url": "/cover.jpg", "width": 4, "height": 2, "sha256": "a" * 64},
                 "photos": [
                     {"url": "/cover.jpg", "width": 4, "height": 2, "sha256": "different", "captureKind": "visionos-simulator"},
                     {"url": "/other.jpg", "width": 4, "height": 2, "sha256": "a" * 64, "captureKind": "visionos-simulator"},
                     {"url": "/native.jpg", "width": 4, "height": 2, "sha256": "b" * 64, "captureKind": "visionos-simulator"},
                 ]}
        album = render_gallery.display_album(place, "fr")
        self.assertEqual([photo["url"] for photo in album], ["/cover.jpg", "/native.jpg"])
        self.assertEqual(album[0]["caption"], "Image de couverture")
        self.assertEqual(album[1]["caption"], "Rendu dans Locus · Simulateur")

    def test_display_album_localizes_cover_and_native_captions_for_every_locale(self):
        from tools import render_gallery
        place = {"image": {"url": "/cover.jpg", "width": 4, "height": 2},
                 "photos": [{"url": "/native.jpg", "width": 4, "height": 2,
                             "captureKind": "visionos-simulator"}]}
        for locale in render_gallery.LOCALES:
            album = render_gallery.display_album(place, locale)
            self.assertEqual(album[0]["caption"], render_gallery.DISPLAY_ALBUM_COPY[locale]["cover"])
            self.assertEqual(album[1]["caption"], render_gallery.COPY[locale]["photos"])

    def test_build_writes_localized_scene_and_scene_series_pages_with_downloads(self):
        from tools import build_site, render_gallery
        scenes_manifest = json.loads((ROOT / "data" / "gallery-scenes.json").read_text())
        self.assertGreaterEqual(len(scenes_manifest["scenes"]), 40)
        self.assertGreaterEqual(len(scenes_manifest["series"]), 6)
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            shutil.copyfile(ROOT / "sitemap.xml", output / "sitemap.xml")
            catalogs = {locale: build_site.load_catalog(ROOT, locale) for locale in build_site.LOCALES}
            render_gallery.build(ROOT, output, catalogs, build_site._translate_document)
            first_scene = next(s for s in scenes_manifest["scenes"] if s.get("download"))
            first_series = next(sr for sr in scenes_manifest["series"] if first_scene["id"] in sr["members"])
            lead_series = scenes_manifest["series"][0]
            lead_scene_by_id = {s["id"]: s for s in scenes_manifest["scenes"]}
            lead_member = lead_scene_by_id[lead_series["members"][0]]
            for locale in build_site.LOCALES:
                prefix = output if locale == "en" else output / locale
                gallery = (prefix / "gallery" / "index.html").read_text()
                self.assertIn('data-gallery-mode', gallery)
                self.assertIn('data-value="scene"', gallery)
                self.assertIn(render_gallery.SCENE_COPY[locale]["scenes"], gallery)
                scene_html = (prefix / "gallery" / "scene" / first_scene["slug"] / "index.html").read_text()
                self.assertIn(first_scene["download"]["url"], scene_html)
                self.assertIn(render_gallery.SCENE_COPY[locale]["download_label"], scene_html)
                series_html = (prefix / "gallery" / "scene-series" / first_series["id"] / "index.html").read_text()
                self.assertIn(first_scene["slug"], series_html)
                lead_series_html = (prefix / "gallery" / "scene-series" / lead_series["id"] / "index.html").read_text()
                self.assertIn(lead_member["slug"], lead_series_html)
                lead_scene_html = (prefix / "gallery" / "scene" / lead_member["slug"] / "index.html").read_text()
                expected_lead_title = lead_member["title"] if locale == "en" else lead_member["localizations"][locale]["title"]
                self.assertIn(expected_lead_title, lead_scene_html)
            sitemap = (output / "sitemap.xml").read_text()
            self.assertIn(f'https://enterlocus.com/gallery/scene/{first_scene["slug"]}/', sitemap)
            self.assertIn(f'https://enterlocus.com/zh-Hans/gallery/scene/{first_scene["slug"]}/', sitemap)
            self.assertIn(f'https://enterlocus.com/gallery/scene-series/{first_series["id"]}/', sitemap)
            self.assertIn(f'https://enterlocus.com/gallery/scene-series/{lead_series["id"]}/', sitemap)

    def test_gallery_scenes_include_200_free_christmas_updates_and_exclude_blind_box_surprises(self):
        from tools import external_assets, render_gallery
        scenes_manifest = json.loads((ROOT / "data" / "gallery-scenes.json").read_text())
        by_id = {s["id"]: s for s in scenes_manifest["scenes"]}
        series_by_id = {sr["id"]: sr for sr in scenes_manifest["series"]}

        # 2.0.0 Free Scene addition: Christmas Snowfall + Holiday & New Year series
        snowfall = by_id["official.christmas-snowy-valley-snowfall"]
        self.assertEqual(snowfall["access"], "free")
        self.assertEqual(snowfall["download"]["minimumAppVersion"], "2.0.0")
        self.assertEqual(len(series_by_id["seasonal-christmas"]["members"]), 8)
        self.assertIn("official.christmas-snowy-valley-snowfall", series_by_id["seasonal-christmas"]["members"])
        self.assertIn("official.christmas-snowy-valley-fireworks", series_by_id["seasonal-christmas"]["members"])
        self.assertIn("official.holiday-lights-christmas-cabin", series_by_id["seasonal-christmas"]["members"])
        self.assertEqual(scenes_manifest["series"][0]["id"], "seasonal-holiday")
        self.assertEqual(len(series_by_id["seasonal-holiday"]["members"]), 12)
        self.assertEqual(series_by_id["seasonal-holiday"]["members"][0], "official.holiday-lights-cascade-house")
        self.assertIn("official.cloud-palace-whale-dragon", series_by_id["seasonal-holiday"]["members"])

        # 2.0.0 / 2.0.1 Free Scene refreshes
        aurora = by_id["official.christmas-snowy-valley-aurora"]
        self.assertEqual(aurora["seatID"], "seat.window-desk")
        self.assertEqual(aurora["download"]["contentVersion"], "1.0.1")
        sunrise = by_id["official.christmas-snowy-valley-sunrise"]
        self.assertEqual(sunrise["download"]["contentVersion"], "1.0.1")

        # 2.0.1 Eclipses series and 6 Eclipse Scenes + Christmas Fireworks
        self.assertIn("eclipses", series_by_id)
        self.assertEqual(len(series_by_id["eclipses"]["members"]), 6)
        for eclipse_id in series_by_id["eclipses"]["members"]:
            sc = by_id[eclipse_id]
            self.assertEqual(sc["download"]["minimumAppVersion"], "2.0.1")
        fireworks = by_id["official.christmas-snowy-valley-fireworks"]
        self.assertEqual(fireworks["access"], "free")
        self.assertEqual(fireworks["download"]["minimumAppVersion"], "2.0.1")

        # 2.0.2 Beneath the Waves series and the free train Scene, right after the seasonal series
        self.assertEqual([sr["id"] for sr in scenes_manifest["series"]][2], "beneath-the-waves")
        self.assertEqual(len(series_by_id["beneath-the-waves"]["members"]), 3)
        for scene_id in ["official.ocean-line", *series_by_id["beneath-the-waves"]["members"]]:
            self.assertEqual(by_id[scene_id]["download"]["minimumAppVersion"], "2.0.2")
        self.assertEqual(by_id["official.ocean-line"]["access"], "free")
        self.assertEqual([s["id"] for s in scenes_manifest["scenes"]].index("official.ocean-line"), 20)

        # Every Scene thumbnail is registered in external-assets.json with matching SHA-256
        assets = external_assets.load_manifest()
        by_url = {asset["url"]: asset for asset in assets.values()}
        for scene in scenes_manifest["scenes"]:
            img = scene["image"]
            self.assertTrue(img["url"].startswith("https://media.enterlocus.net/gallery/scene-"))
            self.assertEqual(img["sha256"], by_url[img["url"]]["sha256"])

        # Strictly exclude blind-box-only surprises from the public Gallery
        blind_box_only_ids = {
            "official.rainy-crescent-bay", "official.snowfall-onsen", "official.event-horizon-shore",
            "official.jupiter-night-lake", "official.tea-deck-fireworks", "official.lakeside-camp-finale",
            "official.jade-ring-grand-show", "official.hanabi-night-lake",
            "official.event-horizon-bay", "official.jupiter-bay", "official.neptune-bay",
            "official.campsite-canyon-grand-finale", "official.villa-bay-starmine",
            "official.alpine-ridge-closeup-fireworks", "official.red-rock-clouds-below-fireworks",
            "official.metropolis-clouds-below-fireworks", "official.atrium-secret-roof-garden",
            "official.cascade-secret-roof-garden", "official.holiday-lights-lakeside-cabin",
            "official.holiday-lights-starlight-campsite", "official.holiday-lights-tidal-veranda",
        }
        self.assertEqual(set(by_id) & blind_box_only_ids, set())
        self.assertFalse(any(s.get("browseVisibility") == "blindBoxOnly" for s in scenes_manifest["scenes"]))

        # Rendered snowfall & eclipse detail pages advertise the live App version
        places_by_id = {place["id"]: place for place in self.manifest["places"]}
        snowfall_html = render_gallery.scene_page(snowfall, places_by_id, scenes_manifest, "en", self.manifest["appVersion"])
        self.assertIn("Available in Locus 2.0.2.", snowfall_html)
        self.assertIn("Locus\u00a02.0.0 or later", snowfall_html)
        eclipse_html = render_gallery.scene_page(by_id["official.eclipse-at-sea"], places_by_id, scenes_manifest, "en", self.manifest["appVersion"])
        self.assertIn("Available in Locus 2.0.2.", eclipse_html)
        self.assertIn("Locus\u00a02.0.1 or later", eclipse_html)

        # Gallery index marks Scene Series members so they fold into their Series cards by default
        index_html = render_gallery.gallery_page(self.manifest, "en", scenes_manifest=scenes_manifest)
        claimed = {mid for sr in scenes_manifest["series"] for mid in sr["members"]}
        self.assertEqual(index_html.count('data-gallery-scene-card data-series-member="true"'), len(claimed))
        self.assertEqual(index_html.count('data-gallery-scene-card data-access='), len(scenes_manifest["scenes"]) - len(claimed))

    def test_web_places_manifest_and_try_in_browser_ctas(self):
        from tools import render_gallery
        web_places = render_gallery.load_web_places(ROOT / "data" / "web-places.json")
        places_by_id = {p["id"]: p for p in self.manifest["places"]}
        scenes_manifest = json.loads((ROOT / "data" / "gallery-scenes.json").read_text())
        scenes_by_slug = {s["slug"]: s for s in scenes_manifest["scenes"]}

        self.assertEqual(len(web_places["places"]), 41)
        self.assertEqual(len(web_places["scenes"]), 13)
        for place_id, query in web_places["places"].items():
            self.assertIn(place_id, places_by_id, f"Unknown web place {place_id}")
            self.assertEqual(places_by_id[place_id]["access"], "free", f"Non-free web place {place_id}")
            self.assertTrue(query.startswith("?"))
        for slug, query in web_places["scenes"].items():
            self.assertIn(slug, scenes_by_slug, f"Unknown web scene {slug}")
            self.assertEqual(scenes_by_slug[slug]["access"], "free", f"Non-free web scene {slug}")
            self.assertTrue(query.startswith("?"))

        # Eligible Place gets Try in browser CTA in every locale; Supporter Place does not
        ocean_car = places_by_id["space.ocean-line-car"]
        supporter_place = next(p for p in self.manifest["places"] if p["access"] == "supporter")
        for locale in render_gallery.LOCALES:
            rendered = render_gallery.place_page(ocean_car, self.manifest, locale, web_places=web_places)
            self.assertIn('class="gallery-web-cta"', rendered)
            self.assertIn('href="https://web.enterlocus.com/?scene=ocean-line"', rendered)
            self.assertIn(render_gallery.COPY[locale]["try_web"], rendered)
            supporter_html = render_gallery.place_page(supporter_place, self.manifest, locale, web_places=web_places)
            self.assertNotIn('class="gallery-web-cta"', supporter_html)

        # Preview release Place suppresses Try in browser CTA
        preview_car = {**ocean_car, "previewRelease": "2.1.0"}
        self.assertNotIn('class="gallery-web-cta"', render_gallery.place_page(preview_car, self.manifest, "en", web_places=web_places))

        # Eligible Scene gets Try in browser CTA; drone-only Scene does not
        ocean_scene = scenes_by_slug["ocean-line"]
        drone_scene = scenes_by_slug["cloud-palace-whale-dragon"]
        ocean_scene_html = render_gallery.scene_page(ocean_scene, places_by_id, scenes_manifest, "en", web_places=web_places)
        self.assertIn('class="gallery-web-cta"', ocean_scene_html)
        self.assertIn('href="https://web.enterlocus.com/?scene=ocean-line"', ocean_scene_html)
        drone_scene_html = render_gallery.scene_page(drone_scene, places_by_id, scenes_manifest, "en", web_places=web_places)
        self.assertNotIn('class="gallery-web-cta"', drone_scene_html)

        # Gallery index exposes In browser filter and exact data-web counts
        index_html = render_gallery.gallery_page(self.manifest, "en", scenes_manifest=scenes_manifest, web_places=web_places)
        self.assertIn('data-gallery-filter="web"', index_html)
        self.assertEqual(index_html.count('data-web="true"'), 41 + 13)
