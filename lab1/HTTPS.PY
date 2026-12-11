import json
import secrets
import ssl
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


HOST = "0.0.0.0"
HTTPS_PORT = 8443
MTLS_PORT = 8444

CERT_FILE = "server.crt"
KEY_FILE = "server.key"
CA_FILE = "ca.crt"

sessions = {}


class HTTPSHandler(BaseHTTPRequestHandler):

    def send_response_body(self, status, body, content_type):
        data = body.encode("utf-8")

        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()

        if data:
            self.wfile.write(data)

    def send_json(self, status, obj):
        body = json.dumps(obj)
        self.send_response_body(
            status, body, "application/json"
        )

    def do_GET(self):
        if self.path == "/":
            self.send_response_body(200, "OK", "text/plain")
            return

        if self.path == "/me":
            cookie_header = self.headers.get("Cookie", "")
            cookie = SimpleCookie()

            try:
                cookie.load(cookie_header)
            except Exception:
                self.send_json(401, {"error": "Unauthorized"})
                return

            morsel = cookie.get("session")

            if morsel is None:
                self.send_json(401, {"error": "Unauthorized"})
                return

            token = morsel.value
            user = sessions.get(token)

            if user is None:
                self.send_json(401, {"error": "Unauthorized"})
                return

            self.send_json(200, {"user": user})
            return

        self.send_json(404, {"error": "Not found"})

    def do_POST(self):
        if self.path != "/login":
            self.send_json(404, {"error": "Not found"})
            return

        if self.headers.get_content_type() != "application/json":
            self.send_json(415, {"error": "Expected application/json"})
            return

        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0:
                raise ValueError("Missing body")

            data = json.loads(
                self.rfile.read(length).decode("utf-8")
            )

            if not isinstance(data, dict):
                raise ValueError("Expected JSON object")

            user = data.get("user")
            password = data.get("password")

            if not isinstance(user, str) or not isinstance(password, str):
                raise ValueError("Invalid credentials format")

        except (ValueError, UnicodeDecodeError, json.JSONDecodeError):
            self.send_json(400, {"error": "Bad request"})
            return

        if password != "netsec":
            self.send_json(401, {"error": "Unauthorized"})
            return

        token = secrets.token_urlsafe(32)
        sessions[token] = user

        body = json.dumps({"user": user}).encode("utf-8")

        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header(
            "Set-Cookie",
            f"session={token}; Path=/; Secure; HttpOnly"
        )
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format, *args):
        print("%s - %s" % (self.address_string(), format % args))


class MTLSHandler(BaseHTTPRequestHandler):

    def do_GET(self):
        if self.path != "/whoami":
            self.send_error(404)
            return

        # The TLS handshake already verified the client certificate.
        cert = self.connection.getpeercert()

        if not cert:
            self.send_error(401)
            return

        common_name = None

        for rdn in cert.get("subject", ()):
            for key, value in rdn:
                if key == "commonName":
                    common_name = value
                    break
            if common_name is not None:
                break

        if common_name is None:
            self.send_error(400, "Certificate has no Common Name")
            return

        body = common_name.encode("utf-8")

        self.send_response(200)
        self.send_header("Content-Type", "text/plain")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format, *args):
        print("%s - %s" % (self.address_string(), format % args))


def make_server(port, handler, require_client_cert=False):
    server = ThreadingHTTPServer((HOST, port), handler)

    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(CERT_FILE, KEY_FILE)

    if require_client_cert:
        context.load_verify_locations(cafile=CA_FILE)
        context.verify_mode = ssl.CERT_REQUIRED

    server.socket = context.wrap_socket(
        server.socket, server_side=True
    )

    return server


def main():
    https_server = make_server(HTTPS_PORT, HTTPSHandler)
    mtls_server = make_server(
        MTLS_PORT, MTLSHandler, require_client_cert=True
    )

    import threading

    threading.Thread(
        target=https_server.serve_forever, daemon=True
    ).start()

    print("HTTPS listening on port 8443")
    print("mTLS listening on port 8444")

    try:
        mtls_server.serve_forever()
    except KeyboardInterrupt:
        print("Stopping servers...")
    finally:
        https_server.shutdown()
        mtls_server.shutdown()
        https_server.server_close()
        mtls_server.server_close()


if __name__ == "__main__":
    main()
