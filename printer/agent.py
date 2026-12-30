import json
import logging
import os
import socket
import sys
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

try:
    from printer.receipt import print_raw, receipt_bytes
except ImportError:  # inside agent.exe
    from receipt import print_raw, receipt_bytes

# A program without a window has no output, and the web server fails when it writes a line about a request
if sys.stdout is None:
    sys.stdout = open(os.devnull, 'w', encoding='utf-8')
if sys.stderr is None:
    sys.stderr = open(os.devnull, 'w', encoding='utf-8')

logging.basicConfig(level=logging.INFO)


class PrintHandler(BaseHTTPRequestHandler):
    def do_OPTIONS(self):
        # Handle preflight CORS
        self.send_response(200)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def do_POST(self):
        try:
            content_length = int(self.headers.get('Content-Length', 0))
            post_data = self.rfile.read(content_length)

            data = json.loads(post_data)

            # Log received data for debugging
            logging.info("Received POST data: %s", {key: data[key] for key in data if key != "image"})

            print_raw(data.get("printer_name", ""), receipt_bytes(data))

            # Response
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Access-Control-Allow-Origin", "*")  # CORS
            self.end_headers()
            self.wfile.write(b"Printed successfully")

        except Exception as e:
            logging.exception("Error during printing")
            tb = traceback.format_exc()
            error_message = f"Print failed: {e}\n{tb}"
            self.send_response(500)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Access-Control-Allow-Origin", "*")  # CORS
            self.end_headers()
            self.wfile.write(error_message.encode("utf-8"))


def get_local_ip():
    """Get the LAN IP of the machine"""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
    except Exception:
        ip = "127.0.0.1"
    finally:
        s.close()
    return ip


def is_agent_running(port=9999):
    """Check whether another agent is already running."""
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.settimeout(1)
    try:
        s.connect(("127.0.0.1", port))
        s.close()
        return True
    except Exception:
        return False


def run(server_class=ThreadingHTTPServer, handler_class=PrintHandler, port=9999):
    server_address = ('0.0.0.0', port)  # bind to all interfaces
    httpd = server_class(server_address, handler_class)
    lan_ip = get_local_ip()
    logging.info(f"Print agent running at http://{lan_ip}:{port}")
    print(f"Print agent running at http://{lan_ip}:{port}")
    httpd.serve_forever()


if __name__ == "__main__":
    PORT = int(sys.argv[1]) if sys.argv[1:] else 9999  # another port is only for testing

    if is_agent_running(PORT):
        print("LedgerPro Print Agent is already running.")
        sys.exit(0)

    try:
        run(port=PORT)
    except OSError as error:
        # For example an antivirus program that does not allow it. LedgerPro prints without the agent as well
        logging.error("The print agent cannot run: %s", error)
        sys.exit(1)

# pyinstaller agent.spec #OLD METHOD
# pyinstaller --clean agent.spec

# pyinstaller --clean --noconfirm agent.spec
