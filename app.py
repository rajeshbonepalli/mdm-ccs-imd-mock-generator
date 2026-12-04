import argparse
import json
import os
from http.server import BaseHTTPRequestHandler, HTTPServer
from generator import generate_imd_data, to_mdm_json, to_mdm_xml, ANOMALY_DESCRIPTIONS


class IMDRequestHandler(BaseHTTPRequestHandler):
    def _send_response(self, status_code: int, content_type: str, body: str):
        self.send_response(status_code)
        self.send_header("Content-Type", content_type)
        self.end_headers()
        self.wfile.write(body.encode("utf-8"))

    def do_GET(self):
        if self.path in ("/", "/index.html"):
            html_path = os.path.join(os.path.dirname(__file__), "index.html")
            with open(html_path, "r", encoding="utf-8") as f:
                self._send_response(200, "text/html; charset=utf-8", f.read())
        else:
            self._send_response(404, "application/json", json.dumps({"error": "Not Found"}))

    def do_POST(self):
        if self.path == "/api/generate":
            content_length = int(self.headers.get("Content-Length", 0))
            raw_body = self.rfile.read(content_length).decode("utf-8")
            try:
                req = json.loads(raw_body)
                data = generate_imd_data(
                    device_id=req.get("device_id", "MTR-10004592"),
                    measuring_component_id=req.get("mc_id", "MC-8849201"),
                    meter_type=req.get("meter_type", "interval"),
                    spi_minutes=int(req.get("spi", 15)),
                    uom=req.get("uom", "KWH"),
                    tou=req.get("tou", ""),
                    start_dt_str=req.get("start", "2026-12-01T00:00:00"),
                    end_dt_str=req.get("end", "2026-12-02T00:00:00"),
                    anomaly=req.get("anomaly", "clean"),
                    seed=int(req.get("seed", 42)),
                )
                fmt = req.get("format", "xml").lower()
                rendered = to_mdm_xml(data) if fmt == "xml" else to_mdm_json(data)
                resp = {
                    "intervalCount": data["intervalCount"],
                    "imdId": data["imdId"],
                    "content": rendered
                }
                self._send_response(200, "application/json", json.dumps(resp))
            except Exception as exc:
                self._send_response(400, "application/json", json.dumps({"error": str(exc)}))
        else:
            self._send_response(404, "application/json", json.dumps({"error": "Not Found"}))

    def log_message(self, format, *args):
        return


def run_server(port: int = 8080):
    server = HTTPServer(("0.0.0.0", port), IMDRequestHandler)
    print(f"MDM / CCS IMD Mock Payload Generator UI running at http://localhost:{port}")
    print("Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down server.")
        server.server_close()


def main():
    parser = argparse.ArgumentParser(description="MDM / CCS Interval Data (IMD) Mock Payload Generator")
    parser.add_argument("--ui", action="store_true", help="Launch the interactive Web UI server")
    parser.add_argument("--port", type=int, default=8080, help="Port for the Web UI server (default: 8080)")
    parser.add_argument("--device-id", default="MTR-10004592", help="Meter Device Identifier")
    parser.add_argument("--mc-id", default="MC-8849201", help="Measuring Component ID")
    parser.add_argument("--meter-type", choices=["interval", "scalar"], default="interval", help="Meter read type")
    parser.add_argument("--spi", type=int, choices=[5, 15, 30, 60], default=15, help="Seconds/Minutes per interval")
    parser.add_argument("--uom", default="KWH", help="Unit of Measure (e.g. KWH, KW, KVARH, CCF)")
    parser.add_argument("--tou", default="", help="Time of Use code (e.g. ONPK, OFFPK, SHLDR)")
    parser.add_argument("--start", default="2026-12-01T00:00:00", help="Start ISO datetime (YYYY-MM-DDTHH:MM:SS)")
    parser.add_argument("--end", default="2026-12-02T00:00:00", help="End ISO datetime (YYYY-MM-DDTHH:MM:SS)")
    parser.add_argument("--anomaly", choices=list(ANOMALY_DESCRIPTIONS.keys()), default="clean", help="VEE anomaly profile")
    parser.add_argument("--format", choices=["xml", "json"], default="xml", help="Output payload format")
    parser.add_argument("--seed", type=int, default=42, help="Deterministic random seed")
    parser.add_argument("--output", "-o", help="Output file path (prints to stdout if omitted)")

    args = parser.parse_args()

    if args.ui:
        run_server(args.port)
        return

    data = generate_imd_data(
        device_id=args.device_id,
        measuring_component_id=args.mc_id,
        meter_type=args.meter_type,
        spi_minutes=args.spi,
        uom=args.uom,
        tou=args.tou,
        start_dt_str=args.start,
        end_dt_str=args.end,
        anomaly=args.anomaly,
        seed=args.seed,
    )

    rendered = to_mdm_xml(data) if args.format == "xml" else to_mdm_json(data)

    if args.output:
        with open(args.output, "w", encoding="utf-8") as f:
            f.write(rendered)
        print(f"Generated {args.format.upper()} payload with {data['intervalCount']} readings -> {args.output}")
    else:
        print(rendered)


if __name__ == "__main__":
    main()
