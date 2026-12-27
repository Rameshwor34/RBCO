"""Provenance bundles, replay and the studio export router."""
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
import hashlib
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import unittest
import zipfile

from rbco_studio.engine import Archive, encode, simulate
from rbco_studio.provenance import build_bundle, config_sha256, replay_record, verify_bundle
from rbco_studio.server import handler
from rbco_studio.templates import PRESETS


def _without_provenance_field(data: bytes, field: str) -> bytes:
    with zipfile.ZipFile(io.BytesIO(data)) as bundle:
        provenance = json.loads(bundle.read('provenance.json'))
        reproduction = provenance.get('reproduction')
        if isinstance(reproduction, dict) and field in reproduction:
            reproduction.pop(field)
        elif isinstance(provenance.get('files'), dict) and field in provenance['files']:
            provenance['files'].pop(field)
        else:
            provenance.pop(field, None)
        payloads = {name: bundle.read(name) for name in bundle.namelist()}
    payloads['provenance.json'] = json.dumps(provenance, sort_keys=True,
                                             separators=(',', ':')).encode()
    checksums = []
    for name in ('run.json', 'config.json', 'provenance.json'):
        digest = hashlib.sha256(payloads[name]).hexdigest()
        checksums.append(f'{digest}  {name}')
    payloads['checksums.sha256'] = ('\n'.join(checksums) + '\n').encode()
    out = io.BytesIO()
    with zipfile.ZipFile(out, 'w') as bundle:
        for name in ('run.json', 'config.json', 'provenance.json', 'checksums.sha256'):
            bundle.writestr(name, payloads[name])
    return out.getvalue()


def tampered_copy(data: bytes, name: str, replacement: bytes) -> bytes:
    out = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(data)) as source, zipfile.ZipFile(out, 'w') as target:
        for item in source.infolist():
            payload = source.read(item.filename)
            if item.filename == name:
                payload = replacement
            target.writestr(item, payload)
    return out.getvalue()


class ProvenanceFunctions(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.run = simulate(PRESETS[0], 'provenance-test')
        self.stored = Archive(self.root).save(self.run)
        self.id = self.stored['id']

    def test_provenance_binds_the_run_config_and_seeds(self):
        with zipfile.ZipFile(io.BytesIO(build_bundle(self.stored, self.root))) as bundle:
            provenance = json.loads(bundle.read('provenance.json'))
        self.assertEqual(provenance['schema'], 'rbco-studio-provenance-v1')
        self.assertEqual(provenance['run_sha256'], self.id)
        self.assertEqual(provenance['config_sha256'], config_sha256(self.stored['config']))
        self.assertEqual(provenance['seeds'], [self.stored['config']['seed']])
        self.assertEqual(provenance['revision'], self.stored['revision'])
        self.assertEqual(provenance['numpy'], self.stored['numpy'])
        self.assertIn('python -m rbco_studio.replay_run ' + self.id, provenance['reproduction']['command'])
        self.assertIn('--results', provenance['reproduction']['command'])
        self.assertEqual(provenance['reproduction']['expected_run_sha256'], self.id)

    def test_bundle_round_trips_and_rejects_tampering(self):
        bundle = build_bundle(self.stored, self.root)
        self.assertTrue(verify_bundle(bundle, expected_id=self.id)['ok'])
        for name, replacement in (
            ('run.json', b'{"tampered": true}'),
            ('provenance.json', b'{"tampered": true}'),
        ):
            with self.subTest(file=name):
                result = verify_bundle(tampered_copy(bundle, name, replacement), expected_id=self.id)
                self.assertFalse(result['ok'])
                self.assertIn('mismatch', result['error'].lower())
        original = zipfile.ZipFile(io.BytesIO(bundle)).read('checksums.sha256').decode()
        lines = original.splitlines()
        lines[0] = '0' * 64 + '  ' + lines[0].split('  ', 1)[1]
        result = verify_bundle(tampered_copy(bundle, 'checksums.sha256',
                                            ('\n'.join(lines) + '\n').encode()),
                              expected_id=self.id)
        self.assertFalse(result['ok'])
        self.assertIn('mismatch', result['error'].lower())
        missing = io.BytesIO()
        with zipfile.ZipFile(io.BytesIO(bundle)) as source, zipfile.ZipFile(missing, 'w') as target:
            for item in source.infolist():
                if item.filename != 'run.json':
                    target.writestr(item, source.read(item.filename))
        self.assertFalse(verify_bundle(missing.getvalue())['ok'])
        extra = io.BytesIO()
        with zipfile.ZipFile(io.BytesIO(bundle)) as source, zipfile.ZipFile(extra, 'w') as target:
            for item in source.infolist():
                target.writestr(item, source.read(item.filename))
            target.writestr('extra.txt', 'not part of the bundle')
        self.assertFalse(verify_bundle(extra.getvalue())['ok'])
        self.assertFalse(verify_bundle(bundle, expected_id='0' * 64)['ok'])
        self.assertFalse(verify_bundle(b'not a zip')['ok'])

    def test_every_provenance_field_is_required(self):
        bundle = build_bundle(self.stored, self.root)
        for field in ('schema', 'revision', 'run_sha256', 'config_sha256',
                      'seeds', 'numpy', 'python', 'reproduction', 'files',
                      'command', 'expected_run_sha256', 'run', 'config',
                      'provenance', 'checksums'):
            with self.subTest(field=field):
                result = verify_bundle(_without_provenance_field(bundle, field),
                                       expected_id=self.id)
                self.assertFalse(result['ok'])
                if field not in ('schema', 'run_sha256', 'config_sha256'):
                    self.assertIn('Provenance missing', result['error'])

    def test_replay_record_reproduces_the_run(self):
        result = replay_record(self.root, self.id)
        self.assertTrue(result['matches'])
        self.assertEqual(result['stored_sha256'], self.id)
        self.assertEqual(result['reproduced_sha256'], self.id)


class ExportRoutes(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.server = ThreadingHTTPServer(('127.0.0.1', 0), handler(self.root, 'test'))
        self.addCleanup(self.server.server_close)
        Thread(target=self.server.serve_forever, args=(.02,), daemon=True).start()
        self.addCleanup(self.server.shutdown)
        self.token = self.call('/studio/bootstrap')['token']
        self.run = self.call('/studio/run', data=PRESETS[0])
        self.id = self.run['id']

    def call(self, url, expected=200, data=None, token=None, headers=None):
        client = HTTPConnection(*self.server.server_address, timeout=10)
        try:
            if data is None:
                client.request('GET', url, headers=headers or {})
            else:
                if isinstance(data, (dict, list)):
                    data = json.dumps(data)
                client.request('POST', url, data, headers or {
                    'Content-Type': 'application/json', 'X-Studio-Token': token or self.token})
            response = client.getresponse()
            body = response.read()
            self.assertEqual(response.status, expected, body[:300])
            if 'json' in response.getheader('Content-Type'):
                return json.loads(body)
            return body
        finally:
            client.close()

    def test_provenance_endpoint_happy_and_unknown(self):
        provenance = self.call('/studio/provenance/' + self.id)
        self.assertEqual(provenance['run_sha256'], self.id)
        self.assertEqual(provenance['seeds'], [PRESETS[0]['seed']])
        self.call('/studio/provenance/' + '0' * 64, expected=404)
        self.call('/studio/provenance/not-a-run', expected=404)

    def test_export_endpoint_returns_a_verifiable_zip(self):
        bundle = self.call('/studio/export/' + self.id)
        self.assertEqual(self.call('/studio/export/' + self.id, headers={
            'Accept': 'application/zip'})[:2], b'PK')
        self.assertTrue(verify_bundle(bundle, expected_id=self.id)['ok'])
        self.call('/studio/export/' + '0' * 64, expected=404)

    def test_verify_endpoint_round_trips_and_rejects_tampering(self):
        bundle = self.call('/studio/export/' + self.id)
        ok = self.call('/studio/export/' + self.id + '/verify', data=bundle, headers={
            'Content-Type': 'application/zip', 'X-Studio-Token': self.token})
        self.assertTrue(ok['ok'])
        bad = self.call('/studio/export/' + self.id + '/verify',
                                  data=tampered_copy(bundle, 'run.json', b'{}'),
                                  headers={'Content-Type': 'application/zip',
                                           'X-Studio-Token': self.token}, expected=400)
        self.assertIn('error', bad)
        self.call('/studio/export/' + '0' * 64 + '/verify', data=bundle,
                  headers={'Content-Type': 'application/zip',
                           'X-Studio-Token': self.token}, expected=404)
        self.call('/studio/export/' + self.id + '/verify', data=b'not a zip',
                  headers={'Content-Type': 'application/zip',
                           'X-Studio-Token': self.token}, expected=400)


if __name__ == '__main__':
    unittest.main()