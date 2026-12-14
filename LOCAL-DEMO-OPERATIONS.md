# Local demo operations

2026-12-14: the `sandbox_app.py` demo was restarted after removing its LAN
binding. It now listens only on `127.0.0.1:7860`; an HTTP GET to loopback
returned `200`, while a GET to the host's LAN address could not connect. No
other service or the OpenClaw portal was changed.
