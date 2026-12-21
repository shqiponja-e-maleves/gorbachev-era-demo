import argparse
import base64
import time
import threading
import zlib
import json
import mimetypes
import os
import sys
import traceback
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

try:
    from .counterfactual import counterfactual_entrypoint, open_counterfactual_compile_entrypoint
    from .directive_compiler import compile_directive_for_canonical
    from .evidence_layer import MockWebResearchProvider, build_evidence_dossier, external_input_spec_from_dossier
    from .freeworld import freeworld_entrypoint
    from .frontend_translation import frontend_translation_entrypoint
    from .meeting_llm import meeting_dialogue_entrypoint
    from .config import FRONTEND_ROOT, LOCAL_STATE_ROOT, ensure_local_dirs, feature_flag_enabled, live_llm_calls_enabled
    from .engine import SimulationEngine
except ImportError:
    from counterfactual import counterfactual_entrypoint, open_counterfactual_compile_entrypoint
    from directive_compiler import compile_directive_for_canonical
    from evidence_layer import MockWebResearchProvider, build_evidence_dossier, external_input_spec_from_dossier
    from freeworld import freeworld_entrypoint
    from frontend_translation import frontend_translation_entrypoint
    from meeting_llm import meeting_dialogue_entrypoint
    from config import FRONTEND_ROOT, LOCAL_STATE_ROOT, ensure_local_dirs, feature_flag_enabled, live_llm_calls_enabled
    from engine import SimulationEngine


ENGINE = None
MAX_JSON_BODY_BYTES = 2 * 1024 * 1024
LOCAL_HOSTS = {"127.0.0.1", "localhost", "::1"}


# Requests stay under the existing HTTP ceiling even without CompressionStream.
# An incomplete transfer lives only in bounded local memory and cannot advance play.
_transfers = {}
_transfer_lock = threading.Lock()
_MAX_MINUTES = 48 * 1024 * 1024


def directive_envelope(body):
    part = body.get("minutes_part")
    if part is None:
        return body
    try:
        key, codec = str(part["key"]), part["codec"]
        ix, count = int(part["index"]), int(part["count"])
        raw = base64.b64decode(part["data"], validate=True)
        if not (1 <= len(key) <= 96 and 0 <= ix < count <= 48 and codec in ("gzip","json") and 0 < len(raw) <= 1048576):
            raise ValueError()
        with _transfer_lock:
            now = time.monotonic()
            for k in list(_transfers):
                if now - _transfers[k][0] > 120:
                    del _transfers[k]
            if ix == 0:
                if len(_transfers) >= 2 and key not in _transfers:
                    raise ValueError()
                _transfers[key] = (now, codec, count, [])
            _, saved_codec, saved_count, parts = _transfers[key]
            if ix != len(parts) or saved_codec != codec or saved_count != count:
                raise ValueError()
            parts.append(raw)
            if ix+1 < count:
                return None
            del _transfers[key]
        data = b"".join(parts)
        if codec == "gzip":
            z = zlib.decompressobj(31)
            data = z.decompress(data, _MAX_MINUTES+1)
            if not z.eof or z.unused_data or len(data) > _MAX_MINUTES:
                raise ValueError()
        request = json.loads(data.decode("utf-8"))
        if not isinstance(request, dict) or not request.get("session_id") or request.get("submission_id") != key:
            raise ValueError()
        return request
    except (TypeError, ValueError, KeyError, zlib.error, RecursionError) as exc:
        raise BadJson("本次会议材料传递不完整，请重新提交。") from exc


class ClientRequestError(Exception):
    status_code = 400


class InvalidMeeting(ClientRequestError):
    status_code = 400


class PayloadTooLarge(ClientRequestError):
    status_code = 413


class ForbiddenRequest(ClientRequestError):
    status_code = 403


class BadJson(ClientRequestError):
    status_code = 400


class MissingResource(ClientRequestError):
    status_code = 404


class ConflictRequest(ClientRequestError):
    status_code = 409


def start_gate_rejection_payload(config):
    message = (
        config.get("start_block_reason")
        or config.get("start_status")
        or "请先在“通道设置”中完成主推演模型和会议推演模型配置与连接测试。"
    )
    return {
        "error": message,
        "public_status": message,
        "start_allowed": False,
        "model_config": config,
    }


class Handler(BaseHTTPRequestHandler):
    server_version = "ClosedLoopSim/0.1"

    def do_GET(self):
        try:
            self.validate_local_host_header()
            parsed = urllib.parse.urlparse(self.path)
            if parsed.path == "/api/status":
                self.send_json(ENGINE.status())
                return
            if parsed.path == "/api/projection":
                params = urllib.parse.parse_qs(parsed.query)
                session_id = one(params, "session_id")
                self.send_json({
                    "projection": ENGINE.latest_projection(session_id),
                    "meeting_participant_memory_ledger": ENGINE.latest_meeting_participant_memory_ledger(session_id),
                })
                return
            if parsed.path == "/api/final-summary":
                params = urllib.parse.parse_qs(parsed.query)
                session_id = one(params, "session_id")
                summary_type = one(params, "summary_type") or "stage"
                self.send_json({"summary": ENGINE.final_summary(session_id, summary_type)})
                return
            if parsed.path == "/api/months":
                params = urllib.parse.parse_qs(parsed.query)
                session_id = one(params, "session_id")
                self.send_json({"turns": ENGINE.list_turns(session_id)})
                return
            if parsed.path == "/api/saves":
                self.send_json(ENGINE.list_saves())
                return
            if parsed.path == "/api/regression":
                self.send_error_json(405, ClientRequestError("use POST /api/regression with confirm=true"))
                return
            if parsed.path == "/api/closure-audit":
                self.send_error_json(405, ClientRequestError("use POST /api/closure-audit with confirm=true"))
                return
            if parsed.path == "/api/b-replay-audit":
                self.send_error_json(405, ClientRequestError("use POST /api/b-replay-audit with confirm=true"))
                return
            if parsed.path == "/api/model-config":
                self.send_json(ENGINE.model_config())
                return
            if parsed.path == "/favicon.ico":
                self.send_response(204)
                self.end_headers()
                return
            self.serve_static(parsed.path)
        except ClientRequestError as exc:
            self.send_error_json(exc.status_code, exc)
        except ValueError as exc:
            client_error = client_request_error_from_value_error(exc)
            if client_error:
                self.send_error_json(client_error.status_code, client_error)
            else:
                self.send_error_json(500, exc)
        except Exception as exc:
            self.send_error_json(500, exc)

    def do_POST(self):
        self._streaming = False
        self._heartbeat_done = None
        try:
            self._handle_post()
        finally:
            self._stop_heartbeat()

    def _start_heartbeat(self):
        # Opt-in clients understand the final status envelope after headers are sent.
        if self.headers.get("X-Game-Heartbeat") != "1":
            return
        self._heartbeat_done = threading.Event()
        self._heartbeat_thread = threading.Thread(target=self._heartbeat, daemon=True)
        self._heartbeat_thread.start()

    def _accepts_gzip(self):
        return "gzip" in [item.strip().lower() for item in self.headers.get("Accept-Encoding", "").split(",")]

    def _heartbeat(self):
        try:
            while not self._heartbeat_done.wait(4):
                if not self._streaming:
                    self._streaming = True
                    self.close_connection = True
                    self._chunked = self.request_version == "HTTP/1.1"
                    if self._chunked:
                        self.protocol_version = "HTTP/1.1"
                    self.send_response(200)
                    if self._chunked:
                        self.send_header("Transfer-Encoding", "chunked")
                    self.send_header("Content-Type", "application/json; charset=utf-8")
                    self.send_header("Cache-Control", "no-store")
                    self.send_header("Connection", "close")
                    self.send_header("X-Game-Heartbeat", "1")
                    self._gzip_stream = None
                    if self._accepts_gzip():
                        self.send_header("Content-Encoding", "gzip")
                        self._gzip_stream = zlib.compressobj(level=1, wbits=31)
                    self.end_headers()
                pulse = b" "
                if self._gzip_stream:
                    pulse = self._gzip_stream.compress(pulse) + self._gzip_stream.flush(zlib.Z_SYNC_FLUSH)
                self._write_stream(pulse)
                self.wfile.flush()
        except OSError:
            # A cancelled client must not restart a pending game operation.
            return

    def _write_stream(self, data):
        if not self._chunked:
            self.wfile.write(data)
            return
        for offset in range(0, len(data), 65536):
            chunk = data[offset:offset + 65536]
            self.wfile.write(b"%x\r\n" % len(chunk) + chunk + b"\r\n")

    def _stop_heartbeat(self):
        if getattr(self, "_heartbeat_done", None) is not None:
            self._heartbeat_done.set()
            self._heartbeat_thread.join()
            self._heartbeat_done = None

    def _handle_post(self):
        try:
            self.validate_local_host_header()
            parsed = urllib.parse.urlparse(self.path)
            self.validate_local_post_origin()
            body = self.read_json_body()
            self._start_heartbeat()
            if parsed.path == "/api/start":
                config = ENGINE.model_config()
                if not bool(config.get("start_allowed")):
                    self.send_json(start_gate_rejection_payload(config), status=400)
                    return
                try:
                    self.send_json(ENGINE.start_game(body))
                except RuntimeError as exc:
                    config = ENGINE.model_config()
                    start_allowed = bool(config.get("start_allowed"))
                    status = 500 if start_allowed else 400
                    self.send_json(
                        {
                            "error": str(exc),
                            "public_status": str(exc),
                            "start_allowed": start_allowed,
                            "model_config": config,
                        },
                        status=status,
                    )
                return
            if parsed.path == "/api/directive":
                body = directive_envelope(body)
                if body is None:
                    self.send_json({"part_received": True})
                    return
                session_id = body.get("session_id")
                directive_payload = dict(body)
                directive_payload.pop("session_id", None)
                self.send_json({"projection": ENGINE.apply_directive(session_id, directive_payload)})
                return
            if parsed.path == "/api/stage-directive":
                session_id = body.get("session_id")
                staged_payload = dict(body)
                staged_payload.pop("session_id", None)
                self.send_json(ENGINE.stage_directive_decision(session_id, staged_payload))
                return
            if parsed.path == "/api/reset":
                self.send_json(ENGINE.reset_game(body.get("session_id")))
                return
            if parsed.path == "/api/save":
                self.send_json(ENGINE.save_progress(body.get("session_id"), body.get("save_name")))
                return
            if parsed.path == "/api/load-save":
                result = ENGINE.load_save(body.get("save_id"))
                if body.get("fetch_projection") is True:
                    result = {"session_id": result["session_id"], "save_id": result["save_id"]}
                self.send_json(result)
                return
            if parsed.path == "/api/delete-save":
                self.send_json(ENGINE.delete_save(body.get("save_id"), confirm=body.get("confirm") is True))
                return
            if parsed.path == "/api/quit":
                self.send_json(ENGINE.prepare_shutdown(body.get("session_id")))
                return
            if parsed.path == "/api/model-config":
                self.send_json(ENGINE.update_model_config(body))
                return
            if parsed.path == "/api/model-test":
                self.send_json(ENGINE.test_model_connection(body))
                return
            if parsed.path == "/api/meeting/dialogue":
                self.send_json(meeting_dialogue_entrypoint(body))
                return
            if parsed.path == "/api/frontend-translation":
                self.send_json(frontend_translation_entrypoint(body))
                return
            if parsed.path == "/api/regression":
                require_diagnostic_gate(body, "regression")
                self.send_json(ENGINE.run_regression_samples())
                return
            if parsed.path == "/api/closure-audit":
                require_diagnostic_gate(body, "closure-audit")
                self.send_json(ENGINE.run_closure_audit())
                return
            if parsed.path == "/api/b-replay-audit":
                require_diagnostic_gate(body, "b-replay-audit")
                self.send_json(ENGINE.run_b_level_replay_audit())
                return
            if parsed.path == "/api/directive/compile":
                if not feature_flag_enabled("DIRECTIVE_COMPILER_ENABLED"):
                    self.send_json(
                        {
                            "compile_status": "disabled",
                            "adjudication": {
                                "decision": "reject",
                                "reason": "DIRECTIVE_COMPILER_ENABLED is disabled",
                                "validated_input_specs": [],
                                "rejected_parts": [],
                                "warnings": [],
                                "requires_confirmation": False,
                            },
                            "engine_input_queue": [],
                        },
                        status=403,
                    )
                    return
                month = body.get("month") if isinstance(body.get("month"), dict) else {"month_id": body.get("month_id") or "M01"}
                compiled_response = body.get("compiled_response") if isinstance(body.get("compiled_response"), dict) else None
                result = compile_directive_for_canonical(
                    body.get("directive") if isinstance(body.get("directive"), dict) else body,
                    month=month,
                    timeline_id=body.get("timeline_id") or "main",
                    context=body.get("context") or {},
                    compiled_response=compiled_response,
                    use_llm=compiled_response is None and live_llm_calls_enabled(),
                )
                self.send_json(
                    {
                        "raw_directive": result.get("raw_directive"),
                        "adjudication": result.get("adjudication"),
                        "engine_input_queue": result.get("engine_input_queue"),
                        "compile_status": result.get("compile_status"),
                        "compile_error": result.get("compile_error"),
                    }
                )
                return
            if parsed.path == "/api/counterfactual/validate":
                self.send_json(counterfactual_entrypoint(body.get("intervention") or body))
                return
            if parsed.path == "/api/counterfactual/compile":
                self.send_json(open_counterfactual_compile_entrypoint(body))
                return
            if parsed.path == "/api/freeworld/propose":
                proposal = body.get("proposal") if isinstance(body.get("proposal"), dict) else body
                self.send_json(freeworld_entrypoint(proposal, confirmed=body.get("confirmed") is True))
                return
            if parsed.path == "/api/evidence/dossier":
                provider = MockWebResearchProvider(body.get("mock_documents") or None)
                self.send_json(build_evidence_dossier(body.get("query_plan") or body, provider=provider))
                return
            if parsed.path == "/api/evidence/external-input":
                dossier = body.get("dossier")
                if not isinstance(dossier, dict):
                    provider = MockWebResearchProvider(body.get("mock_documents") or None)
                    dossier = build_evidence_dossier(body.get("query_plan") or body, provider=provider)
                self.send_json(
                    external_input_spec_from_dossier(
                        dossier,
                        applicable_month=body.get("applicable_month") or "",
                        allowed_effect_surface=body.get("allowed_effect_surface") or [],
                    )
                )
                return
            self.send_error_json(404, Exception("not found"))
        except ClientRequestError as exc:
            self.send_error_json(exc.status_code, exc)
        except ValueError as exc:
            client_error = client_request_error_from_value_error(exc)
            if client_error:
                self.send_error_json(client_error.status_code, client_error)
            else:
                self.send_error_json(500, exc)
        except Exception as exc:
            self.send_error_json(500, exc)

    def serve_static(self, path):
        if path in ("", "/"):
            path = "/index.html"
        safe = Path(urllib.parse.unquote(path).lstrip("/"))
        root = FRONTEND_ROOT.resolve()
        target = (root / safe).resolve()
        try:
            target.relative_to(root)
        except ValueError:
            self.send_error_json(403, Exception("forbidden"))
            return
        if not target.exists() or not target.is_file():
            self.send_error_json(404, Exception("not found"))
            return
        content_type = mimetypes.guess_type(str(target))[0] or "application/octet-stream"
        content_header = content_type
        if content_type.startswith("text/") or content_type in {
            "application/javascript",
            "application/json",
            "image/svg+xml",
        }:
            content_header = content_type + "; charset=utf-8"
        file_size = target.stat().st_size
        range_header = self.headers.get("Range", "")
        byte_range = parse_byte_range(range_header, file_size) if range_header else None
        if range_header and byte_range is None:
            self.send_response(416)
            self.send_header("Content-Range", f"bytes */{file_size}")
            self.send_header("Accept-Ranges", "bytes")
            self.end_headers()
            return
        if byte_range:
            start, end = byte_range
            length = end - start + 1
            with target.open("rb") as source:
                source.seek(start)
                data = source.read(length)
            self.send_response(206)
            self.send_header("Content-Type", content_header)
            self.send_header("Content-Length", str(length))
            self.send_header("Content-Range", f"bytes {start}-{end}/{file_size}")
            self.send_header("Accept-Ranges", "bytes")
            self.end_headers()
            self.wfile.write(data)
            return
        data = target.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", content_header)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Accept-Ranges", "bytes")
        if target.suffix in {".html", ".js", ".css"}:
            self.send_header("Cache-Control", "no-store, no-cache, must-revalidate, max-age=0")
            self.send_header("Pragma", "no-cache")
            self.send_header("Expires", "0")
        self.end_headers()
        self.wfile.write(data)

    def read_json_body(self):
        try:
            length = int(self.headers.get("Content-Length", "0") or 0)
        except (TypeError, ValueError) as exc:
            raise BadJson("invalid Content-Length") from exc
        if length < 0:
            raise BadJson("invalid Content-Length")
        if length == 0:
            return {}
        if length > MAX_JSON_BODY_BYTES:
            raise PayloadTooLarge("request body too large")
        raw = self.rfile.read(length).decode("utf-8")
        try:
            payload = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise BadJson("invalid JSON request body") from exc
        if not isinstance(payload, dict):
            raise BadJson("JSON request body must be an object")
        return payload

    def validate_local_post_origin(self):
        origin = self.headers.get("Origin") or self.headers.get("Referer") or ""
        if not origin:
            return
        parsed = urllib.parse.urlparse(origin)
        host = parsed.hostname
        if host not in LOCAL_HOSTS:
            raise ForbiddenRequest("cross-origin request blocked")

    def validate_local_host_header(self):
        host_header = self.headers.get("Host") or ""
        if not host_header:
            return
        parsed = urllib.parse.urlparse("//" + host_header)
        host = parsed.hostname
        if host and host not in LOCAL_HOSTS:
            raise ForbiddenRequest("non-local host header blocked")

    def send_json(self, payload, status=200):
        self._stop_heartbeat()
        if getattr(self, "_streaming", False):
            response = {"status": status, "payload": payload}
            data = json.dumps(response, ensure_ascii=False).encode("utf-8")
            if self._gzip_stream:
                data = self._gzip_stream.compress(data) + self._gzip_stream.flush()
            try:
                self._write_stream(data)
                if self._chunked:
                    self.wfile.write(b"0\r\n\r\n")
            except OSError:
                pass
            return
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        if len(data) >= 16384 and self._accepts_gzip():
            data = zlib.compress(data, level=1, wbits=31)
            self.send_header("Content-Encoding", "gzip")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def send_error_json(self, status, exc):
        if status >= 500:
            traceback.print_exc()
        message = str(exc) or exc.__class__.__name__
        if status >= 500:
            error_id = "ERR-%s" % os.urandom(4).hex()
            sys.stderr.write(
                json.dumps(
                    {
                        "event": "http_error",
                        "error_id": error_id,
                        "status": status,
                        "exception_type": exc.__class__.__name__,
                        "path": self.path,
                    },
                    ensure_ascii=False,
                )
                + "\n"
            )
            self.send_json({"error": "internal server error", "error_id": error_id}, status=status)
            return
        body = {"error": message}
        if isinstance(exc, (InvalidMeeting, ConflictRequest)):
            body["public_status"] = message
        self.send_json(body, status=status)

    def log_message(self, fmt, *args):
        sys.stderr.write("[%s] %s\n" % (self.log_date_time_string(), fmt % args))


def one(params, name):
    values = params.get(name) or []
    if not values:
        raise ClientRequestError("missing query parameter: %s" % name)
    return values[0]


def client_request_error_from_value_error(exc):
    message = str(exc) or exc.__class__.__name__
    if message in {"unknown session_id", "unknown save_id"}:
        return MissingResource(message)
    if message in {
        "long-run game already reached 2026-04",
        "本轮月度材料已经结束，请查看总结后重置本地档案。",
        "本期卷宗已变更，请重新载入最新月报。",
        "存档数据不连续", "存档会话不匹配", "存档数据不完整",
        "存档月份不匹配", "存档缺少本月材料",
        "本月尚未完成入档，请等待月报生成后再保存。",
    }:
        return ConflictRequest(message)
    if message in {
        "表决名单与开会时正式委员名册不符或有重复，未入档。",
        "表决记录有未辨明的票项，未入档。",
        "未付表决的议题不得计票，已表决事项须列全出席、缺席和回避记录。",
        "送审件与本月收文簿不符，未入档。",
        "审议记录有重复或与原件不符，未入档。",
        "会议结论与逐人表决记载不符，未入档。",
        "已通过的文件缺少议定正文，未入档。",
        "尚有文件未列入审议记录，未入档。",
    }:
        return InvalidMeeting(message)
    if message == "delete save requires explicit confirmation":
        return ForbiddenRequest(message)
    return None


def require_diagnostic_gate(body, action):
    if not isinstance(body, dict) or body.get("confirm") is not True:
        raise ForbiddenRequest("%s requires confirm=true" % action)
    requested = str(body.get("diagnostic_action") or action)
    if requested != action:
        raise ForbiddenRequest("%s diagnostic_action mismatch" % action)


def parse_byte_range(header, file_size):
    if not header.startswith("bytes=") or file_size <= 0:
        return None
    spec = header.removeprefix("bytes=").split(",", 1)[0].strip()
    if "-" not in spec:
        return None
    start_text, end_text = spec.split("-", 1)
    try:
        if start_text == "":
            suffix = int(end_text)
            if suffix <= 0:
                return None
            start = max(file_size - suffix, 0)
            end = file_size - 1
        else:
            start = int(start_text)
            end = file_size - 1 if end_text == "" else int(end_text)
        if start < 0 or end < start or start >= file_size:
            return None
        return start, min(end, file_size - 1)
    except ValueError:
        return None


def run_server(port, port_file=None):
    global ENGINE
    ensure_local_dirs()
    ENGINE = SimulationEngine(reset_on_startup=False)
    server = bind_server(port)
    actual_port = server.server_address[1]
    url = "http://127.0.0.1:%d/" % actual_port
    if port_file:
        write_port_file(port_file, actual_port, url)
    print("历史模拟器：戈尔巴乔夫时代 已启动: %s" % url, flush=True)
    print("本地数据库位于: %s" % (LOCAL_STATE_ROOT / "simulation.sqlite3"), flush=True)
    server.serve_forever()


def bind_server(port):
    if port <= 0:
        ports = [0]
    else:
        ports = [port] + [candidate for candidate in range(port + 1, port + 51)] + [0]
    last_exc = None
    for candidate in ports:
        try:
            return ThreadingHTTPServer(("127.0.0.1", candidate), Handler)
        except OSError as exc:
            last_exc = exc
            continue
    raise last_exc


def write_port_file(port_file, actual_port, url):
    target = Path(port_file)
    target.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "port": actual_port,
        "url": url,
        "pid": os.getpid(),
        "ready": True,
    }
    target.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=0)
    parser.add_argument("--port-file")
    args = parser.parse_args()
    run_server(args.port, args.port_file)


if __name__ == "__main__":
    main()
