
import asyncio
import hashlib
import json
import ssl
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread

from aioquic.asyncio import serve
from aioquic.h3.connection import H3Connection
from aioquic.h3.events import HeadersReceived, DataReceived
from aioquic.quic.configuration import QuicConfiguration
from aioquic.quic.events import ProtocolNegotiated, QuicEvent


HOST = "0.0.0.0"
PORT = 4433
CERT = "server.crt"
KEY = "server.key"


# ---------- HTTPS over TCP ----------

class TCPHandler(BaseHTTPRequestHandler):

    protocol_version = "HTTP/1.1"

    def reply(self, status, body=b"", content_type="text/plain"):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Alt-Svc", 'h3=":4433"')
        self.end_headers()

        if body:
            self.wfile.write(body)

    def do_GET(self):
        if self.path == "/":
            self.reply(200, b"OK")
        elif self.path == "/proto":
            self.reply(200, b"HTTP/1.1")
        else:
            self.reply(404, b"Not found")

    def do_POST(self):
        if self.path != "/hash":
            self.reply(404, b"Not found")
            return

        length = int(self.headers.get("Content-Length", "0"))
        body = self.rfile.read(length)
        digest = hashlib.sha256(body).hexdigest()

        self.reply(200, digest.encode("ascii"))


def run_tcp_server():
    server = ThreadingHTTPServer((HOST, PORT), TCPHandler)

    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(CERT, KEY)
    context.set_alpn_protocols(["http/1.1"])

    server.socket = context.wrap_socket(
        server.socket, server_side=True
    )

    print("HTTPS/TCP listening on port 4433")
    server.serve_forever()


# ---------- HTTP/3 over QUIC ----------

class H3Protocol(asyncio.DatagramProtocol):
    def __init__(self, *args, **kwargs):
        from aioquic.asyncio import QuicConnectionProtocol
        # This class is not used directly; see H3ServerProtocol below.
        super().__init__()


from aioquic.asyncio import QuicConnectionProtocol


class H3ServerProtocol(QuicConnectionProtocol):

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.http = None
        self.headers = {}
        self.bodies = {}

    def quic_event_received(self, event: QuicEvent):
        if isinstance(event, ProtocolNegotiated):
            self.http = H3Connection(self._quic)

        if self.http is None:
            return

        for http_event in self.http.handle_event(event):
            if isinstance(http_event, HeadersReceived):
                stream_id = http_event.stream_id
                headers = {
                    k.decode(): v.decode()
                    for k, v in http_event.headers
                }
                self.headers[stream_id] = headers
                self.bodies.setdefault(stream_id, b"")

                if http_event.stream_ended:
                    self.handle_request(stream_id)

            elif isinstance(http_event, DataReceived):
                stream_id = http_event.stream_id
                self.bodies[stream_id] = (
                    self.bodies.get(stream_id, b"")
                    + http_event.data
                )

                if http_event.stream_ended:
                    self.handle_request(stream_id)

    def handle_request(self, stream_id):
        headers = self.headers.pop(stream_id, {})
        body = self.bodies.pop(stream_id, b"")

        method = headers.get(":method", "")
        path = headers.get(":path", "")

        if method == "GET" and path == "/":
            status = 200
            content = b"OK"
            content_type = b"text/plain"

        elif method == "GET" and path == "/proto":
            status = 200
            content = b"HTTP/3"
            content_type = b"text/plain"

        elif method == "POST" and path == "/hash":
            status = 200
            content = hashlib.sha256(body).hexdigest().encode("ascii")
            content_type = b"text/plain"

        else:
            status = 404
            content = b"Not found"
            content_type = b"text/plain"

        self.http.send_headers(
            stream_id=stream_id,
            headers=[
                (b":status", str(status).encode()),
                (b"content-type", content_type),
                (b"content-length", str(len(content)).encode()),
            ],
        )

        self.http.send_data(
            stream_id=stream_id,
            data=content,
            end_stream=True,
        )

        self.transmit()


async def run_quic_server():
    config = QuicConfiguration(
        is_client=False,
        alpn_protocols=["h3"],
    )
    config.load_cert_chain(CERT, KEY)

    print("HTTP/3/QUIC listening on UDP port 4433")

    await serve(
        HOST,
        PORT,
        configuration=config,
        create_protocol=H3ServerProtocol,
    )

    await asyncio.Future()


async def main():
    Thread(target=run_tcp_server, daemon=True).start()
    await run_quic_server()


if __name__ == "__main__":
    asyncio.run(main())
