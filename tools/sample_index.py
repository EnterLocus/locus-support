#!/usr/bin/env python3
"""Find a published sample by the field it uses.

`data/sample-index.json` lists every Room, View and Scene that can be
downloaded from the Gallery, and the generated samples in `examples/`, with the
manifest fields each one uses.

    python3 tools/sample_index.py --find cloudSea
    python3 tools/sample_index.py --find fireworks --kind scene
    python3 tools/sample_index.py --get scene.example-lantern-night --to samples

`--get` downloads one sample, compares its SHA-256 and unpacks it into a new
folder. Maintainers: `--write` reads the manifests over the network after the
Gallery changed, and `--check` compares the index with the Gallery data offline.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import io
import json
from pathlib import Path
import sys
from urllib.request import Request, urlopen
import zipfile

ROOT = Path(__file__).resolve().parents[1]
INDEX = ROOT / 'data' / 'sample-index.json'
PLACES = ROOT / 'data' / 'place-examples.json'
SCENES = ROOT / 'data' / 'gallery-scenes.json'
MANIFESTS = {'space.json': 'room', 'destination.json': 'view', 'scene.json': 'scene'}
SCENE_LICENSE = 'LicenseRef-EnterLocus-Example'
AGENT = {'User-Agent': 'locus-sample-index'}
MAXIMUM_BYTES = 2_000_000_000
# Samples a script writes on this computer. No download is needed.
GENERATED = (
    ('examples/media-room/build_media_room.py', 'python3 examples/media-room/build_media_room.py OUTPUT'),
    ('examples/locusplace/build_underwater_place.py',
     'python3 examples/locusplace/build_underwater_place.py OUTPUT'),
    ('examples/locusplace/build_feature_samples.py',
     'python3 examples/locusplace/build_feature_samples.py OUTPUT'),
    ('examples/locusplace/decor-lights-scene/src', None),
    ('examples/locusplace/weather-show-scene/src', None),
)


class RemoteFile(io.RawIOBase):
    """Enough of a file for zipfile to read a few members of a large package."""

    def __init__(self, url, size):
        self.url, self.size, self.at = url, size, 0
        self.tail_at = max(0, size - 262_144)
        self.tail = self._range(self.tail_at, size)

    def _range(self, start, end):
        if start >= end:
            return b''
        request = Request(self.url, headers={**AGENT, 'Range': f'bytes={start}-{end - 1}'})
        with urlopen(request, timeout=60) as response:
            if response.status != 206:
                raise ValueError(f'{self.url} did not answer a range request')
            return response.read()

    def readable(self):
        return True

    def seekable(self):
        return True

    def tell(self):
        return self.at

    def seek(self, offset, whence=0):
        self.at = (0, self.at, self.size)[whence] + offset
        return self.at

    def read(self, count=-1):
        start = self.at
        self.at = self.size if count < 0 else min(self.size, start + count)
        if start >= self.tail_at:
            return self.tail[start - self.tail_at:self.at - self.tail_at]
        return self._range(start, self.at)


def fields(value, prefix='', found=None):
    """Every field path in a manifest. `[]` is a list item, `<id>` a name the author chose."""
    found = set() if found is None else found
    if isinstance(value, dict):
        named = prefix.rsplit('.', 1)[-1] in ('lightsByID', 'roomInteractiveStates', 'localizedTitles')
        for key, child in value.items():
            path = (prefix + '.' if prefix else '') + ('<id>' if named else key)
            found.add(path)
            if key != 'localizations':
                fields(child, path, found)
    elif isinstance(value, list):
        for child in value:
            if isinstance(child, (dict, list)):
                fields(child, prefix + '[]', found)
    return found


def manifests(read, names):
    """(kind, manifest) of each Room, View and Scene among an archive's or folder's files."""
    return [(MANIFESTS[name.rsplit('/', 1)[-1]], json.loads(read(name))) for name in sorted(names)
            if name.startswith('catalog/') and name.rsplit('/', 1)[-1] in MANIFESTS]


def published():
    """Every downloadable Gallery sample, without the fields it uses."""
    samples = []
    for example in json.loads(PLACES.read_text(encoding='utf-8'))['examples']:
        package = example['package']
        sample = {'id': example['packageID'], 'kind': example['kind'], 'title': example['title'],
                  'license': example['license']}
        sample.update({key: package[key] for key in ('minimumAppVersion', 'url', 'byteCount', 'sha256')})
        if example.get('source'):
            sample['source'] = {key: example['source'][key] for key in ('url', 'byteCount', 'sha256')}
        samples.append(sample)
    for scene in json.loads(SCENES.read_text(encoding='utf-8'))['scenes']:
        if scene.get('download'):
            sample = {'id': scene['exampleID'], 'kind': 'scene', 'title': scene['title'], 'license': SCENE_LICENSE}
            sample.update({key: scene['download'][key]
                           for key in ('minimumAppVersion', 'url', 'byteCount', 'sha256')})
            sample.update(room=scene['roomID'], view=scene['viewID'])
            samples.append(sample)
    return samples


def generated():
    """The samples in examples/, read from their source folder or by running their script."""
    import subprocess
    import tempfile
    samples = []
    for path, build in GENERATED:
        found = []
        if build is None:
            base = ROOT / path
            names = [str(file.relative_to(base)) for file in base.rglob('*.json')]
            found = manifests(lambda name: (base / name).read_text(encoding='utf-8'), names)
            floor = json.loads((base / 'locusplace.json').read_text(encoding='utf-8'))['minimumAppVersion']
            found = [(kind, value, floor) for kind, value in found]
        else:
            with tempfile.TemporaryDirectory() as folder:
                output = Path(folder) / 'out'
                subprocess.run([sys.executable, str(ROOT / path), str(output)], check=True,
                               stdout=subprocess.DEVNULL)
                archives = sorted(output.rglob('*.locusplace'))
                for archive in archives:
                    with zipfile.ZipFile(archive) as package:
                        floor = json.loads(package.read('locusplace.json'))['minimumAppVersion']
                        found += [(kind, value, floor)
                                  for kind, value in manifests(package.read, package.namelist())]
                if not archives:
                    for envelope in sorted(output.rglob('locusplace.json')):
                        floor = json.loads(envelope.read_text(encoding='utf-8'))['minimumAppVersion']
                        base = envelope.parent
                        names = [str(file.relative_to(base)) for file in base.rglob('*.json')]
                        found += [(kind, value, floor) for kind, value in manifests(
                            lambda name: (base / name).read_text(encoding='utf-8'), names)]
        for kind, value, floor in found:
            samples.append(({'id': value['id'], 'kind': kind, 'title': value['title'], 'license': 'Apache-2.0',
                             'minimumAppVersion': floor, 'path': path, **({'build': build} if build else {})},
                            fields(value)))
    return samples


def write():
    def read(sample):
        with zipfile.ZipFile(RemoteFile(sample['url'], sample['byteCount'])) as package:
            for kind, value in manifests(package.read, package.namelist()):
                if kind == sample['kind']:
                    return sample, fields(value)
        raise ValueError(f'{sample["id"]} has no {sample["kind"]} manifest')

    with ThreadPoolExecutor(12) as pool:
        samples = list(pool.map(read, published()))
    samples += generated()
    used = {kind: {} for kind in MANIFESTS.values()}
    for sample, paths in samples:
        for path in paths:
            used[sample['kind']].setdefault(path, []).append(sample['id'])
    index = {'formatVersion': 1, 'samples': [sample for sample, _ in samples],
             'fields': {kind: {path: sorted(ids) for path, ids in sorted(paths.items())}
                        for kind, paths in used.items()}}
    # One sample or field per line keeps the file searchable and its changes readable.
    lines = ['{"formatVersion": 1,', '"samples": [']
    lines.append(',\n'.join(json.dumps(sample, ensure_ascii=False) for sample in index['samples']))
    lines.append('],\n"fields": {')
    lines.append(',\n'.join(
        f'{json.dumps(kind)}: {{\n' + ',\n'.join(f'{json.dumps(path)}: {json.dumps(ids)}'
                                                for path, ids in paths.items()) + '\n}'
        for kind, paths in index['fields'].items()))
    lines.append('}}')
    INDEX.write_text('\n'.join(lines) + '\n', encoding='utf-8')
    return index


def load():
    return json.loads(INDEX.read_text(encoding='utf-8'))


def check(index):
    """Problems that mean the index no longer matches the Gallery data in this checkout."""
    listed = {sample['id']: sample for sample in index['samples']}
    problems = [f'missing or out of date: {sample["id"]}' for sample in published()
                if listed.get(sample['id']) != sample]
    expected = {sample['id'] for sample in published()}
    problems += [f'no longer offered: {identifier}' for identifier, sample in listed.items()
                 if 'url' in sample and identifier not in expected]
    problems += [f'missing file: {sample["path"]}' for sample in listed.values()
                 if 'path' in sample and not (ROOT / sample['path']).exists()]
    return problems


def find(index, text, kind=None):
    """{sample id: matching fields} for fields that contain the text."""
    found = {}
    for sample_kind, paths in index['fields'].items():
        if kind in (None, sample_kind):
            for path, ids in paths.items():
                if text.lower() in path.lower():
                    for identifier in ids:
                        found.setdefault(identifier, []).append(path)
    return found


def get(index, identifier, folder, source=False):
    sample = next((item for item in index['samples'] if item['id'] == identifier), None)
    if sample is None:
        raise ValueError(f'No sample is called {identifier}')
    if 'url' not in sample:
        raise ValueError(f'{identifier} is made on this computer: ' + sample.get('build', 'read ' + sample['path']))
    record = sample.get('source') if source else sample
    if record is None:
        raise ValueError(f'{identifier} has no editable 3D source')
    target = Path(folder).absolute() / (identifier + ('-source' if source else ''))
    if target.exists():
        raise ValueError(f'{target} already exists')
    with urlopen(Request(record['url'], headers=AGENT), timeout=60) as response:
        data = response.read(record['byteCount'] + 1)
    if len(data) != record['byteCount'] or hashlib.sha256(data).hexdigest() != record['sha256']:
        raise ValueError(f'{identifier} did not arrive intact; try again')
    with zipfile.ZipFile(io.BytesIO(data)) as package:
        for info in package.infolist():
            path = (target / info.filename).resolve()
            if target.resolve() not in path.parents and path != target.resolve():
                raise ValueError(f'{identifier} has an unsafe file name')
        if sum(info.file_size for info in package.infolist()) > MAXIMUM_BYTES:
            raise ValueError(f'{identifier} is too large to unpack')
        target.mkdir(parents=True)
        package.extractall(target)
    return target


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument('--find', metavar='TEXT', help='list samples whose manifest has a field containing TEXT')
    action.add_argument('--get', metavar='ID', help='download and unpack one sample')
    action.add_argument('--check', action='store_true', help='compare the index with the Gallery data, offline')
    action.add_argument('--write', action='store_true', help='rebuild the index from the published packages')
    parser.add_argument('--kind', choices=sorted(MANIFESTS.values()), help='with --find: only this kind')
    parser.add_argument('--to', metavar='FOLDER', default='samples', help='with --get: parent folder (default: samples)')
    parser.add_argument('--source', action='store_true', help='with --get: the editable 3D source instead')
    options = parser.parse_args(argv)
    if options.write:
        index = write()
        print(f'{len(index["samples"])} samples -> {INDEX.relative_to(ROOT)}')
        return 0
    index = load()
    if options.check:
        problems = check(index)
        print('\n'.join(problems) if problems else f'{len(index["samples"])} samples match the Gallery data')
        if problems:
            print('Run: python3 tools/sample_index.py --write', file=sys.stderr)
        return 1 if problems else 0
    try:
        if options.get:
            print(get(index, options.get, options.to, options.source))
            return 0
    except (OSError, ValueError, zipfile.BadZipFile) as error:
        print(f'ERROR: {error}', file=sys.stderr)
        return 1
    matches = find(index, options.find, options.kind)
    samples = sorted((sample for sample in index['samples'] if sample['id'] in matches),
                     key=lambda sample: sample.get('byteCount', 0))
    for sample in samples:
        size = f'{sample["byteCount"] / 1_000_000:.1f} MB' if 'url' in sample else 'in ' + sample['path']
        print(f'{sample["id"]}  {sample["kind"]}  Locus {sample["minimumAppVersion"]}+  {size}')
        shown = matches[sample['id']]
        print('    ' + ', '.join(shown[:6]) + (f' and {len(shown) - 6} more' if len(shown) > 6 else ''))
    if not samples:
        print('No sample uses a field with that name.')
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
