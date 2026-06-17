"""AWS Lambda entrypoint: serves the FastAPI app via Mangum.

Terraform (infra/locals.tf) discovers this folder as a Python Lambda named
``api`` and wires it to ``function.handler``. The dev proxy (bin/proxy-server.js)
routes ``/api/api/<rest>`` here, so the FastAPI app serves routes without an
``/api`` prefix (e.g. ``/auth/login``, ``/employees``, ``/health``).
"""

from mangum import Mangum

from app.main import app

# Lambda Function URLs deliver the path in ``rawPath`` with no stage prefix, so
# Mangum can map requests straight onto the ASGI app.
handler = Mangum(app)
