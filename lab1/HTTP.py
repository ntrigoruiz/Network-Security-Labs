from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlparse, parse_qs
import json


# Store notes in memory
notes = {}
next_id = 1


class MyHandler(BaseHTTPRequestHandler):

    def send_json(self, status, data):
        # Convert the dictionary into JSON bytes
        body = json.dumps(data).encode("utf-8")

        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def send_empty(self, status):
        self.send_response(status)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path

        # 1. Home route
        if path == "/":
            self.send_empty(200)
            return

        # 2. Echo JSON
        if path == "/echo":
            params = parse_qs(parsed.query, keep_blank_values=True)
            msg = params.get("msg", [""])[0]
            self.send_json(200, {"msg": msg})
            return

        # 3. GET /notes/<id>
        if path.startswith("/notes/"):
            note_id = path[len("/notes/"):]

            if not note_id.isdigit():
                self.send_empty(404)
                return

            note_id = int(note_id)

            if note_id not in notes:
                self.send_empty(404)
                return

            self.send_json(200, {
                "id": note_id,
                "text": notes[note_id]
            })
            return

        # GET /notes is not a supported route
        if path == "/notes":
            self.send_empty(405)
            return

        # Any other path
        self.send_empty(404)

    def do_POST(self):
        global next_id

        parsed = urlparse(self.path)
        path = parsed.path

        if path != "/notes":
            self.send_empty(404)
            return

        # Check Content-Type
        content_type = self.headers.get("Content-Type", "")
        media_type = content_type.split(";")[0].strip().lower()

        if media_type != "application/json":
            self.send_json(415, {"error": "Content-Type must be application/json"})
            return

        # Read request body
        try:
            length = int(self.headers.get("Content-Length", "0"))

            if length <= 0:
                raise ValueError("Missing body")

            body = self.rfile.read(length)
            data = json.loads(body.decode("utf-8"))

            if not isinstance(data, dict):
                raise ValueError("JSON must be an object")

            if not isinstance(data.get("text"), str):
                raise ValueError("text must be a string")

        except (ValueError, UnicodeDecodeError, json.JSONDecodeError):
            self.send_json(400, {"error": "Invalid JSON or text"})
            return

        # Create the note
        note_id = next_id
        next_id += 1

        notes[note_id] = data["text"]

        self.send_json(201, {"id": note_id})

    def do_DELETE(self):
        parsed = urlparse(self.path)
        path = parsed.path

        if not path.startswith("/notes/"):
            if path == "/notes":
                self.send_empty(405)
            else:
                self.send_empty(404)
            return

        note_id = path[len("/notes/"):]

        if not note_id.isdigit():
            self.send_empty(404)
            return

        note_id = int(note_id)

        if note_id not in notes:
            self.send_empty(404)
            return

        # Delete the note
        del notes[note_id]

        # 204 means success with no response body
        self.send_empty(204)

    def do_PUT(self):
        path = urlparse(self.path).path

        if path == "/notes" or path.startswith("/notes/"):
            self.send_empty(405)
        else:
            self.send_empty(404)

    def do_PATCH(self):
        self.do_PUT()


# Start the HTTP server
server = HTTPServer(("0.0.0.0", 8080), MyHandler)

print("Server running on port 8080...")

try:
    server.serve_forever()
except KeyboardInterrupt:
    print("\nServer stopped.")
    server.server_close()
