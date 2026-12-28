import struct
import io
import hashlib
import html.parser
import json
import pathlib
import posixpath
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import urllib.parse
import zipfile
import zlib


ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import localization
import external_assets
COMMUNITY_URL = "https://www.reddit.com/r/EnterLocus/"
DISCUSSIONS_URL = "https://github.com/EnterLocus/locus-support/discussions"
BUG_URL = "https://github.com/EnterLocus/locus-support/issues/new?template=bug.yml"
IDEAS_URL = (
    "https://github.com/EnterLocus/locus-support/discussions/new"
    "?category=ideas-requests"
)
APP_STORE_URL = "https://apps.apple.com/app/id6802168265"
# See assets/README.md "Locus 1.1.3 launch media" for provenance.
PROMO_1_1_3_MP4_SHA256 = "df39fede8e8c44ac18050df033e88908b88c22d1badbcda912aa7c730e58e9cb"
PROMO_1_1_3_POSTER_SHA256 = "4131719643adafa062d50174d6ba88247b739e14a2fdfbb14e984f4de6413794"
# The Locus 1.4 film on the EnterLocus YouTube channel.
LOCUS_1_4_FILM_ID = "ZSZR2hGGOCk"
LOCUS_1_4_POSTER_SHA256 = "f17d08e362e8ba7c54e875f22f6f63549da7d3a7e16855047633dd73c1d67faa"


def external_fixture(path):
    return external_assets.hydrate(path)


class PageParser(html.parser.HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []
        self.images = []
        self.videos = []
        self.sources = []
        self.tracks = []
        self.h1_count = 0
        self.title_depth = 0
        self.title = ""
        self.lang = None
        self.has_viewport = False
        self.has_skip_link = False
        self.meta = {}
        self.head_links = []

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if tag == "html":
            self.lang = values.get("lang")
        elif tag == "a":
            href = values.get("href")
            if href:
                self.links.append(href)
            if values.get("class") == "skip-link" and href == "#main":
                self.has_skip_link = True
        elif tag == "img":
            self.images.append(values)
        elif tag == "video":
            self.videos.append(values)
        elif tag == "source":
            self.sources.append(values)
        elif tag == "track":
            self.tracks.append(values)
        elif tag == "h1":
            self.h1_count += 1
        elif tag == "title":
            self.title_depth += 1
        elif tag == "meta":
            if values.get("name") == "viewport":
                self.has_viewport = True
            key = values.get("property") or values.get("name")
            if key:
                self.meta[key] = values.get("content", "")
        elif tag == "link":
            self.head_links.append(values)

    def handle_endtag(self, tag):
        if tag == "title":
            self.title_depth -= 1

    def handle_data(self, data):
        if self.title_depth:
            self.title += data


def html_files():
    # ".claude" holds agent worktrees: copies of this repository that are not
    # part of the published site and whose pages fail these checks while they
    # are still being written.
    return sorted(path for path in ROOT.glob("**/*.html")
                  if not any(part in {"node_modules", ".site", ".scratch", ".claude",
                                      "test-results", "playwright-report"}
                             for part in path.relative_to(ROOT).parts))


PRIMARY_NAV_RE = re.compile(
    r'<nav aria-label="Primary navigation">(.*?)</nav>', re.DOTALL)
FOOTER_NAV_RE = re.compile(
    r'<nav aria-label="Footer navigation">(.*?)</nav>', re.DOTALL)
NAV_LINK_RE = re.compile(r'<a\s+([^>]*?)>([^<]*)</a>')

WHATS_NEW_LABEL = "What’s New"

# Every internal nav destination, keyed by its link text, resolved against
# the linking page's own directory.
NAV_TARGETS = {
    WHATS_NEW_LABEL: "whats-new",
    "Gallery": "gallery",
    "Tutorials": "tutorials",
    "FAQ": "faq",
    "Support": "support",
    "Privacy": "privacy",
}

EXPECTED_PRIMARY_NAV_LABELS = [WHATS_NEW_LABEL, "Gallery", "Tutorials", "FAQ", "Support", "Community"]
EXPECTED_FOOTER_NAV_LABELS = [
    WHATS_NEW_LABEL, "Gallery", "Tutorials", "FAQ", "Support", "Privacy", "Community", "Report a Bug",
]


def parse_nav_links(nav_html):
    links = []
    for attrs, text in NAV_LINK_RE.findall(nav_html):
        href_match = re.search(r'href="([^"]*)"', attrs)
        links.append({
            "text": text,
            "href": href_match.group(1) if href_match else None,
            "current": 'aria-current="page"' in attrs,
        })
    return links


def resolve_nav_href(page_rel_dir, href):
    # page_rel_dir is the page's own directory, relative to ROOT, as a POSIX
    # string ("" for the site root). Mirrors how a browser would resolve the
    # relative href against the page's own URL.
    base = page_rel_dir if page_rel_dir not in ("", ".") else "."
    return posixpath.normpath(posixpath.join(base, href))


def solid_png(width, height=1):
    def chunk(kind, value):
        return struct.pack(">I", len(value)) + kind + value + struct.pack(
            ">I", zlib.crc32(kind + value))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress((b"\0" + b"\x80" * (width * 3)) * height))
            + chunk(b"IEND", b""))


class PublicSiteTests(unittest.TestCase):
    def test_view_zip_does_not_inherit_the_direct_image_4k_minimum(self):
        with tempfile.TemporaryDirectory() as directory:
            archive = pathlib.Path(directory) / "small-view.zip"
            with zipfile.ZipFile(external_fixture("examples/demo-room.zip")) as source:
                provenance = source.read("provenance.json")
            with zipfile.ZipFile(archive, "w") as output:
                output.writestr("view.json", json.dumps({"formatVersion": 1,
                    "displayName": "Small View", "panorama": {
                        "projection": "equirectangular", "width": 2048, "height": 1024}}))
                output.writestr("provenance.json", provenance)
                output.writestr("panorama.jpg", solid_png(2048, 1024))
                output.writestr("thumbnail.jpg", solid_png(256, 128))
            result = subprocess.run([sys.executable, str(ROOT / "tools/validate_locus_asset.py"),
                                     str(archive)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_sound_sidecar_is_documented_and_validated(self):
        reference = (ROOT / "reference" / "locus-asset-format.md").read_text()
        for term in [
            "sound.json",
            "backgroundPriority",
            "avoidImmediateRepeat",
            "intervalSeconds",
            "azimuthCenterDegrees",
            "positionMeters",
            "128 MiB",
        ]:
            self.assertIn(term, reference)

        with zipfile.ZipFile(external_fixture("examples/demo-room.zip")) as source:
            provenance = source.read("provenance.json")

        def build(path, sound, audio=("waterfall.m4a",)):
            with zipfile.ZipFile(path, "w") as output:
                output.writestr("view.json", json.dumps({
                    "formatVersion": 1, "displayName": "Sound View",
                    "panorama": {"projection": "equirectangular",
                                 "width": 2048, "height": 1024}}))
                output.writestr("provenance.json", provenance)
                output.writestr("panorama.jpg", solid_png(2048, 1024))
                output.writestr("thumbnail.jpg", solid_png(256, 128))
                if sound is not None:
                    output.writestr("sound.json", json.dumps(sound))
                for name in audio:
                    output.writestr(name, b"\x00" * 2048)

        def validate(path):
            return subprocess.run(
                [sys.executable, str(ROOT / "tools/validate_locus_asset.py"),
                 str(path)], capture_output=True, text=True)

        sound = {"version": 2, "backgroundPriority": 20, "sources": [{
            "id": "falls", "title": "Waterfall", "clips": ["waterfall.m4a"],
            "role": "background", "gain": 0.5,
            "placement": {"type": "point", "frame": "view", "rolloff": 0.2,
                          "point": {"azimuthDegrees": 25,
                                    "elevationDegrees": 10,
                                    "distanceMeters": 15}},
            "playback": {"type": "loop", "fadeInSeconds": 1}}]}

        with tempfile.TemporaryDirectory() as directory:
            directory = pathlib.Path(directory)
            build(directory / "valid.zip", sound)
            result = validate(directory / "valid.zip")
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

            # A View may not position sound in Room coordinates.
            wrong_frame = json.loads(json.dumps(sound))
            wrong_frame["sources"][0]["placement"]["frame"] = "room"
            wrong_frame["sources"][0]["placement"]["point"] = {
                "positionMeters": [1, 2, -3]}
            build(directory / "frame.zip", wrong_frame)
            result = validate(directory / "frame.zip")
            self.assertEqual(result.returncode, 2)
            self.assertIn("invalid sound frame", result.stderr)

            # Audio never travels alone, in either direction.
            build(directory / "stray.zip", sound,
                  audio=("waterfall.m4a", "unused.wav"))
            result = validate(directory / "stray.zip")
            self.assertEqual(result.returncode, 2)
            self.assertIn("sound.json must reference every audio file", result.stderr)

            build(directory / "orphan.zip", None)
            result = validate(directory / "orphan.zip")
            self.assertEqual(result.returncode, 2)
            self.assertIn("audio assets require sound.json", result.stderr)

    def test_every_page_links_to_the_public_community(self):
        for path in html_files():
            parser = PageParser()
            parser.feed(path.read_text())
            with self.subTest(path=path.relative_to(ROOT)):
                self.assertIn(COMMUNITY_URL, parser.links)

        home = (ROOT / "index.html").read_text()
        self.assertGreaterEqual(home.count(COMMUNITY_URL), 2)

        readme = " ".join((ROOT / "README.md").read_text().split())
        self.assertIn(COMMUNITY_URL, readme)
        self.assertIn(DISCUSSIONS_URL, readme)
        self.assertIn("Share creations, ask questions", readme)

    def test_primary_nav_is_unified_across_pages(self):
        # Every page's header nav must carry the same six destinations, in
        # the same order, with internal hrefs that actually resolve to their
        # target section from that page's own directory. What's New must be
        # marked current on (and only on) pages under whats-new/.
        for path in html_files():
            rel = path.relative_to(ROOT)
            rel_dir = rel.parent.as_posix()
            under_whats_new = "whats-new" in rel.parts[:-1]
            under_gallery = rel.parts[:-1] == ("gallery",)
            text = path.read_text()

            with self.subTest(page=str(rel)):
                match = PRIMARY_NAV_RE.search(text)
                self.assertIsNotNone(match, "missing primary navigation")
                links = parse_nav_links(match.group(1))
                self.assertEqual(
                    [link["text"] for link in links], EXPECTED_PRIMARY_NAV_LABELS)

                for link in links:
                    target = NAV_TARGETS.get(link["text"])
                    if target is not None:
                        self.assertEqual(
                            resolve_nav_href(rel_dir, link["href"]), target,
                            f'{link["text"]} href {link["href"]!r} does not resolve '
                            f'to {target}/ from {rel_dir or "."}')
                    elif link["text"] == "Community":
                        self.assertEqual(link["href"], COMMUNITY_URL)

                    if link["text"] == WHATS_NEW_LABEL:
                        self.assertEqual(link["current"], under_whats_new)
                    if link["text"] == "Gallery":
                        self.assertEqual(link["current"], under_gallery)

    def test_footer_nav_is_unified_across_pages(self):
        # Every page's footer nav must carry the same eight destinations, in
        # the same order, with internal hrefs that resolve correctly and the
        # same external Community/Report a Bug URLs everywhere.
        for path in html_files():
            rel = path.relative_to(ROOT)
            rel_dir = rel.parent.as_posix()
            text = path.read_text()

            with self.subTest(page=str(rel)):
                match = FOOTER_NAV_RE.search(text)
                self.assertIsNotNone(match, "missing footer navigation")
                links = parse_nav_links(match.group(1))
                self.assertEqual(
                    [link["text"] for link in links], EXPECTED_FOOTER_NAV_LABELS)

                for link in links:
                    target = NAV_TARGETS.get(link["text"])
                    if target is not None:
                        self.assertEqual(
                            resolve_nav_href(rel_dir, link["href"]), target,
                            f'{link["text"]} href {link["href"]!r} does not resolve '
                            f'to {target}/ from {rel_dir or "."}')
                    elif link["text"] == "Community":
                        self.assertEqual(link["href"], COMMUNITY_URL)
                    elif link["text"] == "Report a Bug":
                        self.assertEqual(link["href"], BUG_URL)

    def test_bugs_and_community_requests_use_distinct_routes(self):
        support = (ROOT / "support" / "index.html").read_text()
        for required in [BUG_URL, IDEAS_URL, COMMUNITY_URL]:
            self.assertIn(required, support)
        self.assertNotIn("discussions/new?category=help", support)
        for obsolete in ["template=feature.yml", "template=wishlist.yml"]:
            self.assertNotIn(obsolete, support)

        self.assertTrue((ROOT / ".github" / "ISSUE_TEMPLATE" / "bug.yml").is_file())
        self.assertFalse((ROOT / ".github" / "ISSUE_TEMPLATE" / "feature.yml").exists())
        self.assertFalse((ROOT / ".github" / "ISSUE_TEMPLATE" / "wishlist.yml").exists())
        issue_config = (
            ROOT / ".github" / "ISSUE_TEMPLATE" / "config.yml"
        ).read_text()
        self.assertIn(IDEAS_URL, issue_config)
        self.assertIn(COMMUNITY_URL, issue_config)

        for path in html_files():
            parser = PageParser()
            parser.feed(path.read_text())
            with self.subTest(path=path.relative_to(ROOT)):
                self.assertNotIn(
                    "https://github.com/EnterLocus/locus-support/issues/new/choose",
                    parser.links,
                )
                self.assertIn(BUG_URL, parser.links)

    def test_every_page_has_accessibility_and_social_metadata(self):
        self.assertGreaterEqual(len(html_files()), 7)
        for path in html_files():
            parser = PageParser()
            parser.feed(path.read_text())
            with self.subTest(path=path.relative_to(ROOT)):
                self.assertEqual(parser.lang, "en")
                self.assertTrue(parser.has_viewport)
                self.assertTrue(parser.has_skip_link)
                self.assertEqual(parser.h1_count, 1)
                self.assertTrue(parser.title.strip())
                self.assertTrue(parser.meta.get("description"))
                self.assertTrue(parser.meta.get("og:title"))
                self.assertTrue(parser.meta.get("og:description"))
                self.assertEqual(parser.meta.get("og:type"), "website")
                relative = path.relative_to(ROOT)
                route = "/" if relative == pathlib.Path("index.html") else (
                    f"/{relative.parent.as_posix()}/"
                )
                canonical = f"https://enterlocus.com{route}"
                self.assertEqual(parser.meta.get("og:url"), canonical)
                relations = {
                    link.get("rel"): link.get("href")
                    for link in parser.head_links
                }
                self.assertEqual(relations.get("canonical"), canonical)
                self.assertIn("icon", relations)
                self.assertIn("apple-touch-icon", relations)
                for image in parser.images:
                    self.assertIn("alt", image)

    def test_header_brand_uses_the_production_app_icon(self):
        stylesheet = (ROOT / "assets" / "site.css").read_text()
        self.assertIn('url("./app-icon.png")', stylesheet)
        self.assertNotIn(".brand-mark::before", stylesheet)
        self.assertTrue((ROOT / "assets" / "app-icon.png").is_file())

        for path in html_files():
            with self.subTest(path=path.relative_to(ROOT)):
                page = path.read_text()
                self.assertIn('class="brand"', page)
                self.assertIn('aria-label="Locus home"', page)

    def test_local_links_resolve_inside_the_published_tree(self):
        gallery = json.loads((ROOT / 'data/gallery.json').read_text())
        generated = {(ROOT / 'gallery/place' / item['slug'] / 'index.html').resolve()
                     for item in gallery['places']}
        generated.update((ROOT / 'gallery/series' / item['id'] / 'index.html').resolve()
                         for item in gallery.get('series', []))
        scenes = json.loads((ROOT / 'data/gallery-scenes.json').read_text())
        generated.update((ROOT / 'gallery/scene' / item['slug'] / 'index.html').resolve()
                         for item in scenes['scenes'])
        for path in html_files():
            parser = PageParser()
            parser.feed(path.read_text())
            for href in parser.links:
                parsed = urllib.parse.urlsplit(href)
                if parsed.scheme or href.startswith("#"):
                    continue
                target = (path.parent / urllib.parse.unquote(parsed.path)).resolve()
                if parsed.path.endswith("/") or target.is_dir():
                    target = target / "index.html"
                with self.subTest(page=path.relative_to(ROOT), href=href):
                    self.assertTrue(target.is_relative_to(ROOT.resolve()))
                    self.assertTrue(target.is_file() or target in generated, target)

    def test_private_app_source_boundary_remains_explicit(self):
        self.assertFalse((ROOT / "LICENSE").exists())
        readme = (ROOT / "README.md").read_text()
        package_page = (ROOT / "package-format" / "index.html").read_text()
        self.assertIn("private repository", readme)
        self.assertIn("does **not** publish or license the app", readme)
        self.assertIn("does not publish the private Locus app source", package_page)

        license_map = " ".join((ROOT / "LICENSE.md").read_text().split())
        for scoped_path in [
            ".agents/skills/build-original-locus-room/**",
            "tools/**",
            "schemas/**",
        ]:
            self.assertIn(scoped_path, license_map)
        for reserved in [
            "website's text and media", "Locus application source",
            "names, logos, app icons",
        ]:
            self.assertIn(reserved, license_map)
        apache = (ROOT / "LICENSES" / "Apache-2.0.txt").read_text()
        self.assertIn("Apache License", apache)
        self.assertIn("Version 2.0, January 2004", apache)
        self.assertIn("END OF TERMS AND CONDITIONS", apache)

    def test_homepage_states_download_and_free_core_boundary(self):
        homepage = (ROOT / "index.html").read_text()
        self.assertIn("Available now for Apple Vision Pro.", homepage)
        self.assertIn("Core features are free to use", homepage)
        self.assertIn("with optional in-app purchases.", homepage)
        self.assertNotIn("not yet available", homepage)
        self.assertNotIn("not currently available for purchase", homepage)

    def test_tutorial_hub_covers_the_core_learning_paths(self):
        hub = (ROOT / "tutorials" / "index.html").read_text()
        sitemap = (ROOT / "sitemap.xml").read_text()
        tutorials = {
            "first-place": [
                "Choose a View and Room", "Virtual Space", "Room Portal",
                "Know the Locus bar", "Open Browser", "Why did the virtual desk turn transparent?",
                "Core Virtual Space controls", "Windows &amp; Crown", "Hide desk",
                "Customize Bar", "Add Seat", "Help &amp; About",
                "Return to Places from Browser",
                "Customize your Place",
            ],
            "online-views": ["Apply Preview", "Save as View…", "4,096 × 2,048"],
            "recline": ["Viewing position", "Recline angle", "Reset to upright"],
            "experimental-mac-virtual-display": ["Open Mac Virtual Display first", "Allow Mac Virtual Display", "Windows &amp; Crown"],
            "experimental-real-objects": ["Object Capture", "KIRI Engine", "non-affiliate recommendation", "Create ML", "Import a Real Object", "iCloud Drive", "Reveal Real Objects", "Windows &amp; Crown", "tools/real-objects"],
            "tune-your-place": [
                "Customize your Place", "Quick Controls", "Light &amp; Picture",
                "Sky brightness", "Ambient light", "Turn view",
                "Snowbound Forest Paths", "Add Sunlight", "Turn view +35°",
                "Hide desk", "Customize the Seat", "Move Seat", "Add Seat",
                "Save for This View…", "Save for This Room…", "Organize Places", "Edit View",
            ],
            "make-a-view": ["Import a View", "View ZIP", "initialYawDegrees"],
            "make-a-black-hole-view": [
                "Locus 1.3.4 or later", "Import a View", "Edit View", "Sky Drift", "Disc Flow Speed",
                "Disc Brightness", "Doppler Beaming", "Turbulence Detail", "Disc Glow", "Flares",
                "tools/black_hole", "NASA, ESA, CSA, and STScI", "aiGenerated", "Reduce Motion",
            ],
            "hilltop-villa": [
                "Prompt for your agent", "summarized from our real conversations",
                "Turn these two reference images into a metric floor plan", "33 seats in 9 groups",
                "13.2 × 8.2 m", "visionOS Simulator", "ChatGPT subscription",
                "no Tripo, Meshy, Hunyuan3D or Trellis", "If you’re curious",
            ],
            "train-across-the-sea": [
                "The full prompt", "This prompt is ZZ Dream’s, not mine", "riWt_04CfEA",
                "# The Ocean Terminus", "../locus-studio/#setup", "../gallery/place/ocean-line-car/",
            ],
            "make-a-room": ["1. Generate a concept image", "2. Plan the floor and seats", "3. Build and check the Room", "4. Save the Room", "5. Import the Room", "6. Refine and import again", "Apple Vision Pro"],
            "add-a-tv": ["How Room TVs work", "TV_Screen_Living", "1.4.9", "Play on TV", "Open in Window", "tools/check_room.py"],
            "sakura-coast": ["Sakura Express", "Sakura Coast", "Technical preview", "Agent tutorial"],
            "underwater": ["Underwater Views", "Sunlit Reef Deck", "Technical preview", "Agent tutorial", "flexibleMotion", "underwaterInterior"],
            "make-a-day-night-view": ["environment.sunPath", "daySky", "panoramaGrade", "panoramaBlend", "gpuTextures", "astc-6x6-srgb", "sunFreeSky"],
            "tropical-shallow-bay": ["Tropical Shallow Bay", "sky.mask", "disc.skyMask", "locus.view.water.day-night.v1", "1.5.1", "sun-sky-mask.png", "Prompt for your agent"],
            "github-pages-skyboxes": ["GitHub Pages", "image itself", "Save as View…"],
            "personal-catalog": [
                "locus.external.v1",
                "tools/locus_catalog.py",
                "Settings → Catalogs → Add Catalog",
                "--export",
                "scenes.json",
                "listings.json",
                "settings-catalogs-v202.jpg",
                "places-catalog-filter-v202.jpg",
                "Filter by catalog in Places",
                "Include in All Sources",
                "../reference/personal-catalog/",
            ],
        }

        for slug, required_phrases in tutorials.items():
            with self.subTest(slug=slug):
                page = ROOT / slug / "index.html"
                self.assertTrue(page.is_file())
                self.assertIn(f'href="../{slug}/"', hub)
                self.assertIn(f"https://enterlocus.com/{slug}/", sitemap)
                text = page.read_text()
                for phrase in required_phrases:
                    self.assertIn(phrase, text)

        for existing_guide in [
            "create-your-own-place",
            "build-a-room",
            "package-format",
            "asset-rights",
            "experimental-room-animations",
        ]:
            self.assertIn(f'href="../{existing_guide}/"', hub)

        self.assertGreater(
            hub.index('href="../recline/"'),
            hub.index('id="make-heading"'),
            "the lying-down guide is a special setup, not part of the primary start path",
        )

        github_pages = (ROOT / "github-pages-skyboxes" / "index.html").read_text()
        for required in ["25 MiB", "100 MiB", "Git LFS does not work", "public"]:
            self.assertIn(required, github_pages)
        faq = (ROOT / "faq" / "index.html").read_text()
        self.assertIn('href="../recline/"', faq)
        self.assertIn('href="../github-pages-skyboxes/"', faq)
        self.assertIn('href="../personal-catalog/"', faq)
        self.assertIn('href="../make-a-view/"', faq)
        self.assertIn('href="../make-a-room/"', faq)
        self.assertNotIn("A new button will appear", faq)
        self.assertNotIn("Turning off Viewing position", faq)

    def test_black_hole_tutorial_and_tools_are_public_safe(self):
        tools = ROOT / "tools" / "black_hole"
        for name in ["README.md", "compose_sky.py", "bake_view.py", "pack_view.py", "validate_view.py",
                     "outpaint_fal.py", "black_hole_lens.py", "black_hole_profile.py", "imaging.py",
                     "view-black-hole-v1.schema.json", "recipes/ring.view.json",
                     "tests/test_lens.py", "tests/test_view_tools.py"]:
            self.assertTrue((tools / name).is_file(), name)
        for path in sorted(tools.rglob("*.py")):
            with self.subTest(path=path.relative_to(ROOT)):
                head = path.read_text().splitlines()[:4]
                self.assertIn("# SPDX-License-Identifier: Apache-2.0", head)
        page = (ROOT / "make-a-black-hole-view" / "index.html").read_text()
        sources = [page] + [path.read_text() for path in sorted(tools.rglob("*"))
                            if path.is_file() and path.suffix in {".py", ".md", ".json"}]
        for text in sources:
            for private in ["#1406", "Dropbox", "TestFlight", "Dev Library", "pack_locusplace",
                            "validate_locusplace", "package-spec-v2", "FAL_API_KEY"]:
                self.assertNotIn(private, text)
        outpaint = (tools / "outpaint_fal.py").read_text()
        self.assertIn('os.environ.get("FAL_KEY")', outpaint)
        self.assertIn("--confirm-paid", outpaint)
        for required in ["optional and paid", "aiGenerated", "aiProvider", "--confirm-paid"]:
            self.assertIn(required, page)
        self.assertIn("Needs Locus 1.4 or later", page)
        self.assertIn("Locus 1.4 or later from the App Store", page)
        self.assertIn("1.3.4, which remains the package compatibility minimum", page)
        self.assertIn('href="../make-a-black-hole-view/"', (ROOT / "tutorials" / "index.html").read_text())

    def test_hilltop_villa_case_study_is_public_safe(self):
        page = (ROOT / "hilltop-villa" / "index.html").read_text()
        parsed = PageParser()
        parsed.feed(page)
        for private in ["Dropbox", "TestFlight", "Dev Library", "#16", "#17", "claude/", "codex/",
                        "model-preview", "Enes", "DEBUG", "ElevenLabs", "Villa Afternoon", "layout.py"]:
            self.assertNotIn(private, page)
        main = page[page.index("<main"):page.index("</main>")]
        self.assertIsNone(re.search(r"#\d", main), "no issue or PR numbers")
        # Prompts are summaries shown in every language, never kept as untranslated originals.
        self.assertNotIn("data-locus-original", page)
        self.assertGreaterEqual(page.count('<strong class="prompt-label">Prompt for your agent</strong><q>'), 8)
        for image in ["reference-plan.jpg", "reference-interior.jpg"]:
            self.assertIn("../assets/examples/hilltop-villa/" + image, page)
            self.assertTrue((ROOT / "assets" / "examples" / "hilltop-villa" / image).is_file())
        self.assertIn('href="../hilltop-villa/"><img', (ROOT / "make-a-room" / "index.html").read_text())
        # The floor plans are inline SVG so their labels are localized with the page.
        self.assertEqual(page.count('<svg class="villa-plan"'), 2)
        for label in ["Living room", "Kitchen island", "Terrace lounge", "Outdoor dining", "Plunge pool",
                      "Fireplace wall", "Stair", "Void", "North bridge", "Library gallery", "Sky Room"]:
            self.assertIn(f">{label}</text>", page)
        # Photos are the hosted Simulator captures and are labeled as such.
        manifest_urls = {asset["url"] for asset in external_assets.load_manifest().values()}
        remote = [image["src"] for image in parsed.images if image["src"].startswith("https://")]
        self.assertEqual(len(remote), 3)
        self.assertTrue(set(remote).issubset(manifest_urls))
        self.assertEqual(page.count("captured in the visionOS Simulator"), 3)
        # The FAQ-style details stay collapsed and keep stable anchors.
        self.assertEqual(page.count('<details class="faq-item">'), 5)
        self.assertNotIn("<details open", page)
        for anchor in ["how-long-did-it-take", "what-did-it-cost", "did-locus-need-changes",
                       "how-well-does-it-run", "what-went-wrong"]:
            self.assertIn(f'id="{anchor}"', page)
        self.assertIn('href="../gallery/place/hilltop-villa/"', page)
        self.assertIn('href="../make-a-room/"', page)
        self.assertNotIn("build-a-room", page)
        self.assertIn('href="../hilltop-villa/"', (ROOT / "make-a-room" / "index.html").read_text())

    def test_tropical_shallow_bay_case_study_is_public_safe(self):
        page = (ROOT / "tropical-shallow-bay" / "index.html").read_text()
        parsed = PageParser()
        parsed.feed(page)
        for private in ["Dropbox", "TestFlight", "Dev Library", "claude/", "codex/", "agy/", "DEBUG"]:
            self.assertNotIn(private, page)
        main = page[page.index("<main"):page.index("</main>")]
        self.assertIsNone(re.search(r"#\d", main), "no issue or PR numbers")
        self.assertNotIn("data-locus-original", page)
        self.assertGreaterEqual(page.count('<strong class="prompt-label">Prompt for your agent</strong><q>'), 5)
        remote = [image["src"] for image in parsed.images if image["src"].startswith("https://")]
        self.assertEqual(len(remote), 5)
        self.assertTrue(all(url.startswith("https://media.enterlocus.net/tutorials/tropical-day-night/") for url in remote))
        self.assertIn('href="../gallery/place/tropical-shallow-bay/"', page)
        self.assertIn('href="../make-a-day-night-view/"', page)
        self.assertIn("locus.view.water.day-night.v1", (ROOT / "reference" / "locus-asset-format.md").read_text())
        self.assertIn('href="../tropical-shallow-bay/"', (ROOT / "make-a-day-night-view" / "index.html").read_text())

    def test_online_view_guide_leads_with_the_direct_use_resolution_gate(self):
        guide_path = ROOT / "online-views" / "index.html"
        self.assertTrue(guide_path.is_file())
        guide = guide_path.read_text()
        homepage = (ROOT / "index.html").read_text()
        faq = (ROOT / "faq" / "index.html").read_text()

        for text in [guide, faq]:
            self.assertIn("4,096 × 2,048", text)
            self.assertIn("2:1", text)

        self.assertLess(
            guide.index("Only a complete panorama"),
            guide.index("Know what to look for"),
        )
        for required in [
            "Use this 360° image as a View?",
            "fills its own Browser tab",
            "200 MB",
            "enter a place first",
            "Apply Preview",
            "Save as View…",
            "does not use an import allowance",
            "uses an available import",
            "temporary storage",
            "Original file",
            "filename is the suggested name",
            "applies it immediately",
            "Get More Imports",
        ]:
            self.assertIn(required, guide)

        # The in-page "Use as View" corner mark was removed in Locus 1.1;
        # only an image that is the whole tab can become a View, so the public
        # site must not describe a control that no longer exists.
        for text in [guide, homepage, faq]:
            self.assertNotIn("Use as View", text)
        self.assertIn("Why does a 360° image not show the View prompt?", faq)
        self.assertIn("Command-N", faq)
        self.assertIn('href="../online-views/"', (ROOT / 'tutorials/index.html').read_text())
        self.assertIn('href="../online-views/"', faq)
        self.assertIn(
            "https://enterlocus.com/online-views/",
            (ROOT / "sitemap.xml").read_text(),
        )

    def test_faq_explains_the_missing_window_move_bar_workaround(self):
        faq = (ROOT / "faq" / "index.html").read_text()

        for required in [
            "Why is the move bar below a window sometimes missing?",
            "The window remains usable",
            "still works even when it is not visible",
            "Look just below the window",
            "pinch and drag where the bar normally appears",
        ]:
            self.assertIn(required, faq)

    def test_online_view_guide_has_a_tryable_example_and_current_instructions(self):
        guide_path = ROOT / "online-views" / "index.html"
        guide = guide_path.read_text()
        parser = PageParser()
        parser.feed(guide)

        example_href = "../assets/online-views/autumn-hill-view-4k.jpg"
        self.assertIn(example_href, parser.links)
        for required in [
            "Open the 4K example",
            "far right of the Download controls",
            "8K Tonemapped JPG",
            "Do not choose HDR or EXR",
            "Locus supports SDR JPEG, PNG, and HEIC panorama images",
            "HDR and EXR are not supported",
            "same-site <code>blob:</code> and <code>data:</code> downloads",
        ]:
            self.assertIn(required, guide)

        expected = {
            "autumn-hill-view-4k.jpg":
                "2bb008620de63b75cfdd7d66a04090a7c9695379a035df3bb9fc9cf6c2a568f6",
            "locus-browser-view-actions-v120.png":
                "895742ab0ee6aece4fe3d8e0d4732c637190ef45e42ee1151cb07cc1d75048fb",
            "poly-haven-tonemapped-menu.jpg":
                "a366481e9e669aa0b56d613d7ae7cdf43e6edba0db74d9cd48d8393b540dfbd5",
        }
        asset_root = ROOT / "assets" / "online-views"
        self.assertEqual(
            {path.name for path in asset_root.iterdir() if path.is_file()},
            set(expected) | {"README.md"},
        )
        asset_record = (asset_root / "README.md").read_text()
        for filename, digest in expected.items():
            with self.subTest(filename=filename):
                self.assertEqual(
                    hashlib.sha256((asset_root / filename).read_bytes()).hexdigest(),
                    digest,
                )
                self.assertIn(filename, asset_record)
                self.assertIn(digest, asset_record)

        guide_images = {
            pathlib.Path(image["src"]).name: image
            for image in parser.images
            if image["src"].startswith("../assets/online-views/")
        }
        self.assertEqual(set(guide_images), set(expected))
        for image in guide_images.values():
            self.assertTrue(image.get("alt", "").strip())
            self.assertTrue(image.get("width", "").isdigit())
            self.assertTrue(image.get("height", "").isdigit())

    def test_homepage_uses_the_official_app_store_download_badge(self):
        homepage = (ROOT / "index.html").read_text()
        parser = PageParser()
        parser.feed(homepage)
        self.assertIn(APP_STORE_URL, parser.links)

        badges = [
            image for image in parser.images
            if image.get("src") == "./assets/download-on-the-app-store.svg"
        ]
        self.assertEqual(len(badges), 1)
        self.assertEqual(badges[0].get("alt"), "Download on the App Store")

        badge_path = ROOT / "assets" / "download-on-the-app-store.svg"
        self.assertEqual(
            hashlib.sha256(badge_path.read_bytes()).hexdigest(),
            "a26fc5b38380272c92e9019a2eb8b45542a66814b3e2b203772db8904b9fb99f",
        )
        asset_record = (ROOT / "assets" / "README.md").read_text()
        self.assertIn("App Store marketing guidelines", asset_record)
        self.assertIn(APP_STORE_URL, asset_record)

    def test_homepage_uses_current_launch_media(self):
        expected = {
            "saturn-winter-garden-v111.jpg": "c22f2a95cd80a7b0580b70c4286205381617c23805242edfdccebacf565c9a55",
            "milky-way-winter-garden-v111.jpg": "5a119ab993deb7945a8bbb1984d971da8c8e080c4017e206c9e23dcb4cf2426a",
            "floating-islands-winter-garden-v111.jpg": "cc8a547049876800f364d1baaf307dd720d0c5cba6a23bf90283626f12f681bb",
            "imports-virtual-space.jpg":
                "4195481daae7b2fa03da26a779abe15ccd900f1c98f66f74656050da488113cc",
            "place-picker.jpg":
                "15049a2e73ec0dd65c2963425919cd45c00b5791d246c5f0ac9b8b1338534dc0",
            "snowbound-before.jpg":
                "e71574054fecc85d6c5b6b4fbaafb17fa762ea46c0d5d622653537a6895c56e1",
            "snowbound-turn-view-sunlight.jpg":
                "02a377f22ebf8ee221adf271736db5f062a050f75a38bf49023f779cc0bec28b",
            "virtual-space-desk-wide.jpg":
                "204fad0f6d3b5a977268cc4365a4e74db32ed8c3695be09ed988a8dc9187726c",
            "virtual-space-room-turn.jpg":
                "5e7bc4e4aa2719a0441efc9cc5512fed19016c7a905da92d2eb5f066dee732a3",
            "place-picker-v120.jpg":
                "147c0a03f6b6d7fff5ffbae05e0a4349e78d700554bcb5b6bd0ee23efa77ed6f",
            "snowbound-before-v120.jpg":
                "27e2214310d44fec27f97ba1185b033fcd3b547e960b234f1f49e06301d219e5",
            "snowbound-turn-view-sunlight-v120.jpg":
                "b06e40116351bcbafdcd1065e77b041a0a544da38643089f186d3ff3412010cf",
            "bar-closeup-v120.jpg":
                "37e6645f41270e7fe9b82af0a8d0ea98904b76374a504fe0ef85c076a839ab47",
            "current-place-v120.jpg":
                "f003867d2b4af48ef61483404c2b193ec8a4747b8e80c92c72ba3be6ad146e8f",
            "light-and-picture-v120.jpg":
                "dd9529aa26ad5772c8f895f3fb4b9bcea124020c832050f2fa149afcffe60893",
            "seats-picker-v120.jpg":
                "2eed65a814ea1a5470feb14636dcd5bd2ed995ff4143a69054956a2b71529748",
            "personal-seat-v120.jpg":
                "9d60f796296d1b640257fa29ca99a57aac99c7626bd4e321c676f5011f5ee589",
            "imports-v120.jpg":
                "dff9ceedae45c027e75d582f106d0d78f95a70f23f01fa78f0561b57e1bba46f",
            "saturn-winter-garden-v120.jpg":
                "44ffa9ad8d225a4aa874bec41c1a81f729331d40f7f30a8e3db39baaf9ae56fa",
            "milky-way-winter-garden-v120.jpg":
                "874810a5bfbd5f290a68220d6d797daa6a70fbd8054d6fd10581a4252b1ebb2f",
            "floating-islands-winter-garden-v120.jpg":
                "e5129809db6f055ae36b78a8a6e0a1583e3edcfad4334496f014eb000305118c",
            "locus-1.4.6-glide.jpg":
                "3a6f55c7ba64646e6aa3c0e82acc10cbf00944d2dde13160f7bef8ac563a1c11",
            "settings-catalogs-v202.jpg":
                "e8b6b45fe0498da8262927db88aa91e87961126905992c410ad8227a3e297af6",
            "places-catalog-filter-v202.jpg":
                "008eea96989c0fd80b3fe625d58db9fda686d7ccb3a82498484a82ff1dbc9f88",
        }
        screenshot_root = ROOT / "assets" / "screenshots"
        self.assertEqual(
            {path.name for path in screenshot_root.glob("*.jpg")},
            set(expected),
        )
        homepage = (ROOT / "index.html").read_text()
        parser = PageParser()
        parser.feed(homepage)
        screenshot_images = [
            image for image in parser.images
            if image["src"].startswith("./assets/screenshots/")
        ]
        homepage_sources = {
            pathlib.Path(image["src"]).name for image in screenshot_images
        }
        # The new homepage loads alternate scenery through accessible tabs.
        tabs = (ROOT / "assets/home.js").read_text()
        for name in ["saturn-winter-garden-v120.jpg", "milky-way-winter-garden-v120.jpg"]:
            self.assertIn(name, tabs)
        for image in screenshot_images:
            self.assertEqual(image.get("width"), "1920")
            self.assertEqual(image.get("height"), "1080")
            self.assertTrue(image.get("alt", "").strip())
            filename = pathlib.Path(image["src"]).name
            if filename == "floating-islands-winter-garden-v120.jpg":
                self.assertEqual(image.get("fetchpriority"), "high")
            else:
                self.assertEqual(image.get("loading"), "lazy")
                self.assertEqual(image.get("decoding"), "async")
        for filename, digest in expected.items():
            with self.subTest(filename=filename):
                self.assertEqual(
                    hashlib.sha256((screenshot_root / filename).read_bytes()).hexdigest(),
                    digest,
                )
        capture_guide = (ROOT / "docs" / "capturing-product-screenshots.md").read_text()
        asset_record = (ROOT / "assets" / "README.md").read_text()
        for filename in expected:
            self.assertIn(filename, capture_guide)
            self.assertIn(filename, asset_record)
        self.assertNotIn("five 16:9 master captures", capture_guide)

    def test_homepage_uses_authentic_promotional_media(self):
        expected = {
            "still-01-canyon-v111.jpg": "e9293663a186eaaec5a5289f6584176831383e0d9eaa798b7e5b12e0516b9b5c",
            "still-03-browser-v111.jpg": "bc68bd8b7f86b4b4badf2ab31c5d69eb2089ca7938c43791852f89360a60148e",
            "still-06-room-lights-v111.jpg": "eba256f879e02c453ec441fdf013e3096053fe66b8e0a06bed7a911cd96ea344",
            "locus-1.1.1-promo-30s.mp4": "96f14c7771e288a4f7e7b452971f2740f112e03430e544eb630b97ef9dee14a7",
            "locus-1.1.3-promo-24s.mp4": PROMO_1_1_3_MP4_SHA256,
            "locus-1.1.3-promo-poster.jpg": PROMO_1_1_3_POSTER_SHA256,
            "locus-1.1.5-poster.jpg":
                "233c6f7852e21344a300734ad9b42b2363ead99a08c25bd53b6379587beb83e6",
            "locus-1.1-whats-new-33s.mp4":
                "a8eb882e95cf22df34b75be2737eb5cee53b1596a645572afabee88f23decb6b",
            "locus-1.1-whats-new-poster.jpg":
                "2d6138f23bab8209ef0b45ebf5675bb07543f52ff877614206c7dc1a18a2d597",
            "locus-promo-31s-v2.mp4":
                "7fe19092d03a2e43cdf795ee0f6c7f8c1667e33da439324b17f5b4699865117a",
            "locus-promo-31s.mp4":
                "aeb2f37eb4e5e365cde6e4c534f819abc2bca68189861c243d901754444a8e95",
            "locus-promo-poster.jpg":
                "484899e0aa9ce36ab301ab2d3292a12f95b558e88f4f824a86de88e7724fe49c",
            "still-01-change-view.jpg":
                "91955d07b15323bf04819ab0b257820d9a93ee2ffb69a76ce848ff15016f190b",
            "still-02-desk.jpg":
                "2f995e767ed0d4b5a89d063df961c66ad2c9f8ad42d8c8e588652db7db49fc73",
            "still-03-browser.jpg":
                "42352f05732727e173d696add5f44f938c392f185c2b948fb85da29da3ac0f28",
            "still-04-walls.jpg":
                "cf52c51dd6fdbbfeafcbacbaf65f368532b5895a165cf0b30cbb67e0c3c327b6",
            "still-05-own-view.jpg":
                "a7772cc62b43eb8ce618c5bed69d06157883d1669b41c3bff6a43a0a8ac82bbe",
            "still-06-import-room.jpg":
                "6989b8c373eae26ba82f8578f022d4ff0041e8fe507b750be034c10a1a1900e5",
            "still-01-canyon-v120.jpg":
                "8972e7f83568ccd17ce7aab7d25b4c4dbf491dc9745c09eb231ee23712d959be",
            "still-02-seat-v120.jpg":
                "7b9efcde352f6dc2702efed88b22a6035d7e553108d604e2cc2604712facbde6",
            "still-03-browser-v120.jpg":
                "c208dc8bf49d1e6b1b3f8b7e44c1356f73132d2f7dbe5eacc3569b7a012afe6f",
            "still-05-own-view-v120.jpg":
                "23963b9530b15a3ead9c6542299704286b0c46b29a2d4417e9d554f0487c7324",
            "still-06-room-lights-v120.jpg":
                "1c6ef83c93f87a27743e814681b735195e9d9e4821d7ae90fb450f2dc1fbb9c0",
            "lamp-cafe-v120.jpg":
                "98bf448a83053f683d33f946dad5ab27531eea9672ffc4e335d44bf603d39a29",
            "locus-1.2-poster.jpg":
                "8b47852af2e4ae698b8dacb014648323ad64c979ecd7224c7632368075e594cc",
            "locus-1.2-hero-poster.jpg":
                "f7765e855f0384ddeced37d27a5678508bb1fbebab41b78582feba35dabb04f2",
            "locus-1.2-places-v120.jpg":
                "4204e3b47ccc8247955304dd9122781c8908d4bc0f9a3a32d30d0383f16c194f",
            "real-objects-cup-poster.jpg":
                "c128b412f8813115b6206ea93753bbbd06096ac6947075700be79a70c3fda6be",
            "locus-1.4-film-poster.jpg": LOCUS_1_4_POSTER_SHA256,
            "locus-1.4.2-move-poster.jpg":
                "5ec2def0e25de0ddb4ae4f13dc8d4d753bb2181f9b44bdbe9ad5224a5a1c8a93",
            "locus-1.4.2-transition-poster.jpg":
                "fc9dee506d5428afcaceebfeba157b7c77c3aa788fca5e6174a025eb4f298020",
            "locus-1.7-hero-poster.jpg":
                "b34c8cc41072a3790a79a3fef35b349d5f532010eb2c54bc000a8ea02e95b08c",
            "locus-1.7-scenes-poster.jpg":
                "a6d88594a0e3ea513f5db5daa2a4174b4803bd7a51b0f92661c8906af49fc2a9",
            "locus-2.0-rain-poster.jpg":
                "adbca59dff43337809456dda91dae61e51472989057f4dede2e41d026ab7c282",
            "locus-2.0.1-eclipses-poster.jpg":
                "7b4237444f7fac03f69316bb4a28c2e72005cdd9b60ce142e5f903ab39ff2749",
            "locus-2.0.1-blood-moon-poster.jpg":
                "1943c90bd50d95e1436edf29086c000adade3a5773d5a5e9d20369748448a3dd",
            "locus-2.0.2-reef-lounge-poster.jpg":
                "e0d93b3b038da3cb6ab2a589e36d20ab7e634e2d25f63973824232c0ce3f2c3a",
            "locus-2.0.2-submerged-villa-poster.jpg":
                "e4c4fa1df471ae185f43f396d552a1e2df3158e8eb01416f0b3f7c141e066b94",
        }
        promo_root = ROOT / "assets" / "promo"
        self.assertEqual({path.name for path in promo_root.iterdir()
                          if path.is_file() and path.suffix != '.mp4'},
                         {name for name in expected if not name.endswith('.mp4')})

        homepage = (ROOT / "index.html").read_text()
        parser = PageParser()
        parser.feed(homepage)
        self.assertEqual(parser.videos, [])
        self.assertEqual(parser.sources, [])
        self.assertEqual(parser.tracks, [])
        self.assertIn('href="https://www.youtube.com/watch?v=L8g8J1L1qoc"', homepage)
        self.assertIn("./assets/promo/locus-1.7-hero-poster.jpg", homepage)
        self.assertNotIn("q7mVdPEqJ2o", homepage)
        self.assertNotIn("NJuKWTs2BRw", homepage)
        self.assertIn('aria-label="Play Locus promotional video"', homepage)
        self.assertIn("https://www.youtube.com/watch?v=L8g8J1L1qoc", parser.links)
        self.assertNotIn("./assets/promo/locus-promo-31s.mp4", homepage)
        self.assertNotIn("Watch the video directly.", homepage)
        # The 1.2 hero film has no Apple Vision Pro desk section, so the
        # keyboard-passthrough note that belonged to it is gone.
        self.assertNotIn("Keyboard passthrough is provided by visionOS, not Locus.", homepage)
        self.assertNotIn("video transcript", homepage)
        self.assertNotIn("See Locus in motion", homepage)
        stylesheet = (ROOT / "assets" / "site.css").read_text()
        self.assertIn("@media (prefers-reduced-motion: reduce)", stylesheet)
        self.assertNotIn("@media (hover: none) and (pointer: coarse)", stylesheet)
        hero_shot_rule = re.search(r"^\.hero-shot \{([^}]*)\}", stylesheet, re.MULTILINE)
        self.assertIsNotNone(hero_shot_rule)
        self.assertNotIn("transform", hero_shot_rule.group(1))

        # Keep the static MP4 within Apple's maximum-compatibility H.264
        # envelope for iPhone browsers. Chrome on iOS uses the platform media
        # stack, so a desktop-playable encode can still fail on a phone when
        # its declared AVC level is unnecessarily high.
        for movie_name in [
            "locus-1.1.1-promo-30s.mp4",
            "locus-1.1-whats-new-33s.mp4",
            "locus-1.1.3-promo-24s.mp4",
            "locus-1.7-film-1080p.mp4",
        ]:
            with self.subTest(movie=movie_name):
                movie = external_fixture("assets/promo/" + movie_name).read_bytes()
                avcc = movie.index(b"avcC")
                self.assertEqual(movie[avcc + 4], 1)  # AVCDecoderConfigurationRecord
                self.assertEqual(movie[avcc + 5], 100)  # High Profile
                self.assertLessEqual(movie[avcc + 7], 41)  # Level 4.1 or lower
                self.assertLess(movie.index(b"moov"), movie.index(b"mdat"))

        promo_images = [
            image for image in parser.images
            if image["src"].startswith("./assets/promo/still-")
        ]
        self.assertEqual(len(promo_images), 2)
        for image in promo_images:
            self.assertEqual(image.get("width"), "1920")
            self.assertEqual(image.get("height"), "1080")
            self.assertEqual(image.get("loading"), "lazy")
            self.assertEqual(image.get("decoding"), "async")
            self.assertTrue(image.get("alt", "").strip())

        for filename, digest in expected.items():
            with self.subTest(filename=filename):
                self.assertEqual(
                    hashlib.sha256((external_fixture("assets/promo/" + filename)
                                   if filename.endswith('.mp4') else promo_root / filename).read_bytes()).hexdigest(),
                    digest,
                )

        asset_record = (ROOT / "assets" / "README.md").read_text()
        for filename in expected:
            self.assertIn(filename, asset_record)

    def test_whats_new_archive_is_newest_first_and_articles_use_release_media(self):
        archive = (ROOT / "whats-new" / "index.html").read_text()
        self.assertLess(archive.index('href="./1-4-4/"'), archive.index('href="./1-4-3/"'))
        self.assertLess(archive.index('href="./1-4-0/"'), archive.index('href="./1-3-0/"'))
        self.assertLess(archive.index('href="./1-3-0/"'), archive.index('href="./1-2-3/"'))
        self.assertLess(archive.index('href="./1-2-3/"'), archive.index('href="./1-2-2/"'))
        self.assertLess(archive.index('href="./1-2-2/"'), archive.index('href="./1-2-1/"'))
        self.assertLess(archive.index('href="./1-2-1/"'), archive.index('href="./1-2/"'))
        self.assertLess(archive.index('href="./1-2/"'), archive.index('href="./1-1-5/"'))
        self.assertLess(archive.index('href="./1-1-5/"'), archive.index('href="./1-1-4/"'))
        self.assertLess(archive.index('href="./1-1-4/"'), archive.index('href="./1-1-3/"'))
        self.assertEqual(archive.count("· Latest"), 1)
        self.assertLess(archive.index('href="./1-1-3/"'), archive.index('href="./1-1/"'))
        self.assertLess(archive.index('href="./1-1/"'), archive.index('href="./1-0/"'))

        releases = {
            "1-2-3": (
                "A steady keyboard on your desk.",
                "Desk &amp; Surroundings is the default again.",
                "Already on Windows &amp; Crown?",
                "We have reported it to Apple.",
            ),
            "1-2-2": (
                "A steadier, faster load.",
                "turning the Room off",
                "Lakeside Cabin",
                "Alpine Lakeshore",
            ),
            "1-2-1": (
                "Windows in front, and the toolbar a pinch away.",
                "Pinch and hold anywhere",
                "Lakeside Cabin",
                "Skyline Office",
                "#room-video-surfaces-formatversion-7",
            ),
            "1-2": (
                "One place to choose, and a seat that’s yours.",
                "https://www.youtube.com/watch?v=nO2B7MP0uzI",
                "Everything in Places.",
                "Seats of your own.",
                "Look at a lamp, and turn it on.",
                "Take the Guided Tour",
            ),
            "1-1-5": (
                "Sit where you like.",
                "https://www.youtube.com/watch?v=RPbFXq5-KVE",
                "Hide the desk.",
                "#lounge-seats-and-hideable-desks",
            ),
            "1-1-4": (
                "Your place comes back, and now it has a sound.",
                "Turn the <strong>Digital Crown</strong>",
                "windows stay in front.",
            ),
            "1-1-3": (
                "Bring your Views to life.",
                "https://www.youtube.com/watch?v=XfSBNZlIKw4",
                "Animated Views are clearly marked",
            ),
            "1-1": (
                "More ways to make your workspace yours.",
                "https://www.youtube.com/watch?v=77sy7ONjdCU",
                "Bring a 360° View straight from the web.",
            ),
            "1-0": (
                "A spatial workspace with a sense of place.",
                "https://www.youtube.com/watch?v=zg7WsyTJT4Q",
                "Enter a Virtual Space.",
            ),
        }
        for release, required in releases.items():
            page = (ROOT / "whats-new" / release / "index.html").read_text()
            with self.subTest(release=release):
                self.assertIn('data-pagefind-body', page)
                for text in required:
                    self.assertIn(text, page)

    def test_released_1_3_article_and_modeling_entry(self):
        article = (ROOT / "whats-new/1-3-0/index.html").read_text()
        parser = PageParser()
        parser.feed(article)
        self.assertEqual(parser.h1_count, 1)
        self.assertNotIn("In App Review", article)
        self.assertIn("Available now for Apple Vision Pro", article)
        self.assertIn("New Library content may arrive separately", article)
        for href in ["../../experimental-real-objects/", "../../package-format/",
                     "../../reference/locus-asset-format/"]:
            self.assertIn(href, parser.links)
        for phrase in ["enabled by default", "keeps your choice", "non-affiliate",
                       "Current Place → Motion", "Complete Locus Package v2",
                       "Simplified Chinese", "Traditional Chinese", "Japanese",
                       "Korean", "German", "French", "Spanish", "visionOS 27"]:
            self.assertIn(phrase, article)
        archive = (ROOT / "whats-new/index.html").read_text()
        self.assertLess(archive.index('href="./1-3-0/"'), archive.index('href="./1-2-3/"'))
        self.assertNotIn("Locus 1.3.0 · Latest", archive)
        self.assertIn('../1-3-1/', parser.links)

    def test_1_3_1_history_fills_the_release_sequence_without_becoming_latest(self):
        article = (ROOT / "whats-new/1-3-1/index.html").read_text()
        parser = PageParser()
        parser.feed(article)
        self.assertEqual(parser.h1_count, 1)
        self.assertIn('data-pagefind-body', article)
        self.assertIn("Release archive", article)
        self.assertNotIn("Available now", article)
        for href in ["../1-3-0/", "../1-4-0/", "../"]:
            self.assertIn(href, parser.links)
        self.assertEqual(parser.videos, [])
        archive = (ROOT / "whats-new/index.html").read_text()
        self.assertLess(archive.index('href="./1-4-0/"'), archive.index('href="./1-3-1/"'))
        self.assertLess(archive.index('href="./1-3-1/"'), archive.index('href="./1-3-0/"'))
        self.assertNotIn("Locus 1.3.1 · Latest", archive)
        self.assertIn("https://enterlocus.com/whats-new/1-3-1/", (ROOT / "sitemap.xml").read_text())

    def test_released_1_4_article_archive_and_homepage(self):
        article = (ROOT / "whats-new/1-4-0/index.html").read_text()
        parser = PageParser()
        parser.feed(article)
        self.assertEqual(parser.h1_count, 1)
        self.assertIn("Move your desk to outer space.", article)
        self.assertIn("Available now for Apple Vision Pro", article)
        self.assertIn("visionOS 27", article)
        for phrase in ["the Moon, Mars, Jupiter, Saturn and Neptune", "Into Space",
                       "Event Horizon: Ring", "Event Horizon: Disc", "series",
                       "<strong>New</strong>", "Current Place → Motion",
                       "Recorded on Apple Vision Pro",
                       "Supporter Places"]:
            self.assertIn(phrase, article.replace("The Moon", "the Moon"))
        # Free and Supporter access follows the live Production catalog at release.
        self.assertIn("Event Horizon: Ring is free.", article)
        self.assertIn("Earth from Space and Low Orbit Earth are free.", article)
        self.assertNotIn("Browser", article)
        for href in ["../1-3-1/", "../../make-a-black-hole-view/",
                     "../../reference/locus-asset-format/#locus-14-view-additions",
                     "../../schemas/view-black-hole-v1.schema.json", APP_STORE_URL,
                     f"https://www.youtube.com/watch?v={LOCUS_1_4_FILM_ID}"]:
            self.assertIn(href, parser.links)
        self.assertIn(f'data-youtube-id="{LOCUS_1_4_FILM_ID}"', article)
        self.assertEqual(parser.videos, [])

        archive = (ROOT / "whats-new/index.html").read_text()
        self.assertNotIn("Locus 1.4.0 · Latest", archive)
        self.assertEqual(archive.count("· Latest"), 1)
        self.assertLess(archive.index('href="./1-4-0/"'), archive.index('href="./1-3-0/"'))
        self.assertIn("https://enterlocus.com/whats-new/1-4-0/", (ROOT / "sitemap.xml").read_text())

        reference = (ROOT / "reference" / "locus-asset-format.md").read_text()
        for term in ["### Locus 1.4 View additions", "#### Black hole Views",
                     "`locus.view.black-hole.v1`", "#### Celestial advection: gas-giant flow",
                     "#### Oblate bodies and rings", "#### Near-orbit surface data",
                     "`locus.view.near-orbit.surface.v1`", "#### Water contact calibration",
                     "`.locusmesh`", "wavelengthMeters", "drawnDiameterDegrees",
                     "`oceanGlint`"]:
            self.assertIn(term, reference)
        black_hole = json.loads((ROOT / "schemas/view-black-hole-v1.schema.json").read_text())
        self.assertEqual(black_hole["$id"], "https://enterlocus.com/schemas/view-black-hole-v1.schema.json")
        tool_copy = json.loads((ROOT / "tools/black_hole/view-black-hole-v1.schema.json").read_text())
        black_hole.pop("$id")
        tool_copy.pop("$id")
        self.assertEqual(black_hole, tool_copy)
        for name in ["view-celestial-v1.schema.json", "view-celestial-v2.schema.json"]:
            schema = json.loads((ROOT / "schemas" / name).read_text())
            for field in ["advection", "polarRadiusRatio", "rings"]:
                self.assertIn(field, schema["properties"])
            self.assertNotIn("oceanGlint", json.dumps(schema))
        near_orbit = json.loads((ROOT / "schemas/view-near-orbit-v2.schema.json").read_text())
        self.assertIn("surface", near_orbit["properties"])
        self.assertNotIn("oceanGlint", json.dumps(near_orbit))
        self.assertIn("schemas/view-black-hole-v1.schema.json",
                      (ROOT / "package-format" / "index.html").read_text())

    def test_released_1_4_1_has_archive_entry_and_connected_article(self):
        archive = (ROOT / "whats-new/index.html").read_text()
        self.assertIn("Locus 1.4.1", archive)
        self.assertLess(archive.index('href="./1-4-1/"'), archive.index('href="./1-4-0/"'))
        article = (ROOT / "whats-new/1-4-1/index.html").read_text()
        parser = PageParser()
        parser.feed(article)
        self.assertEqual(parser.h1_count, 1)
        self.assertIn('data-pagefind-body', article)
        self.assertIn("Available now for Apple Vision Pro", article)
        for phrase in ["installed Rooms", "Music volume", "Quick Controls",
                       "When a Room has no music", "Off, Random", "Room Portal"]:
            self.assertIn(phrase, article)
        for href in ["../1-4-0/", "../", APP_STORE_URL]:
            self.assertIn(href, parser.links)
        previous = PageParser()
        previous.feed((ROOT / "whats-new/1-4-0/index.html").read_text())
        self.assertIn("../1-4-1/", previous.links)
        self.assertIn("https://enterlocus.com/whats-new/1-4-1/", (ROOT / "sitemap.xml").read_text())
        self.assertIn("../1-4-2/", parser.links)

    def test_release_articles_have_all_site_translations(self):
        for path in (ROOT / "whats-new").glob("*/index.html"):
            sources = localization._sources_in_html(path.read_text())
            for locale in localization.TRANSLATED_LOCALES:
                catalog = localization.load_catalog(ROOT, locale)
                for source in sources:
                    with self.subTest(page=str(path), locale=locale, source=source):
                        self.assertTrue(localization.has_translation(source, catalog))

    def test_released_2_0_0_is_latest_and_connected(self):
        article = (ROOT / "whats-new/2-0-0/index.html").read_text()
        for phrase in [
            "Rain and Snowfall",
            "Surprise Me &amp; Themed Random Scenes",
            "Share a Room with SharePlay (Experimental)",
            "Also in Locus 2.0.0",
            "For authors",
            "Your Scenes",
        ]:
            self.assertIn(phrase, article)
        # Customer-facing 2.0.0 What's New stays restrained: zero dashes and zero spoilers.
        self.assertNotIn("\u2014", article)
        self.assertNotIn("\u2013", article)
        for spoiler in ["Fireworks", "Drone Show", "droneShow", "decorLights", "Holiday Lights", "Seasonal Decorations"]:
            self.assertNotIn(spoiler, article)
        self.assertIn("../1-7-0/", article)
        previous = (ROOT / "whats-new/1-7-0/index.html").read_text()
        self.assertIn("../2-0-0/", previous)
        archive = (ROOT / "whats-new/index.html").read_text()
        self.assertIn("Locus 2.0.2 · Latest", archive)
        self.assertNotIn("Locus 2.0.1 · Latest", archive)
        self.assertNotIn("Locus 2.0.0 · Latest", archive)
        self.assertNotIn("Locus 1.7.0 · Latest", archive)
        self.assertLess(archive.index('href="./2-0-2/"'), archive.index('href="./2-0-1/"'))
        self.assertLess(archive.index('href="./2-0-1/"'), archive.index('href="./2-0-0/"'))
        self.assertLess(archive.index('href="./2-0-0/"'), archive.index('href="./1-7-0/"'))
        self.assertEqual(archive.count("· Latest"), 1)
        self.assertIn("https://enterlocus.com/whats-new/2-0-0/", (ROOT / "sitemap.xml").read_text())
        self.assertIn("https://enterlocus.com/whats-new/2-0-1/", (ROOT / "sitemap.xml").read_text())
        self.assertIn("https://enterlocus.com/whats-new/2-0-2/", (ROOT / "sitemap.xml").read_text())
        release_sources = localization._sources_in_html(article)
        for locale in localization.TRANSLATED_LOCALES:
            catalog = localization.load_catalog(ROOT, locale)
            for source in release_sources:
                with self.subTest(locale=locale, source=source):
                    self.assertTrue(localization.has_translation(source, catalog))

        # Authoring reference, schemas, tools, and skills document all 2.0 capabilities completely.
        complete_ref = (ROOT / "reference/locusplace-format.md").read_text()
        asset_ref = (ROOT / "reference/locus-asset-format.md").read_text()
        for token in [
            "decorLights", "LDEC", "decor_lights.py", "skyMask", "waterShimmer",
            "sky.body", "midground.atmosphericMist", "midground.sunShadowMap",
            "midground.shadowCasterEntities", "baseDeck", "droneShow",
        ]:
            self.assertIn(token, complete_ref)
            self.assertIn(token, asset_ref)
        scene_schema = json.loads((ROOT / "schemas/locusplace-scene-v1.schema.json").read_text())
        self.assertIn("decorLights", scene_schema["properties"])
        self.assertTrue((ROOT / "tools/decor_lights.py").is_file())
        self.assertTrue((ROOT / "tools/decor_lights_track.py").is_file())
        self.assertTrue((ROOT / "tools/water_shimmer_contract.py").is_file())
        self.assertNotIn("Walk mode", article)
        self.assertIn("Stop at Walls &amp; Floors", article)

    def test_released_2_0_1_is_latest_and_connected(self):
        article = (ROOT / "whats-new/2-0-1/index.html").read_text()
        for phrase in [
            "Total Solar &amp; Lunar Eclipses",
            "Horizon-aware skies &amp; 24-hour controls",
            "Also in Locus 2.0.1",
            "For authors",
            "Sky Events",
            "Sky Direction",
            "Nearby SharePlay",
            "Available now",
            'data-youtube-id="o-LwGYoLQ0M"',
            'data-youtube-id="-nDS-3cwGiU"',
            "https://www.youtube.com/watch?v=o-LwGYoLQ0M",
            "https://www.youtube.com/watch?v=-nDS-3cwGiU",
            "../2-0-0/",
        ]:
            self.assertIn(phrase, article)
        previous = (ROOT / "whats-new/2-0-0/index.html").read_text()
        self.assertIn("../2-0-1/", previous)
        release_sources = localization._sources_in_html(article)
        for locale in localization.TRANSLATED_LOCALES:
            catalog = localization.load_catalog(ROOT, locale)
            for source in release_sources:
                with self.subTest(locale=locale, source=source):
                    self.assertTrue(localization.has_translation(source, catalog))

        complete_ref = (ROOT / "reference/locusplace-format.md").read_text()
        asset_ref = (ROOT / "reference/locus-asset-format.md").read_text()
        for token in ["showsHoverHighlight", "eclipse", "terrainRidge", "seaLevel", "latitude", "season"]:
            self.assertIn(token, complete_ref)
        for token in ["showsHoverHighlight", "eclipse", "terrainRidge"]:
            self.assertIn(token, asset_ref)
        scene_schema = json.loads((ROOT / "schemas/locusplace-scene-v1.schema.json").read_text())
        self.assertIn("droneShow", scene_schema["properties"])
        self.assertIn("fireworks", scene_schema["properties"])
        self.assertIn("eclipseOverrideGroup", scene_schema["$defs"])
        room_is_schema = json.loads((ROOT / "schemas/room-interactive-states-v1.schema.json").read_text())
        self.assertIn("showsHoverHighlight", room_is_schema["$defs"]["control"]["properties"])

    def test_released_2_0_2_is_latest_and_connected(self):
        article = (ROOT / "whats-new/2-0-2/index.html").read_text()
        for phrase in [
            "Beneath the Waves",
            "Reefside Lounge",
            "Submerged Hilltop Villa",
            "Underwater Visibility",
            "Room Interior",
            "Cloud Towers",
            "SharePlay",
            "For authors",
            "../../underwater/",
            "../2-0-1/",
            "Available now for Apple Vision Pro",
            "The Train Across the Sea",
            "../../gallery/scene/ocean-line/",
        ]:
            self.assertIn(phrase, article)
        for page in ("index.html", "whats-new/index.html", "whats-new/2-0-2/index.html"):
            self.assertNotIn("Coming soon to the App Store", (ROOT / page).read_text())
        previous = (ROOT / "whats-new/2-0-1/index.html").read_text()
        self.assertIn("../2-0-2/", previous)
        release_sources = localization._sources_in_html(article)
        for locale in localization.TRANSLATED_LOCALES:
            catalog = localization.load_catalog(ROOT, locale)
            for source in release_sources:
                with self.subTest(locale=locale, source=source):
                    self.assertTrue(localization.has_translation(source, catalog))
        complete_ref = (ROOT / "reference/locusplace-format.md").read_text()
        asset_ref = (ROOT / "reference/locus-asset-format.md").read_text()
        for token in ["underwaterInterior", "roomClearanceMeters", "geometryRadiusMeters", "locus.view.water.shimmer.motion.v1"]:
            self.assertIn(token, complete_ref)
            self.assertIn(token, asset_ref)

    def test_locus_2_0_visitor_guidance_is_accurate_and_connected(self):
        homepage = (ROOT / "index.html").read_text()
        for phrase in [
            'id="locus-2"',
            "New in Locus 2.0.2",
            "What’s new in 2.0.2",
            "./assets/promo/locus-2.0.2-reef-lounge-poster.jpg",
            "./underwater/",
            "./whats-new/2-0-1/",
            "./tune-your-place/#weather",
            "./scenes/#surprise-me",
            "./faq/#shareplay-rooms",
            "Step inside on Vision Pro.",
            'data-studio-download href="https://github.com/EnterLocus/locus-support/releases/download/locus-studio-v1.4.9-b34/LocusStudio-1.4.9-b34.dmg"',
        ]:
            self.assertIn(phrase, homepage)
        self.assertNotIn("Stream to Vision Pro.", homepage)
        self.assertNotIn("App Review", homepage)
        studio = (ROOT / "locus-studio/index.html").read_text()
        self.assertIn("New exports require Locus 2.0 or later on Apple Vision Pro.", studio.split('<nav class="tutorial-toc"', 1)[0])
        self.assertIn('data-studio-download href="https://github.com/EnterLocus/locus-support/releases/download/locus-studio-v1.4.9-b34/LocusStudio-1.4.9-b34.dmg"', studio)
        self.assertIn('data-studio-version="1.4.9"', studio)
        site_js = (ROOT / "assets/site.js").read_text()
        self.assertIn("https://api.github.com/repos/EnterLocus/locus-support/releases/latest", site_js)
        article = (ROOT / "whats-new/2-0-0/index.html").read_text()
        self.assertIn("Available now", article)
        self.assertNotIn("App Review", article)

        tune = (ROOT / "tune-your-place/index.html").read_text()
        for phrase in [
            'id="weather"',
            "Available in Locus 2.0.0 or later.",
            "Current Place → Weather",
            "Lightning &amp; Thunder",
            "Virtual Space",
            "Room Portal",
            "Current Place → Sky Shows",
            "Current Place → Night Sky",
            "Shooting Stars",
            "Dim Flashing Lights",
        ]:
            self.assertIn(phrase, tune)
        self.assertNotIn("App Review", tune)

        scenes = (ROOT / "scenes/index.html").read_text()
        for phrase in [
            'id="surprise-me"',
            "Available in Locus 2.0.0 or later.",
            "Surprise Me Options",
            "Any Room, Your Room, Keep Room, or Keep View",
            "Featured Setups",
            "Settings → All Settings → Workspace → Surprise Me → Customize",
            "Your Scenes",
        ]:
            self.assertIn(phrase, scenes)
        self.assertNotIn("App Review", scenes)

        glide = (ROOT / "glide/index.html").read_text()
        for phrase in [
            '<th scope="row">Stop at Walls &amp; Floors</th>',
            "Solid Walls",
            "no separate Walk mode switch",
        ]:
            self.assertIn(phrase, glide)
        self.assertNotIn("App Review", glide)

        faq = (ROOT / "faq/index.html").read_text()
        for phrase in [
            'id="weather-and-sky-shows"',
            'id="surprise-me"',
            'id="shareplay-rooms"',
            "Start SharePlay",
            "<strong>Join</strong>",
            "Nearby SharePlay requires Locus 2.0.1 or later",
            "Share for Session",
            "up to 24 hours",
            "private Locus Browser windows",
            "SharePlay Log",
            'href="../privacy/#shareplay"',
        ]:
            self.assertIn(phrase, faq)
        self.assertNotIn("App Review", faq)

        privacy = (ROOT / "privacy/index.html").read_text()
        for phrase in [
            'id="shareplay"',
            "GroupActivities over FaceTime or Nearby SharePlay",
            "does not operate a relay server",
            "active page URL",
            "private Locus Browser windows",
            "App Store receipts",
            "can remain installed",
            "up to 24 hours",
            "SharePlay Log",
        ]:
            self.assertIn(phrase, privacy)
        self.assertNotIn("App Review", privacy)

    def test_released_1_7_0_is_latest_and_connected(self):
        article = (ROOT / "whats-new/1-7-0/index.html").read_text()
        for phrase in ["Move", "Scenes", "3D Clouds", "Locus Studio", "For authors", "Available now"]:
            self.assertIn(phrase, article)
        self.assertIn('data-youtube-id="hVtAMKOGhj0"', article)
        self.assertIn("https://www.youtube.com/watch?v=hVtAMKOGhj0", article)
        self.assertIn("../1-6-1/", article)
        self.assertIn("../2-0-0/", article)
        previous = (ROOT / "whats-new/1-6-1/index.html").read_text()
        self.assertIn("../1-7-0/", previous)
        archive = (ROOT / "whats-new/index.html").read_text()
        self.assertLess(archive.index('href="./1-7-0/"'), archive.index('href="./1-6-1/"'))
        self.assertEqual(archive.count("· Latest"), 1)
        self.assertIn("https://enterlocus.com/whats-new/1-7-0/", (ROOT / "sitemap.xml").read_text())
        release_sources = localization._sources_in_html(article)
        for locale in localization.TRANSLATED_LOCALES:
            catalog = localization.load_catalog(ROOT, locale)
            for source in release_sources:
                with self.subTest(locale=locale, source=source):
                    self.assertTrue(localization.has_translation(source, catalog))

    def test_released_1_6_1_is_latest_and_connected(self):
        article = (ROOT / "whats-new/1-6-1/index.html").read_text()
        self.assertIn("Adaptive Performance", article)
        self.assertIn("Room audio", article)
        self.assertIn("../1-6-0/", article)
        self.assertIn("../1-7-0/", article)
        previous = (ROOT / "whats-new/1-6-0/index.html").read_text()
        self.assertIn("../1-6-1/", previous)
        archive = (ROOT / "whats-new/index.html").read_text()
        self.assertLess(archive.index('href="./1-6-1/"'), archive.index('href="./1-6-0/"'))
        self.assertEqual(archive.count("· Latest"), 1)
        self.assertIn("https://enterlocus.com/whats-new/1-6-1/", (ROOT / "sitemap.xml").read_text())
        release_sources = localization._sources_in_html(article)
        for locale in localization.TRANSLATED_LOCALES:
            catalog = localization.load_catalog(ROOT, locale)
            for source in release_sources:
                with self.subTest(locale=locale, source=source):
                    self.assertTrue(localization.has_translation(source, catalog))

    def test_released_1_6_0_is_latest_and_connected(self):
        article = (ROOT / "whats-new/1-6-0/index.html").read_text()
        self.assertIn("Open doors in your Room", article)
        self.assertIn("Lights that follow the day", article)
        self.assertIn("Refreshed built-in Rooms", article)
        self.assertIn("For authors", article)
        self.assertIn("../../reference/locusplace-format/#room-interactive-states", article)
        self.assertIn("../../reference/locus-asset-format/#room-baked-irradiance-lightmaps-locus-152-or-later", article)
        self.assertIn("../1-5-0/", article)
        self.assertIn("../1-6-1/", article)
        previous = (ROOT / "whats-new/1-5-0/index.html").read_text()
        self.assertIn("../1-6-0/", previous)
        archive = (ROOT / "whats-new/index.html").read_text()
        self.assertLess(archive.index('href="./1-6-0/"'), archive.index('href="./1-5-0/"'))
        self.assertEqual(archive.count("· Latest"), 1)
        self.assertIn("https://enterlocus.com/whats-new/1-6-0/", (ROOT / "sitemap.xml").read_text())
        release_sources = localization._sources_in_html(article)
        for locale in localization.TRANSLATED_LOCALES:
            catalog = localization.load_catalog(ROOT, locale)
            for source in release_sources:
                with self.subTest(locale=locale, source=source):
                    self.assertTrue(localization.has_translation(source, catalog))

    def test_released_1_5_0_is_latest_and_connected(self):
        article = (ROOT / "whats-new/1-5-0/index.html").read_text()
        self.assertIn("Watch TV in your Room", article)
        self.assertIn("From day into night", article)
        self.assertIn("For authors", article)
        self.assertIn("../../add-a-tv/", article)
        self.assertIn("../../make-a-day-night-view/", article)
        self.assertIn("../../reference/locusplace-format/#room-tvs", article)
        self.assertIn("../../reference/locus-asset-format/#daynight-sun-path-and-paired-panoramas-locus-1491411", article)
        self.assertIn("../1-4-6/", article)
        self.assertIn("../1-6-0/", article)
        previous = (ROOT / "whats-new/1-4-6/index.html").read_text()
        self.assertIn("../1-5-0/", previous)
        archive = (ROOT / "whats-new/index.html").read_text()
        self.assertLess(archive.index('href="./1-5-0/"'), archive.index('href="./1-4-6/"'))
        release_sources = localization._sources_in_html(article)
        for locale in localization.TRANSLATED_LOCALES:
            catalog = localization.load_catalog(ROOT, locale)
            for source in release_sources:
                with self.subTest(locale=locale, source=source):
                    self.assertTrue(localization.has_translation(source, catalog))

    def test_released_1_4_4_has_compact_entry_and_connected_article(self):
        homepage = (ROOT / "index.html").read_text()
        self.assertIn('href="./whats-new/2-0-2/"', homepage)
        self.assertIn("New in Locus 2.0.2", homepage)
        archive = (ROOT / "whats-new/index.html").read_text()
        self.assertIn("Locus 2.0.2 · Latest", archive)
        self.assertLess(archive.index('href="./1-4-4/"'), archive.index('href="./1-4-3/"'))
        self.assertEqual(archive.count("· Latest"), 1)
        article = (ROOT / "whats-new/1-4-4/index.html").read_text()
        parser = PageParser()
        parser.feed(article)
        self.assertEqual(parser.h1_count, 1)
        self.assertIn('data-pagefind-body', article)
        self.assertIn("Locus 1.4.4 for Apple Vision Pro", article)
        for phrase in ["The Mansions collection", "Hilltop Villa", "Aegean Terrace Estate", "Maple Courtyard House",
                       "Pacific Palapa House", "partly hidden seats", "elevated seats", "midground"]:
            self.assertIn(phrase, article)
        release_sources = localization._sources_in_html(article)
        release_sources.update({
            "Four Mansions, clearer seats, and water at the edge of your Room.",
            "Mansions brings four Supporter Rooms, clearer seats in large Rooms, and water that meets Room edges more cleanly.",
            "New in Locus 1.4.4",
            "Locus 1.4.4 · Latest",
        })
        for locale in localization.TRANSLATED_LOCALES:
            catalog = localization.load_catalog(ROOT, locale)
            for source in release_sources:
                with self.subTest(locale=locale, source=source):
                    self.assertTrue(localization.has_translation(source, catalog))
        self.assertEqual(parser.videos, [])
        for href in ["../1-4-3/", "../", "../../reference/locus-asset-format/#complete-package-roomview-composition-supporting-build-144-or-later", APP_STORE_URL]:
            self.assertIn(href, parser.links)
        previous = PageParser()
        previous.feed((ROOT / "whats-new/1-4-3/index.html").read_text())
        self.assertIn("../1-4-4/", previous.links)
        self.assertIn("https://enterlocus.com/whats-new/1-4-4/", (ROOT / "sitemap.xml").read_text())

        reference = (ROOT / "reference/locus-asset-format.md").read_text()
        for phrase in ["Complete-package Room/View composition", "viewGroundFloorOffsetMeters",
                       "viewGroundKeepOut", "viewMidgroundVisibility"]:
            self.assertIn(phrase, reference)

    def test_released_1_4_2_keeps_its_article_and_media_coverage(self):
        article = (ROOT / "whats-new/1-4-2/index.html").read_text()
        parser = PageParser()
        parser.feed(article)
        self.assertEqual(parser.h1_count, 1)
        self.assertIn('data-pagefind-body', article)
        for phrase in ["Seats", "look at a spot on the floor", "Back to Seat", "Temporary Spot",
                       "Save as a New Seat", "Smoother View changes", "six Real Objects"]:
            self.assertIn(phrase, article)
        for video_id in ["ZByjd2bkUgs", "XfjIK8FH0lg"]:
            self.assertIn(f'data-youtube-id="{video_id}"', article)
            self.assertIn(f"https://www.youtube.com/watch?v={video_id}", parser.links)
        self.assertEqual(parser.videos, [])
        for poster in ["locus-1.4.2-move-poster.jpg", "locus-1.4.2-transition-poster.jpg"]:
            target = ROOT / "assets/promo" / poster
            self.assertTrue(target.is_file(), target)
            self.assertLess(target.stat().st_size, 400_000)
        self.assertIn("../1-4-3/", parser.links)

    def test_locus_130_gallery_stays_with_its_release_article(self):
        expected = {"night-sky.jpg", "earth-orbit.jpg", "aurora.jpg", "lake-water.jpg", "sunlit-clouds.jpg"}
        self.assertNotIn("assets/promo/locus-1.3/", (ROOT / "index.html").read_text())
        for page in [ROOT / "whats-new/1-3-0/index.html"]:
            parser = PageParser()
            parser.feed(page.read_text())
            images = [image for image in parser.images if "assets/promo/locus-1.3/" in image["src"]]
            self.assertEqual({pathlib.Path(image["src"]).name for image in images}, expected)
            for image in images:
                self.assertEqual((image["width"], image["height"]), ("1280", "720"))
                self.assertTrue(image["alt"].strip())
                self.assertEqual(image["loading"], "lazy")
                target = (page.parent / image["src"]).resolve()
                self.assertTrue(target.is_file(), target)
                self.assertLess(target.stat().st_size, 400_000)

    def test_homepage_faq_and_guide_announce_locus_1_1(self):
        homepage = (ROOT / "index.html").read_text()
        parser = PageParser()
        parser.feed(homepage)

        # Release stories remain in the archive; the homepage leads with Places.
        self.assertIn('id="whats-new"', homepage)
        self.assertIn('href="./whats-new/"', homepage)
        self.assertIn('href="./whats-new/2-0-1/"', homepage)
        self.assertIn('id="places"', homepage)
        self.assertEqual(parser.videos, [])

        faq = (ROOT / "faq" / "index.html").read_text()
        for question in [
            "How do I turn on Room Lights?",
            "How do I rename, favorite, tag, and filter my Places?",
            "How do Browser Favorites and the Start Page work?",
        ]:
            self.assertIn(question, faq)
        self.assertIn("ranges come from the Room", faq)
        self.assertIn("Favorites First", faq)
        self.assertIn("star", faq)

        # Locus Skies is an experimental gallery, linked only from the web
        # guide and FAQ, never from the home page or app-facing copy.
        skies = "https://skies.enterlocus.com/"
        guide = (ROOT / "online-views" / "index.html").read_text()
        self.assertIn(skies, guide)
        self.assertIn(skies, faq)
        self.assertNotIn(skies, homepage)
        self.assertLess(
            guide.index("Only a complete panorama"), guide.index("Browse Locus Skies."))
        self.assertLess(
            guide.index("Browse Locus Skies."), guide.index("Know what to look for"))
        for required in [
            "Experimental",
            "Open full image",
            "experimental playground",
            "added, replaced, and removed without notice",
            "CC BY 4.0",
        ]:
            self.assertIn(required, guide)

    def test_complete_package_v2_is_canonical_public_import(self):
        reference = " ".join((ROOT / "reference" / "locus-asset-format.md").read_text().split())
        for required in [
            "Complete Package v2 — canonical import format",
            "Locus 1.2.1 and later", "public HTTPS URL", ".zip", ".locusplace",
            "locusplace.json", "catalog/destinations/", "catalog/spaces/",
            "catalog/experiences/", "packageID", "contentVersion",
            "minimumAppVersion", "contentHash", "stable IDs", "idempotent",
            "View media and masks", "View and Room sound", "Room animations",
            "video surfaces", "seat groups", "provenance", "supported Experiences",
            "file-inventory agreement", "hashes", "safe canonical paths",
            "resource limits", "capabilities", "fall back",
            "One pure-data capability contract", "sourceImage", "midground",
            "bundled with the app", "Locus Library", "complete public Package v2 ZIP",
            "scripts", "plugins", "dynamic libraries", "executable extensions",
            "future Room and View capabilities", "separate public-import allowlist",
            "minimumAppVersion` to `1.2.1", "terrainEntities",
            "water.waves", "water.shore", "depthLayers", "splat",
            "Use `sound`, not `audio`",
        ]:
            self.assertIn(required, reference)

        for path in [
            ROOT / "package-format" / "index.html",
            ROOT / "create-your-own-place" / "index.html",
            ROOT / "make-a-view" / "index.html",
        ]:
            page = " ".join(path.read_text().split())
            with self.subTest(data_parity_page=path.relative_to(ROOT)):
                self.assertIn("pure-data", page)
                self.assertIn("midground", page)
                self.assertIn("scripts", page)
                self.assertIn("executable extensions", page)

        pages = [
            ROOT / "package-format" / "index.html",
            ROOT / "create-your-own-place" / "index.html",
            ROOT / "make-a-view" / "index.html",
            ROOT / "build-a-room" / "index.html",
            ROOT / "faq" / "index.html",
            ROOT / "tutorials" / "index.html",
            ROOT / "experimental-room-animations" / "index.html",
        ]
        for path in pages:
            page = path.read_text()
            with self.subTest(path=path.relative_to(ROOT)):
                self.assertIn("Package v2", page)
                self.assertIn("compatib", page.lower())

        skill_root = ROOT / ".agents" / "skills" / "build-original-locus-room"
        skill = " ".join(((skill_root / "SKILL.md").read_text() + (skill_root / "references" / "package-v2.md").read_text()).split())
        for required in [
            "canonical feature-complete import format",
            "catalog/spaces/<space-id>/", "stable IDs", "new UUID",
            "pack_locusplace.py", "validate_locusplace.py",
            "https://enterlocus.com/reference/locusplace-format/",
        ]:
            self.assertIn(required, skill)

        guide = (ROOT / "create-your-own-place" / "index.html").read_text()
        for required in [
            "my-room.zip", "space.json", "provenance.json",
            "teleport-points.json", "scene.usdz", "thumbnail.jpg",
            "all five files are required", "displayName", "new UUID",
            "does not generate a thumbnail",
        ]:
            self.assertIn(required, guide)

    def test_view_appearance_controls_are_documented(self):
        guide = (ROOT / "create-your-own-place" / "index.html").read_text()
        reference = (ROOT / "reference" / "locus-asset-format.md").read_text()
        faq = (ROOT / "faq" / "index.html").read_text()
        for field in [
            "initialYawDegrees", "skyGainEV", "exposureEV",
            "horizonPitchDegrees", "colorGrade.contrast",
            "colorGrade.saturation", "directSun",
        ]:
            self.assertIn(field, guide + reference)
        for label in [
            "View Brightness", "Contrast", "Color", "Ambient Light",
            "Add Sunlight", "Sun Position", "Sunlight Strength", "Turn the View",
        ]:
            self.assertIn(label, guide + faq)
        self.assertIn("0.5", guide)
        self.assertIn("2.0", guide)

    def test_studio_skills_and_room_tutorial_use_current_workflow(self):
        for name in ("build-original-locus-room", "build-a-view", "build-a-locus-scene"):
            skill = (ROOT / ".agents" / "skills" / name / "SKILL.md").read_text()
            for term in ("get_workspace", "validate_drop", "submit_update", "drops",
                         "get_feedback", "status=open", "report_progress", "newRevision",
                         "dropList", "capture_comparison", "set_simulation_time",
                         "step_frames", "capture_sequence", "replay_camera_path",
                         "One agent can complete the review", "subagent", "capture_art_review",
                         "Quick", "Standard", "Showcase"):
                self.assertIn(term, skill, name)
        for page in ("tutorials", "make-a-room"):
            lesson = (ROOT / page / "index.html").read_text()
            for seconds in (56, 264, 304):
                self.assertIn(f"zfAaXyF8Pz0&amp;t={seconds}s", lesson)
        studio = (ROOT / "locus-studio/index.html").read_text()
        self.assertIn('href="/assets/video.css"', studio)
        self.assertIn('src="/assets/video.js"', studio)
        self.assertLess(studio.index("</header>"), studio.index('id="morning-drift-video"'))
        self.assertLess(studio.index('id="morning-drift-video"'), studio.index('<nav class="tutorial-toc"'))
        self.assertIn('<a href="#morning-drift-video">Watch the 8-minute Room tutorial</a>', studio)
        studio_film = studio.split('id="morning-drift-video"', 1)[1].split("</figure>", 1)[0]
        for seconds in (56, 264, 304):
            self.assertIn(f"zfAaXyF8Pz0&amp;t={seconds}s", studio_film)

    def test_studio_guide_has_current_controls_and_translations(self):
        guide = (ROOT / "locus-studio/index.html").read_text()
        for label in ("Agent Setup", "Follow Agent", "Add Feedback", "My Workspace",
                      "built-in MCP server", 'id="agents"', 'id="several-agents"', 'id="follow"'):
            self.assertIn(label, guide)
        self.assertLess(guide.index('id="agents"'), guide.index('id="quick-start"'))
        for obsolete in ("Drop Feedback Now", "Add to Round", "latest.json"):
            self.assertNotIn(obsolete, guide)
        for locale in localization.TRANSLATED_LOCALES:
            catalog = localization.load_catalog(ROOT, locale)
            for page in ("index.html", "locus-studio/index.html"):
                with self.subTest(page=page, locale=locale):
                    sources = localization._sources_in_html((ROOT / page).read_text())
                    self.assertEqual([s for s in sources if not localization.has_translation(s, catalog)], [])

    def test_sample_skill_is_public_safe_and_includes_its_tools(self):
        root = ROOT / ".agents" / "skills" / "build-original-locus-room"
        skill = (root / "SKILL.md").read_text()
        reference_texts = [path.read_text() for path in (root / "references").glob("*.md")]
        flat_skill = " ".join((skill + "\n" + "\n".join(reference_texts)).split())
        self.assertTrue(skill.startswith("---\n"))
        self.assertIn("needs no Blender MCP", flat_skill)
        for required in [
            "This public workflow", "professional 3D workflow",
            "Package v2", "macOS", "no provider, API, or paid-service prerequisite",
            "aiGenerated", "aiProvider", "luminaireGroups", "nearTeleportIDs",
            "bakedIndirect.entities", "contentVersion", "anchorXZ",
            "sourceFloorOffset", "locus_room_v2.py", "check_room.py",
            "--current-app-version", "--renders", "Preview in 3D",
            "Hide Desk", "Apple Vision Pro", "not verified",
            "references/package-v2.md", "references/concept-and-brief.md",
            "references/materials-and-export.md", "optional paid generation",
            "ambientAnimations", "may change",
            "Decide what to code, source, or generate",
            "constraint-bound structure and scene orchestration vs. standalone freeform props",
            "programmer art",
            "0.25–0.35 m",
            "weld coincident vertices",
        ]:
            self.assertIn(required, flat_skill)
        for private_detail in ["/Users/", "Dropbox", "Locus Dev"]:
            self.assertNotIn(private_detail, skill)
            for ref_text in reference_texts:
                self.assertNotIn(private_detail, ref_text)
        self.assertEqual(
            (root / "scripts" / "validate_locus_asset.py").read_bytes(),
            (ROOT / "tools" / "validate_locus_asset.py").read_bytes(),
        )
        self.assertEqual(
            (root / "scripts" / "pack_locus_asset.py").read_bytes(),
            (ROOT / "tools" / "pack_locus_asset.py").read_bytes(),
        )
        # The RealityKit binding check is one Swift source shared by both
        # validators; the skill bundles a byte-identical copy beside them.
        for relative in [
            "room_bindings.py",
            "audit_coplanar_surfaces.py",
            "room-bindings/RoomBindings.swift",
            "room-bindings/ValidateRoomBindings.swift",
        ]:
            self.assertEqual(
                (root / "scripts" / relative).read_bytes(),
                (ROOT / "tools" / relative).read_bytes(),
                relative,
            )
        self.assertTrue((root / "scripts" / "locus_room_v2.py").is_file())
        guide = (ROOT / "create-your-own-place" / "index.html").read_text()
        self.assertLess(
            guide.index("Try three complete Rooms"),
            guide.index("Bring your own Room"),
        )
        self.assertIn(
            "https://github.com/EnterLocus/locus-support/tree/main/"
            ".agents/skills/build-original-locus-room",
            guide,
        )
        room_guide = (ROOT / "build-a-room" / "index.html").read_text()
        for required in [
            "Build with an AI assistant",
            "Package v2", "check_room.py", "Preview in 3D",
            "cannot operate a suitable 3D tool", "exported model",
            "It needs no MCP setup of its own", "../locus-studio/#agents",
        ]:
            self.assertIn(required, room_guide)

    def test_3d_choices_match_the_standalone_room_and_view_skills(self):
        chinese = localization.load_catalog(ROOT, "zh-Hans")
        for page, section, skill in [
            ("make-a-room", "build", "build-original-locus-room"),
            ("make-a-view", "advanced", "build-a-view"),
        ]:
            with self.subTest(page=page):
                article = (ROOT / page / "index.html").read_text()
                before, content = article.split(f'id="{section}"', 1)
                content = content.split("</section>", 1)[0]
                self.assertNotIn("3D generation API", before)
                question = "How would you like to make the 3D models?"
                choices = content.split(question, 1)[1].split("</ul>", 1)[0]
                options = re.findall(r"<li>(.*?)</li>", choices)
                self.assertEqual(len(options), 2)
                self.assertIn("Blender", options[0])
                self.assertIn("3D generation API", options[1])
                instructions = (ROOT / ".agents" / "skills" / skill / "SKILL.md").read_text()
                for line in [question, *options]:
                    self.assertIn(line, instructions)
                    self.assertIn(chinese[line], instructions)

    def test_room_workflow_uses_six_reader_steps(self):
        page = (ROOT / "make-a-room" / "index.html").read_text()
        stages = ["concept", "layout", "build", "save", "device", "iterate"]
        positions = [page.index('id="' + stage + '"') for stage in stages]
        self.assertEqual(positions, sorted(positions))
        for stage in stages:
            self.assertIn('href="#' + stage + '"', page)
        self.assertIn("2. Plan the floor and seats (optional)", page)
        self.assertIn("iCloud Drive/Locus", page)
        self.assertIn("Show me the plan", page)
        self.assertIn("Make a floor plan and seat layout", page)
        self.assertNotIn("Draw a floor plan", page)
        # Quick Start, Review modes, five step prompts, then three in the optional Add a TV section.
        self.assertEqual(page.count('<strong class="prompt-label">Prompt for your agent</strong><q>'), 10)
        self.assertLess(page.index('id="start"'), page.index('id="morning-drift-video"'))
        self.assertLess(page.index('id="morning-drift-video"'), page.index('id="review-modes"'))
        self.assertIn('href="#review-modes"', page)
        self.assertIn('../assets/tutorials/morning-drift-modes-day.jpg', page)
        self.assertIn('../assets/tutorials/morning-drift-modes-night.jpg', page)
        self.assertIn("brew install --cask blender enterlocus/tap/locus-studio", re.sub(r"</?span>", "", page))
        self.assertLess(page.index('id="iterate"'), page.index('id="tv"'))
        self.assertIn('href="#tv"', page)
        self.assertIn("Copy them into your agent session and send them to the agent.", page)
        self.assertNotIn("python3 tools/check_room.py", page)
        self.assertNotIn("Blender MCP is not required", page)

    def test_room_tutorial_has_followable_demo_prompts_and_public_routes(self):
        room = (ROOT / "make-a-room" / "index.html").read_text()
        example = (ROOT / "gothic-mountain-library" / "index.html").read_text()
        hub = (ROOT / "tutorials" / "index.html").read_text()
        first_place = (ROOT / "first-place" / "index.html").read_text()

        self.assertIn('href="https://enterlocus.com/make-a-room/"', room)
        for anchor in ["basic", "five-files", "worked-example", "concept", "layout", "build", "device"]:
            self.assertIn(f'id="{anchor}"', room)
        # Studio carries the skills and tools, so nobody needs a clone to start.
        self.assertNotIn("git clone", room)
        self.assertLess(room.index("copy the setup prompt"), room.index('id="worked-example"'))
        self.assertIn("Start a new chat in an empty folder.", room)
        self.assertIn("Other agents work too", room)
        self.assertIn("Generate an interior concept image for a 3D room", room)
        self.assertIn("Build a custom Locus Room from this concept image using the build-original-locus-room skill", room)
        self.assertIn("ask your agent to generate a new one", room)
        self.assertNotIn("Read the complete retained working prompts", room)
        for asset in ["original-concept.jpg", "studio-hero-day.jpg", "studio-desk.jpg", "studio-night.jpg"]:
            self.assertIn(asset, room)
        self.assertIn("Claude Opus 5.6 in Locus Studio", room)
        self.assertIn("The result took five iterations", room)
        self.assertNotIn("Sol 1.1.1", room)
        self.assertNotIn("not proof of the paired Alpine View", room)
        self.assertIn("Direct sunlight does not reach the near reading table", example)
        self.assertIn("iterations-draft1-to-final.jpg", example)

        featured = hub[hub.index('class="tutorial-feature-grid"'):hub.index('</section>', hub.index('class="tutorial-feature-grid"'))]
        self.assertIn('href="../make-a-room/"', featured)
        self.assertIn('href="../first-place/"', featured)
        self.assertNotIn('href="../build-a-view/"', featured)
        self.assertNotIn('href="../online-views/"', featured)
        self.assertLess(hub.index('Supplementary resource'), hub.index('href="../online-views/"'))
        self.assertNotIn("at the left end of the Locus bar", first_place)
        self.assertNotIn("Virtual Space buttons, left to right", first_place)
        settings = first_place[first_place.index('id="settings"'):first_place.index('id="browser"')]
        self.assertNotIn('<strong>Current Place</strong><span>', settings)
        for module in ["Workspace", "Real Objects", "Browser Settings", "Setup &amp; Permissions",
                       "Plans &amp; Purchases", "Help &amp; About"]:
            self.assertIn(f'<strong>{module}</strong>', settings)

    def test_glide_guide_is_connected_and_explains_actual_controls(self):
        page = (ROOT / "glide/index.html").read_text()
        parsed = PageParser()
        parsed.feed(page)
        self.assertIn('https://enterlocus.com/glide/', page)
        for stage in ["start", "gesture", "compass", "toolbar", "settings"]:
            self.assertIn('href="#' + stage + '"', page)
            self.assertIn('id="' + stage + '"', page)
        for setting in ["Presentation", "Speed", "Forward &amp; Back", "Up &amp; Down",
                        "Turn", "Turn interval", "Allow Outside Move"]:
            self.assertIn('<th scope="row">' + setting + '</th>', page)
        self.assertIn("Allow Glide without opening Move.", page)
        self.assertIn("If this is off, open the Move panel before gliding.", page)
        self.assertIn("Glide is on by default", page)
        self.assertIn("Settings → All Settings → Workspace, then scroll down to Glide.", page)
        self.assertIn("Release the pinch to stop.", page)
        self.assertIn('data-youtube-id="i_BRGaZ4Il0"', page)
        self.assertIn("https://www.youtube.com/watch?v=i_BRGaZ4Il0", parsed.links)
        self.assertIn('src="/assets/video.js"', page)
        self.assertIn("https://enterlocus.com/glide/", (ROOT / "sitemap.xml").read_text())
        for entry in ["tutorials/index.html", "first-place/index.html", "whats-new/1-4-6/index.html"]:
            self.assertIn('glide/"', (ROOT / entry).read_text())
        manifest = external_assets.load_manifest()
        urls = {asset['url'] for asset in manifest.values()}
        remote = [image['src'] for image in parsed.images if image['src'].startswith('https://')]
        self.assertEqual(len(remote), 2)
        self.assertTrue(set(remote).issubset(urls))

    def test_refreshed_tutorial_pages_have_complete_localized_catalogs(self):
        import localization

        pages = ["index.html", "tutorials/index.html", "make-a-room/index.html",
                 "gothic-mountain-library/index.html", "first-place/index.html",
                 "tune-your-place/index.html", "glide/index.html",
                 "whats-new/1-4-6/index.html", "make-a-view/index.html",
                 "github-pages-skyboxes/index.html", "online-views/index.html",
                 "recline/index.html", "experimental-mac-virtual-display/index.html",
                 "experimental-room-animations/index.html", "experimental-real-objects/index.html",
                 "create-your-own-place/index.html", "build-a-room/index.html",
                 "package-format/index.html", "asset-rights/index.html",
                 "make-a-black-hole-view/index.html", "hilltop-villa/index.html",
                 "build-a-view/index.html", "add-a-tv/index.html",
                 "make-a-day-night-view/index.html", "tropical-shallow-bay/index.html",
                 "sakura-coast/index.html", "underwater/index.html",
                 "train-across-the-sea/index.html", "personal-catalog/index.html"]
        extracted = localization.extract_sources(ROOT)["pages"]
        for locale in localization.TRANSLATED_LOCALES:
            catalog = localization.load_catalog(ROOT, locale)
            for page in pages:
                with self.subTest(locale=locale, page=page):
                    missing = [source for source in extracted[page]
                               if not localization.has_translation(source, catalog)]
                    self.assertEqual(missing, [])
            for source in extracted['make-a-room/index.html']:
                for identifier in ['reference.png', 'refs/textures', 'locus-support',
                                   'build-original-locus-room', '.locusplace',
                                   'STATUS.json', 'RESULT.md', 'contentVersion', 'pkill', 'PID']:
                    if identifier in source:
                        with self.subTest(locale=locale, identifier=identifier):
                            self.assertIn(identifier, catalog[source])
            self.assertEqual(catalog['CC BY-SA 3.0'], 'CC BY-SA 3.0')

    def test_sample_skill_references_are_portable_and_public_safe(self):
        source = ROOT / ".agents" / "skills" / "build-original-locus-room"
        with tempfile.TemporaryDirectory(prefix="locus-skill-offline-") as directory:
            root = (pathlib.Path(directory) / source.name).resolve()
            shutil.copytree(source, root)
            links_checked = 0
            for path in root.rglob("*.md"):
                content = path.read_text()
                with self.subTest(path=path.relative_to(root)):
                    for private_detail in [
                        "/Users/", "Dropbox", "Locus Dev", "model-preview/",
                        "--simulator-head-pose",
                    ]:
                        self.assertNotIn(private_detail, content)
                    self.assertNotRegex(
                        content, r"github\.com/EnterLocus/locus(?:/|[)#\s]|$)"
                    )
                targets = re.findall(r"\[[^\]]+\]\(([^)]+)\)", content)
                targets += re.findall(
                    r"`((?:references|scripts)/[^`\s]+|\.\./SKILL\.md)`", content
                )
                for target in targets:
                    parsed = urllib.parse.urlsplit(target)
                    if parsed.scheme or parsed.netloc or not parsed.path:
                        continue
                    resolved = (path.parent / urllib.parse.unquote(parsed.path)).resolve()
                    with self.subTest(path=path.relative_to(root), target=target):
                        self.assertTrue(resolved.is_relative_to(root), target)
                        self.assertTrue(resolved.is_file(), target)
                    links_checked += 1
            self.assertGreater(links_checked, 0)

    def test_sample_skill_scaffolds_packs_and_validates_a_lit_room(self):
        root = ROOT / ".agents" / "skills" / "build-original-locus-room"
        scaffold = root / "scripts" / "scaffold_locus_room.py"
        packer = root / "scripts" / "pack_locus_asset.py"
        validator = root / "scripts" / "validate_locus_asset.py"
        interface = (root / "references" / "room-interface.md").read_text()
        design = (root / "references" / "design-language.md").read_text()
        package_v2 = (root / "references" / "package-v2.md").read_text()
        materials = (root / "references" / "materials-and-export.md").read_text()
        for required in [
            "One-seat Room v3 example", "Three glazed sides",
            "emissive fixture bodies", "Exact delivery gates",
            "valid USDZ may still contain opaque glass",
            "seatWorldZ - boundsMinZ", "place the visitor under a lamp",
        ]:
            self.assertIn(required, interface)
        for required in [
            "quiet contemporary pavilion", "three glazed sides",
            "visibly on whenever its Locus control is enabled",
        ]:
            self.assertIn(required, design)
        for required in [
            "locus_room_v2.py", "sourceFloorOffset", "convert-points",
            "tools/check_room.py", "--renders", "contact sheet",
        ]:
            self.assertIn(required, package_v2)
        for required in [
            "back-face culled", "packed ORM", "zero-thickness desktop",
            "terrain base", "cyclorama", "RealityKit",
        ]:
            self.assertIn(required, materials)
        concept = (root / "references" / "concept-and-brief.md").read_text()
        self.assertIn("Separate Room architecture from outdoor View scenery", concept)

        with tempfile.TemporaryDirectory(prefix="locus-public-skill-test-") as directory:
            temporary = pathlib.Path(directory)
            with zipfile.ZipFile(external_fixture("examples/atrium-loft-room.zip")) as archive:
                scene = temporary / "source.usdz"
                thumbnail = temporary / "source.jpg"
                scene.write_bytes(archive.read("scene.usdz"))
                thumbnail.write_bytes(archive.read("thumbnail.jpg"))

            room = temporary / "room"
            archive = temporary / "room.zip"
            result = subprocess.run([
                sys.executable, str(scaffold), str(room),
                "--scene", str(scene),
                "--thumbnail", str(thumbnail),
                "--display-name", "Skill Fixture Pavilion",
                "--caption", "A one-seat packaging fixture.",
                "--creator", "EnterLocus.com",
                "--requested-credit", "Locus",
                "--modification-notes", "Test metadata around an existing public fixture.",
                "--ai-provider", "OpenAI Codex",
                "--license-id", "LicenseRef-EnterLocus-Proprietary",
                "--license-name", "EnterLocus proprietary asset license",
                "--license-url", "https://enterlocus.com/asset-rights/",
                "--seat-id", "ground-work-desk",
                "--seat-title", "Work Seat",
                "--wall-entity", "Rear_Plaster_Wall",
                "--roof-entity", "Floating_Roof",
                "--desk-entity", "Ground_Work_Desk_Top",
                "--light-id", "ground-work-pendant",
                "--light-name", "Ground Work Pendant",
                "--light-body", "Work_Pendant_Glow",
                "--light-anchor", "Work_Pendant_Glow",
            ], check=False, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(
                {path.name for path in room.iterdir()},
                {"space.json", "provenance.json", "teleport-points.json",
                 "scene.usdz", "thumbnail.jpg"},
            )
            metadata = json.loads((room / "space.json").read_text())
            self.assertEqual(metadata["formatVersion"], 2)
            self.assertEqual(len(metadata["lighting"]["luminaireGroups"]), 1)
            self.assertNotIn("nearTeleportIDs", metadata["lighting"]["luminaireGroups"][0])

            # Re-run the public scaffolder with explicit v5 author roles.
            command = result.args + [
                "--light-direction", "0.6", "-0.8", "0",
                "--softened-reflection-entity", "Rear_Plaster_Wall",
                "--ui-fade-entity", "Ground_Work_Desk_Top",
            ]
            room = temporary / "room-v5"
            command[2] = str(room)
            authored = subprocess.run(command, capture_output=True, text=True)
            self.assertEqual(authored.returncode, 0, authored.stderr)
            metadata = json.loads((room / "space.json").read_text())
            self.assertEqual(metadata["formatVersion"], 5)
            self.assertEqual(metadata["rendering"], {
                "softenedReflectionEntities": ["Rear_Plaster_Wall"],
                "uiFadeEntities": ["Ground_Work_Desk_Top"],
            })
            self.assertEqual(metadata["lighting"]["luminaireGroups"][0]["proxy"]["direction"], [0.6, -0.8, 0])

            packed = subprocess.run(
                [sys.executable, str(packer), str(room), str(archive)],
                check=False, capture_output=True, text=True,
            )
            self.assertEqual(packed.returncode, 0, packed.stderr)
            checked = subprocess.run(
                [sys.executable, str(validator), str(archive), "--json"],
                check=False, capture_output=True, text=True,
            )
            self.assertEqual(checked.returncode, 0, checked.stderr)
            self.assertEqual(json.loads(checked.stdout), {
                "displayName": "Skill Fixture Pavilion",
                "kind": "room",
                "seats": 1,
            })

    def test_three_demo_rooms_are_flat_pinned_current_and_valid(self):
        expected = {
            "atrium-loft-room.zip": {
                "display_name": "Atrium Loft",
                "size": 10_091_485,
                "sha256": "9e448784ffe8814729b3eab5407173ed352b6dc1ca8d7451ee725c4fd6b74bf4",
                "seats": 2,
                "light_groups": 2,
            },
            "courtyard-gallery-room.zip": {
                "display_name": "Courtyard Gallery",
                "size": 10_670_375,
                "sha256": "6981d3e796d7844383aead0d842f3eb6cda6b88014cd4e87f9856875c3854fa3",
                "seats": 3,
                "light_groups": 3,
            },
            "horizon-atelier-room.zip": {
                "display_name": "Horizon Atelier",
                "size": 12_897_149,
                "sha256": "cda45e58f29762a2e3a9eb44a2a3a1a824c33ec9e70531ef9fa33a7ecfa1bde9",
                "seats": 3,
                "light_groups": 5,
            },
        }
        readme = (ROOT / "examples" / "README.md").read_text()
        for filename, details in expected.items():
            demo = external_fixture("examples/" + filename)
            with self.subTest(filename=filename):
                self.assertEqual(demo.stat().st_size, details["size"])
                self.assertEqual(
                    hashlib.sha256(demo.read_bytes()).hexdigest(),
                    details["sha256"],
                )
                self.assertIn(filename, readme)
                self.assertIn(details["sha256"], readme)
                with zipfile.ZipFile(demo) as archive:
                    self.assertEqual(set(archive.namelist()), {
                        "space.json", "provenance.json", "teleport-points.json",
                        "scene.usdz", "thumbnail.jpg",
                    })
                    room = json.loads(archive.read("space.json"))
                    teleports = json.loads(archive.read("teleport-points.json"))
                    provenance = json.loads(archive.read("provenance.json"))
                    self.assertEqual(room["formatVersion"], 5)
                    self.assertEqual(set(room["rendering"]), {
                        "softenedReflectionEntities", "uiFadeEntities",
                    })
                    for names in room["rendering"].values():
                        self.assertTrue(names)
                        self.assertEqual(len(names), len(set(names)))
                    for group in room["lighting"]["luminaireGroups"]:
                        proxies = group.get("proxies", [group["proxy"]] if "proxy" in group else [])
                        for proxy in proxies:
                            if proxy["type"] == "spot":
                                direction = proxy["direction"]
                                self.assertEqual(len(direction), 3)
                                self.assertAlmostEqual(sum(v * v for v in direction), 1, places=5)
                    self.assertEqual(room["displayName"], details["display_name"])
                    self.assertNotIn("id", room)
                    self.assertEqual(len(teleports["points"]), details["seats"])
                    self.assertEqual(
                        len(room["lighting"]["luminaireGroups"]),
                        details["light_groups"],
                    )
                    self.assertEqual(
                        room["lighting"]["bakedIndirect"]["entities"],
                        ["Locus_BakedIndirect"],
                    )
                    self.assertTrue(provenance["aiGenerated"])
                    self.assertEqual(
                        provenance["license"]["identifier"],
                        "CC-BY-4.0",
                    )
                    self.assertEqual(
                        provenance["license"]["url"],
                        "https://creativecommons.org/licenses/by/4.0/",
                    )
                    self.assertEqual(
                        provenance["sourcePageURL"],
                        "https://enterlocus.com/asset-rights/",
                    )
                    self.assertEqual(
                        provenance["requestedCredit"],
                        f'{details["display_name"]} by EnterLocus.com',
                    )
                    self.assertIn(
                        "Embedded Poly Haven texture files retain CC0 1.0",
                        provenance["modificationNotes"],
                    )
                result = subprocess.run(
                    [sys.executable, str(ROOT / "tools" / "validate_locus_asset.py"), str(demo)],
                    check=False, capture_output=True, text=True,
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn(
                    f'VALID: room "{details["display_name"]}"',
                    result.stdout,
                )

        self.assertEqual(
            external_fixture("examples/demo-room.zip").read_bytes(),
            external_fixture("examples/atrium-loft-room.zip").read_bytes(),
        )
        for page in [
            ROOT / "build-a-room" / "index.html",
            ROOT / "create-your-own-place" / "index.html",
            ROOT / "package-format" / "index.html",
        ]:
            text = page.read_text()
            self.assertIn("Package v2", text)
            self.assertIn("historical", text.lower())
            self.assertNotIn("1.1.0 builds (1–3)", text)
            for filename in expected:
                release = "https://github.com/EnterLocus/locus-support/releases/download/site-downloads-2026-11-05/"
                self.assertIn(release + filename, text)
                self.assertIn(
                    release + "legacy-" + filename, text,
                )

    def test_free_animation_sample_is_pinned_complete_and_clearly_labeled(self):
        filename = "cloud-fan-pavilion.locusplace"
        demo = external_fixture("examples/" + filename)
        self.assertEqual(demo.stat().st_size, 22_181_369)
        self.assertEqual(
            hashlib.sha256(demo.read_bytes()).hexdigest(),
            "db170fb09c6cd71a76e850524da1395c7f47b2490fa0c90933fb6f10b2683f2b",
        )
        with zipfile.ZipFile(demo) as archive:
            self.assertEqual(set(archive.namelist()), {
                "locusplace.json",
                "catalog/spaces/space.cloud-fan-pavilion/provenance.json",
                "catalog/spaces/space.cloud-fan-pavilion/scene.usdz",
                "catalog/spaces/space.cloud-fan-pavilion/space.json",
                "catalog/spaces/space.cloud-fan-pavilion/teleport-points.json",
                "catalog/spaces/space.cloud-fan-pavilion/thumbnail.jpg",
            })
            package = json.loads(archive.read("locusplace.json"))
            root = "catalog/spaces/space.cloud-fan-pavilion/"
            room = json.loads(archive.read(root + "space.json"))
            provenance = json.loads(archive.read(root + "provenance.json"))
            for entry in package["files"]:
                payload = archive.read(entry["path"])
                self.assertEqual(len(payload), entry["byteCount"])
                self.assertEqual(
                    hashlib.sha256(payload).hexdigest(), entry["sha256"]
                )
        self.assertEqual(package["formatVersion"], 1)
        self.assertEqual(package["packageID"], "space.cloud-fan-pavilion")
        self.assertEqual(package["contentVersion"], "1.0.1")
        self.assertEqual(package["minimumAppVersion"], "1.1.1")
        self.assertEqual(package["contents"]["spaceIDs"], ["space.cloud-fan-pavilion"])
        self.assertEqual(room["formatVersion"], 2)
        self.assertEqual(room["title"], "Cloud Fan Pavilion")
        self.assertEqual(
            [animation["id"] for animation in room["ambientAnimations"]],
            ["plant-breeze"],
        )
        self.assertEqual(
            room["ambientAnimations"][0]["defaultIntervalRangeSeconds"],
            [0, 0],
        )
        self.assertEqual(room["ambientAnimations"][0]["speedRange"], [0.5, 1.5])
        self.assertNotIn("license", provenance)
        self.assertEqual(
            provenance["rights"]["url"],
            "https://enterlocus.com/asset-rights/",
        )
        self.assertIn(
            "All rights reserved for original components",
            provenance["rights"]["statement"],
        )
        self.assertEqual(
            provenance["sourcePageURL"],
            "https://polyhaven.com/",
        )
        self.assertEqual(
            provenance["requestedCredit"],
            "Locus; Poly Haven texture artists Rob Tuytel, Charlotte Baglioni and Dario Barresi",
        )
        self.assertIn(
            "Poly Haven plywood, laminate_floor_02 and white_plaster_02 CC0 textures",
            provenance["modificationNotes"],
        )

        page = (ROOT / "experimental-room-animations" / "index.html").read_text()
        for required in [
            "All animation features shown here are experimental",
            "experimental speed and interval settings",
            "Room motion",
            "Motion → Room",
            "Cloud Fan Pavilion", "Plant Breeze", "0–0", "may change",
            "historical",
            "https://github.com/EnterLocus/locus-support/releases/download/"
            f"site-downloads-2026-11-05/{filename}",
            "reserved-rights statement",
            "Embedded Poly Haven textures retain CC0 1.0",
        ]:
            self.assertIn(required, page)
        for path in [
            ROOT / "README.md",
            ROOT / "LICENSE.md",
            ROOT / "examples" / "README.md",
            ROOT / "package-format" / "index.html",
            ROOT / "create-your-own-place" / "index.html",
            ROOT / "build-a-room" / "index.html",
            ROOT / "reference" / "locus-asset-format.md",
            ROOT / ".agents" / "skills" / "build-original-locus-room" / "SKILL.md",
            ROOT / ".agents" / "skills" / "build-original-locus-room" / "references" / "room-interface.md",
        ]:
            with self.subTest(path=path.relative_to(ROOT)):
                text = path.read_text()
                self.assertIn("experimental", text.lower())

        sitemap = (ROOT / "sitemap.xml").read_text()
        self.assertIn(
            "https://enterlocus.com/experimental-room-animations/",
            sitemap,
        )

    def test_room_guide_is_tool_agnostic_and_documents_runtime_contracts(self):
        guide = (ROOT / "build-a-room" / "index.html").read_text()
        for required in [
            "professional tools you already know", "does not prescribe",
            "meter-scale", "+Y up", "-Z as forward", "viewOpenings",
            "anchorXZ", "sourceFloorOffset", "wallEntities", "roofEntities",
            "deskEntitiesByTeleportID", "luminaireGroups", "nearTeleportIDs",
            "bakedIndirect.entities", "2^overallEV", "12 authored proxies",
            "4 active proxies", "1 shadow-casting proxy", "10,000 lumens",
            "-4…+1 EV", "every seat on Apple Vision Pro",
            "Experimental ambient animations", "ambientAnimations",
            "0–0", "may change",
        ]:
            self.assertIn(required, guide)
        for modeling_instruction in ["Blender MCP", "Create original geometry"]:
            self.assertNotIn(modeling_instruction, guide)

    def test_locus_130_complete_package_profiles_are_public(self):
        reference = (ROOT / "reference" / "locus-asset-format.md").read_text()
        for term in [
            "Locus 1.3.0 View effects and orbital profiles",
            "locus.view.water.v1", "locus.room.water.v1",
            "locus.view.clouds.v1", "locus.view.sun-path.v1",
            "locus.view.fireflies.v1", "locus.view.celestial-sky.v1",
            "locus.view.near-orbit.v2", "locus.view.gpu-texture.v2",
            "locus.view.sky.milky-way-map.v1", "sky.moon",
            "flat `view.json` ZIP does not grow these", "gpuTextures",
        ]:
            self.assertIn(term, reference)

        for name in [
            "view-celestial-v1.schema.json", "view-celestial-v2.schema.json",
            "view-near-orbit-v1.schema.json", "view-near-orbit-v2.schema.json",
        ]:
            schema = json.loads((ROOT / "schemas" / name).read_text())
            self.assertEqual(schema["$schema"], "https://json-schema.org/draft/2020-12/schema")
            self.assertEqual(schema["$id"], f"https://enterlocus.com/schemas/{name}")

        for name in ["view-celestial-v1.schema.json", "view-celestial-v2.schema.json"]:
            schema = json.loads((ROOT / "schemas" / name).read_text())
            for field in [
                "cloudHeightRatio", "cloudDriftRatio", "cloudShadowStrength",
                "cloudEvolution", "cloudEvolutionPeriodSeconds",
            ]:
                self.assertIn(field, schema["properties"])

        landing = (ROOT / "package-format" / "index.html").read_text()
        for path in [
            "schemas/view-celestial-v2.schema.json",
            "schemas/view-near-orbit-v2.schema.json",
        ]:
            self.assertIn(path, landing)

    def test_asset_rights_page_matches_first_party_provenance(self):
        rights = (ROOT / "asset-rights" / "index.html").read_text()
        for term in [
            "Apache-2.0", "Apache License 2.0", "CC-BY-4.0",
            "Creative Commons Attribution 4.0 International",
            "LicenseRef-EnterLocus-Proprietary", "EnterLocus.com",
            "Laminate Floor 02", "Charlotte Baglioni", "Dario Barresi",
            "Plywood", "White Plaster 02", "Rob Tuytel", "CC0 1.0",
            "names, logos, app icons", "private app source",
            "AI disclosure", "aiGenerated", "aiProvider",
            "Cloud Fan Pavilion animation sample", "animation artwork",
            "experimental-animation-demo-notices",
        ]:
            self.assertIn(term, rights)
        for source in [
            "https://polyhaven.com/a/laminate_floor_02",
            "https://polyhaven.com/a/plywood",
            "https://polyhaven.com/a/white_plaster_02",
            "https://polyhaven.com/license",
            "https://creativecommons.org/licenses/by/4.0/",
            "https://www.apache.org/licenses/LICENSE-2.0",
        ]:
            self.assertIn(source, rights)
        schema = json.loads((ROOT / "schemas" / "provenance-v1.schema.json").read_text())
        self.assertEqual(
            schema["$id"], "https://enterlocus.com/schemas/provenance-v1.schema.json"
        )
        self.assertNotIn("license", schema["required"])
        self.assertIn("rights", schema["properties"])
        rights_choice = schema["allOf"][0]["oneOf"]
        self.assertEqual(
            {choice["required"][0] for choice in rights_choice},
            {"license", "rights"},
        )
        self.assertIn("https://enterlocus.com/asset-rights/", (
            ROOT / "sitemap.xml"
        ).read_text())



class PublicRoomBindingTests(unittest.TestCase):
    def make_room(self, root, layers):
        with zipfile.ZipFile(external_fixture("examples/atrium-loft-room.zip")) as source:
            files = {name: source.read(name) for name in source.namelist()}
        manifest = json.loads(files["space.json"])
        for key in ["spatialAdaptation", "lighting", "ambientAnimations", "rendering"]:
            manifest.pop(key, None)
        files["space.json"] = json.dumps(manifest).encode()
        model = io.BytesIO()
        with zipfile.ZipFile(model, "w") as output:
            for name, data in layers.items():
                info = zipfile.ZipInfo(name)
                padding = (-(model.tell() + 30 + len(name.encode()) + 4)) % 64
                info.extra = struct.pack("<HH", 0xFFFF, padding) + bytes(padding)
                output.writestr(info, data)
        files["scene.usdz"] = model.getvalue()
        archive = root / "room.zip"
        with zipfile.ZipFile(archive, "w") as output:
            for name, data in files.items():
                output.writestr(name, data)
        return archive

    def validate(self, archive):
        return subprocess.run([sys.executable, str(ROOT / "tools/validate_locus_asset.py"),
                               str(archive)], capture_output=True, text=True)

    def test_actual_entity_budget_applies_without_author_quality_metadata(self):
        with tempfile.TemporaryDirectory() as directory:
            root = pathlib.Path(directory)
            header = '#usda 1.0\n(defaultPrim = "Root"\n upAxis = "Y"\n metersPerUnit = 1)\n'
            valid = (header + 'def Xform "Root" {\n def Cube "Box" {\n  double size = 1\n }\n}').encode()
            result = self.validate(self.make_room(root, {"root.usda": valid}))
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            excessive = (header + 'def Xform "Root" {\n' + ''.join(
                f'def Xform "Node_{i}" {{}}\n' for i in range(100_000)) + '}').encode()
            result = self.validate(self.make_room(root, {"root.usda": excessive}))
            self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
            self.assertIn("exceeds model budget", result.stderr)

    def test_embedded_texture_dimension_limit_is_16384(self):
        with tempfile.TemporaryDirectory() as directory:
            root = pathlib.Path(directory)
            model = b'#usda 1.0\n(defaultPrim = "Root"\n upAxis = "Y"\n metersPerUnit = 1)\ndef Cube "Root" {\n double size = 1\n}'
            for width, expected in [(16_384, 0), (16_385, 2)]:
                with self.subTest(width=width):
                    result = self.validate(self.make_room(root, {"root.usda": model, "texture.png": solid_png(width)}))
                    self.assertEqual(result.returncode, expected, result.stdout + result.stderr)
                    if expected:
                        self.assertIn("image exceeds dimension or pixel limit", result.stderr)

    def test_standalone_validator_rejects_nested_object_mesh_name_collision(self):
        with tempfile.TemporaryDirectory() as directory:
            root = pathlib.Path(directory)
            tool = root / "validate_locus_asset.py"
            for name in ["validate_locus_asset.py", "content_localization.py", "point_lights.py", "package_sound.py", "room_bindings.py"]:
                shutil.copyfile(ROOT / "tools" / name, root / name)
            shutil.copytree(ROOT / "tools" / "room-bindings", root / "room-bindings")
            with zipfile.ZipFile(external_fixture("examples/atrium-loft-room.zip")) as source:
                files = {name: source.read(name) for name in source.namelist()}
            manifest = json.loads(files["space.json"])
            manifest["formatVersion"] = 5
            for key in ["spatialAdaptation", "lighting", "ambientAnimations"]:
                manifest.pop(key, None)
            manifest["rendering"] = {"softenedReflectionEntities": [], "uiFadeEntities": ["Cup"]}
            files["space.json"] = json.dumps(manifest).encode()
            usda = b'''#usda 1.0
(defaultPrim = "Root"
 upAxis = "Y"
 metersPerUnit = 1)
def Xform "Root" {
 def Xform "Cup" {
  def Cube "Cup" {
   double size = 1
  }
 }
}
'''
            model = io.BytesIO()
            with zipfile.ZipFile(model, "w") as output:
                info = zipfile.ZipInfo("root.usda")
                info.extra = struct.pack("<HH", 0xFFFF, 21) + bytes(21)
                output.writestr(info, usda)
            files["scene.usdz"] = model.getvalue()
            archive = root / "duplicate.zip"
            with zipfile.ZipFile(archive, "w") as output:
                for name, data in files.items():
                    output.writestr(name, data)
            result = subprocess.run([sys.executable, str(tool), str(archive)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
            self.assertIn("Cup", result.stderr)
            self.assertIn("not uniquely named", result.stderr)

    def test_standalone_download_rejects_missing_reference_and_packer_leaves_no_zip(self):
        with tempfile.TemporaryDirectory() as folder:
            root = pathlib.Path(folder)
            for tool in ["validate_locus_asset.py", "pack_locus_asset.py", "content_localization.py", "point_lights.py", "package_sound.py", "room_bindings.py"]:
                shutil.copyfile(ROOT / "tools" / tool, root / tool)
            shutil.copytree(ROOT / "tools" / "room-bindings", root / "room-bindings")
            source = root / "room"
            source.mkdir()
            with zipfile.ZipFile(external_fixture("examples/atrium-loft-room.zip")) as archive:
                archive.extractall(source)
            manifest = json.loads((source / "space.json").read_text())
            manifest["formatVersion"] = 5
            manifest["rendering"] = {"softenedReflectionEntities": [], "uiFadeEntities": ["Missing_Model_Entity"]}
            (source / "space.json").write_text(json.dumps(manifest))
            output = root / "rejected.zip"
            result = subprocess.run([sys.executable, str(root / "pack_locus_asset.py"), str(source), str(output)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
            self.assertIn("Missing_Model_Entity", result.stderr)
            self.assertIn("was not found", result.stderr)
            self.assertFalse(output.exists())
            self.assertFalse(list(root.glob(".*.packing-*")))

    def test_public_specs_cover_145_to_150_view_and_room_capabilities(self):
        complete = (ROOT / "reference" / "locusplace-format.md").read_text()
        fields = (ROOT / "reference" / "locus-asset-format.md").read_text()
        for token in [
            "midground.skyEntities", "midground.textureFlow", "midground.flowingWater",
            "shore", "environment.sunPath", "panoramaBlend", "media.dayNight",
            "tvs", "viewGroundFootprint", "textureFlow", "flowingWater",
        ]:
            with self.subTest(doc="locusplace-format.md", token=token):
                self.assertIn(token, complete)
        for token in [
            "locus.view.midground.sky-anchor.v1",
            "locus.view.midground.texture-flow.v1",
            "locus.view.midground.flowing-water.v1",
            "locus.view.water.surf.v1",
            "locus.view.water.surf.wet-band.v1",
            "locus.view.water.surf.panorama-blend.v1",
            "locus.view.sun-path.day-night.v1",
            "locus.view.sun-path.panorama-blend.v1",
            "locus.view.media.day-night.v1",
            "locus.room.view-ground-footprint.v1",
            "locus.room.view-ground-footprint-height.v1",
            "locus.room.texture-flow.v1",
            "locus.room.flowing-water.v1",
            "locus.room.tv.v1",
            "formatVersion: 11", "formatVersion: 12", "formatVersion: 13",
        ]:
            with self.subTest(doc="locus-asset-format.md", token=token):
                self.assertIn(token, fields)


if __name__ == "__main__":
    unittest.main()
