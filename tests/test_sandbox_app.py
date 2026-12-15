import json
import threading
import unittest
import sys
import types
from http.server import ThreadingHTTPServer
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from unittest.mock import patch

# The HTTP handler contract is independent of the model's optional torch runtime.
sys.modules.setdefault("opf", types.SimpleNamespace(OPF=object))
import sandbox_app


class FakeModel:
    def __init__(self, error=None):
        self.error = error

    def redact(self, text):
        if self.error:
            raise self.error
        return self

    def to_dict(self):
        return {"redacted_text": "safe"}


class SandboxAppHTTPTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), sandbox_app.Handler)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.url = f"http://127.0.0.1:{cls.server.server_port}/api/redact"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join()

    def post(self, payload):
        request = Request(self.url, data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"})
        try:
            response = urlopen(request)
        except HTTPError as exc:
            response = exc
        return response.code, response.read().decode()

    def test_internal_error_is_generic_500_and_does_not_expose_exception(self):
        secret = "synthetic-secret-never-return"
        with patch.object(sandbox_app, "get_model", return_value=FakeModel(RuntimeError(secret))):
            status, body = self.post({"text": "safe input"})
        self.assertEqual(status, 500)
        self.assertNotIn(secret, body)
        self.assertEqual(json.loads(body)["error"], "Redaction failed due to an internal error")

    def test_request_validation_remains_400(self):
        status, body = self.post({"text": "  "})
        self.assertEqual(status, 400)
        self.assertEqual(json.loads(body)["error"], "Enter some text to redact")


if __name__ == "__main__":
    unittest.main()
