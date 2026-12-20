"""Live studio jobs: progress from completed work, cancellation and stored ids."""
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import time
import unittest

from rbco_studio.server import handler
from rbco_studio.templates import PRESETS


class JobsHTTP(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.server = ThreadingHTTPServer(('127.0.0.1', 0), handler(self.root, 'test'))
        self.addCleanup(self.server.server_close)
        Thread(target=self.server.serve_forever, args=(.02,), daemon=True).start()
        self.addCleanup(self.server.shutdown)
        self.token = self.call('/studio/bootstrap')['token']

    def call(self, url, method='GET', data=None, token=None, expected=200):
        client = HTTPConnection(*self.server.server_address, timeout=10)
        try:
            headers = {}
            body = None
            if data is not None:
                body = json.dumps(data)
                headers['Content-Type'] = 'application/json'
            if token is not None:
                headers['X-Studio-Token'] = token
            client.request(method, url, body=body, headers=headers)
            response = client.getresponse()
            payload = response.read()
            self.assertEqual(response.status, expected, payload[:300])
            return json.loads(payload) if 'json' in response.getheader('Content-Type') else payload
        finally:
            client.close()

    def start(self, count, config=None):
        return self.call('/studio/job', 'POST', {'config': config or PRESETS[0], 'count': count},
                         token=self.token, expected=202)

    def wait(self, job_id, status, timeout=10):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            job = self.call('/studio/job/' + job_id)
            if job['status'] == status:
                return job
            time.sleep(.05)
        return self.call('/studio/job/' + job_id)

    def test_finished_job_reports_stored_run_ids(self):
        job = self.start(3)
        self.assertEqual(job['status'], 'running')
        self.assertEqual(job['completed'], 0)
        finished = self.wait(job['id'], 'finished')
        self.assertEqual(finished['status'], 'finished')
        self.assertEqual(finished['completed'], 3)
        self.assertEqual(finished['total'], 3)
        self.assertEqual(finished['progress'], 1.0)
        self.assertEqual(len(finished['run_ids']), 3)
        self.assertEqual(len(set(finished['run_ids'])), 3)
        for run_id in finished['run_ids']:
            run = self.call('/studio/runs/' + run_id)
            self.assertEqual(run['id'], run_id)
            self.assertEqual(run['config']['policy'], PRESETS[0]['policy'])
        self.assertEqual(finished['result']['completed'], 3)
        self.assertFalse(finished['result']['cancelled'])

    def test_progress_is_completed_over_total(self):
        job = self.start(8)
        seen = set()
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline and job['status'] == 'running':
            self.assertAlmostEqual(job['progress'], job['completed'] / job['total'], places=6)
            seen.add(job['completed'])
            time.sleep(.03)
            job = self.call('/studio/job/' + job['id'])
        self.assertGreater(max(seen), 0)
        self.assertEqual(job['status'], 'finished')

    def test_cancel_stops_and_reports_cancelled(self):
        job = self.start(50)
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline and job['completed'] < 1:
            time.sleep(.02)
            job = self.call('/studio/job/' + job['id'])
        self.assertGreaterEqual(job['completed'], 1)
        cancelled = self.call('/studio/job/' + job['id'] + '/cancel', 'POST', {},
                             token=self.token, expected=200)
        self.assertTrue(cancelled['cancel_requested'])
        final = self.wait(job['id'], 'cancelled', timeout=10)
        self.assertEqual(final['status'], 'cancelled')
        self.assertTrue(final['result']['cancelled'])
        self.assertLess(final['completed'], final['total'])
        self.assertEqual(final['completed'], len(final['run_ids']))
        frozen = final['completed']
        time.sleep(.5)
        again = self.call('/studio/job/' + job['id'])
        self.assertEqual(again['status'], 'cancelled')
        self.assertEqual(again['completed'], frozen)

    def test_unknown_and_malformed_jobs(self):
        self.call('/studio/job/missing', expected=404)
        self.call('/studio/job/missing/cancel', 'POST', {}, token=self.token, expected=404)
        self.call('/studio/job', 'POST', {'config': PRESETS[0], 'count': 0},
                  token=self.token, expected=400)
        self.call('/studio/job', 'POST', {'config': PRESETS[0], 'count': 1.5},
                  token=self.token, expected=400)
        self.call('/studio/job', 'POST', {'count': 2}, token=self.token, expected=400)
        self.call('/studio/job', 'POST', {'config': PRESETS[0], 'count': 2},
                  token='bad', expected=403)


if __name__ == '__main__':
    unittest.main()