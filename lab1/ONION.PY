from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Lock

HOST = "0.0.0.0"
ONION_PORT = 8080
VPN_PORT = 8090

last_token = ""
token_lock = Lock()


class Handler(BaseHTTPRequestHandler):

    def respond(self, status, body):
        data = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/plain")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path == "/":
            self.respond(200, "OK")
        elif self.path == "/claim":
            with token_lock:
                token = last_token
            self.respond(200, token)
        else:
            self.respond(404, "Not found")

    def do_POST(self):
        global last_token

        if self.path != "/claim":
            self.respond(404, "Not found")
            return

        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0:
                self.respond(400, "Missing token")
                return

            token = self.rfile.read(length).decode("utf-8")
        except (ValueError, UnicodeDecodeError):
            self.respond(400, "Invalid token")
            return

        with token_lock:
            last_token = token

        self.respond(200, token)

    def log_message(self, fmt, *args):
        print(fmt % args)


def run_server(port):
    server = ThreadingHTTPServer((HOST, port), Handler)
    print(f"HTTP server listening on port {port}")
    server.serve_forever()


if __name__ == "__main__":
    from threading import Thread

    Thread(target=run_server, args=(ONION_PORT,), daemon=True).start()
    run_server(VPN_PORT)
    
    
# sitio web onion: ua42eqfua2zhg34sguhhzrcas4yktyetssuqhat4lxru3vikpbusu3yd.onion