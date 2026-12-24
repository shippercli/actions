"""Exercise HTTP responses through the actual health script."""
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import os
from pathlib import Path
import subprocess
import tempfile
import threading
import unittest

SUCCESS = json.dumps({'total_count': 1, 'workflow_runs': [
    {'conclusion': 'success', 'updated_at': '2026-12-24T00:00:00Z'}]})


class HealthHttpTest(unittest.TestCase):
    def check(self, responses, repositories=('fixture/one',)):
        """Serve the responses in order and return the script result and request count."""
        requests = []

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                status, body = responses[min(len(requests), len(responses) - 1)]
                requests.append(self.path)
                payload = body.encode()
                self.send_response(status)
                self.send_header('Content-Length', str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

            def log_message(self, *args):
                pass

        server = HTTPServer(('127.0.0.1', 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        with tempfile.TemporaryDirectory() as directory:
            matrix = Path(directory, 'matrix.json')
            matrix.write_text(json.dumps([
                {'repository': repository, 'workflow': 'ci.yml'} for repository in repositories]))
            env = dict(os.environ, GITHUB_TOKEN='synthetic-secret', no_proxy='127.0.0.1', NO_PROXY='127.0.0.1',
                       GITHUB_API_URL=f'http://127.0.0.1:{server.server_port}', GITHUB_STEP_SUMMARY='')
            result = subprocess.run(['bash', 'scripts/check-org-ci-health.sh', str(matrix)],
                                    env=env, text=True, capture_output=True, timeout=60)
        return result, len(requests)

    def test_invalid_token_fails_once_with_actionable_diagnostic(self):
        result, requests = self.check([(401, '{"message":"Bad credentials"}')], ('fixture/one', 'fixture/two'))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('ORG_CI_HEALTH_TOKEN', result.stdout + result.stderr)
        self.assertIn('401', result.stdout + result.stderr)
        self.assertNotIn('synthetic-secret', result.stdout + result.stderr)
        self.assertEqual(requests, 1)

    def test_success_after_a_transient_error_is_healthy(self):
        for body in ('{"message":"Server Error"}', '<html>Bad gateway</html>'):
            with self.subTest(body=body):
                result, requests = self.check([(502, body), (200, SUCCESS)])
                self.assertEqual(requests, 2)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertIn('| `fixture/one` | `ci.yml` | success | 2026-12-24T00:00:00Z |', result.stdout)

    def test_missing_repository_is_reported_and_the_rest_are_checked(self):
        result, requests = self.check([(404, '{"message":"Not Found"}'), (200, SUCCESS)], ('fixture/one', 'fixture/two'))
        self.assertEqual(requests, 2)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('| `fixture/one` | `ci.yml` | API error (HTTP 404) | unavailable |', result.stdout)
        self.assertIn('| `fixture/two` | `ci.yml` | success |', result.stdout)


if __name__ == '__main__':
    unittest.main()
