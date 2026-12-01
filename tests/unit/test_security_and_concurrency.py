"""Unit tests for P0/P1 security hardening, thread safety, lifespan cleanup, and typed outputs."""

import ast
import asyncio
import json
import logging
import threading
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from pydantic import SecretStr
from starlette.testclient import TestClient

from ovirt_mcp.client.connection import OvirtClient
from ovirt_mcp.client.exceptions import OvirtMCPError
from ovirt_mcp.config import OvirtConfig
from ovirt_mcp.models.system import SystemStatus
from ovirt_mcp.server import (
    OvirtMCPServer,
    StaticBearerTokenVerifier,
    _server_lifespan,
    mcp,
    ovirt_test_connection,
)
from ovirt_mcp.tool_metadata import poll_until, report_polling_progress
from ovirt_mcp.tools.guards import audit_log


def _make_config(
    *,
    insecure: bool = False,
    ca_file: Path | None = None,
    auto_download_ca: bool = False,
    audit_log_file: Path | None = None,
) -> OvirtConfig:
    return OvirtConfig(
        ovirt_url="https://ovirt.example.com/ovirt-engine/api",
        ovirt_username="admin@internal",
        ovirt_password=SecretStr("test-password"),
        ovirt_insecure=insecure,
        ovirt_ca_file=ca_file,
        ovirt_auto_download_ca=auto_download_ca,
        ovirt_audit_log_file=audit_log_file,
    )


class TestTlsFailClosedAndThreadIsolation:
    """Verify fail-closed TLS behavior and per-thread SDK connection isolation."""

    def test_fail_closed_tls_when_ca_download_returns_none(self) -> None:
        cfg = _make_config(insecure=False, ca_file=None, auto_download_ca=True)
        client = OvirtClient(cfg)
        mock_conn = MagicMock()

        with (
            patch.object(client, "download_ca_cert", return_value=None) as mock_dl,
            patch("ovirt_mcp.client.connection.sdk.Connection", return_value=mock_conn) as mock_sdk,
        ):
            conn = client.get_connection()

        mock_dl.assert_called_once()
        mock_sdk.assert_called_once()
        _, kwargs = mock_sdk.call_args
        assert kwargs["insecure"] is False
        assert kwargs["ca_file"] is None
        assert conn is mock_conn

    def test_download_ca_cert_rejects_incomplete_pem(self, tmp_path: Path) -> None:
        cfg = _make_config(insecure=False, ca_file=None, auto_download_ca=True)
        client = OvirtClient(cfg)

        class _FakeResp:
            status = 200

            def read(self) -> bytes:
                return b"-----BEGIN CERTIFICATE-----\ntruncated-data-without-end"

            def __enter__(self) -> "_FakeResp":
                return self

            def __exit__(self, *args: object) -> None:
                return None

        with (
            patch("urllib.request.urlopen", return_value=_FakeResp()),
            patch("pathlib.Path.home", return_value=tmp_path),
        ):
            result = client.download_ca_cert()

        assert result is None
        cache_file = tmp_path / ".ovirt_mcp" / "ca.pem"
        assert not cache_file.exists()

    def test_thread_isolated_connections_and_close_all(self) -> None:
        cfg = _make_config(insecure=False, ca_file=None, auto_download_ca=False)
        client = OvirtClient(cfg)

        created_conns: list[MagicMock] = [MagicMock(), MagicMock()]
        barrier = threading.Barrier(2)
        seen_ids: list[int] = []
        seen_lock = threading.Lock()

        def worker() -> None:
            barrier.wait(timeout=5)
            conn = client.get_connection()
            with seen_lock:
                seen_ids.append(id(conn))

        with patch("ovirt_mcp.client.connection.sdk.Connection", side_effect=created_conns):
            t1 = threading.Thread(target=worker)
            t2 = threading.Thread(target=worker)
            t1.start()
            t2.start()
            t1.join(timeout=5)
            t2.join(timeout=5)

        assert len(seen_ids) == 2
        assert seen_ids[0] != seen_ids[1]
        assert len(client._connections) == 2
        assert client.is_connected is True

        client.close()
        assert client._connections == []
        assert client.is_connected is False
        created_conns[0].close.assert_called_once()
        created_conns[1].close.assert_called_once()


class TestAuditLogThreadSafety:
    """Verify audit_log serializes concurrent file writes safely."""

    def test_concurrent_audit_log_writes_produce_valid_jsonl(self, tmp_path: Path) -> None:
        audit_file = tmp_path / "audit.jsonl"
        cfg = _make_config(audit_log_file=audit_file)

        def writer(worker_idx: int) -> None:
            for item in range(10):
                audit_log(
                    "unit_test_action",
                    f"target-{worker_idx}-{item}",
                    {"worker": worker_idx, "seq": item},
                    "SUCCESS",
                )

        with patch("ovirt_mcp.tools.guards.get_config", return_value=cfg):
            threads = [threading.Thread(target=writer, args=(idx,)) for idx in range(8)]
            for t in threads:
                t.start()
            for t in threads:
                t.join(timeout=10)

        lines = audit_file.read_text(encoding="utf-8").splitlines()
        assert len(lines) == 80
        parsed = [json.loads(line) for line in lines]
        assert all(entry["action"] == "unit_test_action" for entry in parsed)


class TestBearerAuthAndLifespan:
    """Verify network Bearer authentication, unauthenticated warning, and lifespan shutdown."""

    def test_static_bearer_token_verifier(self) -> None:
        verifier = StaticBearerTokenVerifier("super-secret-token")

        valid = asyncio.run(verifier.verify_token("super-secret-token"))
        invalid = asyncio.run(verifier.verify_token("wrong-token"))

        assert valid is not None
        assert valid.client_id == "ovirt-mcp-client"
        assert invalid is None

    def test_sse_app_enforces_bearer_auth(self) -> None:
        server = OvirtMCPServer("ovirt-auth-test")
        server.configure_network_auth("top-secret-token", host="127.0.0.1", port=8000)

        with TestClient(server.sse_app()) as client:
            no_auth = client.post("/messages/")
            wrong_auth = client.post(
                "/messages/",
                headers={"Authorization": "Bearer wrong-token"},
            )
            valid_auth = client.post(
                "/messages/",
                headers={"Authorization": "Bearer top-secret-token"},
            )

        assert no_auth.status_code == 401
        assert wrong_auth.status_code == 401
        assert valid_auth.status_code != 401

    def test_non_loopback_without_auth_logs_warning(self, caplog: pytest.LogCaptureFixture) -> None:
        server = OvirtMCPServer("ovirt-warn-test")
        with caplog.at_level(logging.WARNING, logger="ovirt_mcp.server"):
            server.configure_network_auth(None, host="0.0.0.0", port=8000)

        assert any("without MCP_AUTH_TOKEN" in rec.message for rec in caplog.records)

    def test_server_lifespan_closes_ovirt_client(self) -> None:
        mock_client = MagicMock()

        async def _run() -> None:
            async with _server_lifespan(mcp):
                pass

        with patch("ovirt_mcp.server.get_client", return_value=mock_client):
            asyncio.run(_run())

        mock_client.close.assert_called_once()


class TestTypedSystemStatusAndPollingProgress:
    """Verify typed SystemStatus return model and polling progress updates."""

    def test_ovirt_test_connection_returns_system_status_model(self) -> None:
        payload = {
            "status": "connected",
            "product_name": "oVirt Engine",
            "version": "4.5.0",
            "url": "https://ovirt.example.com/ovirt-engine/api",
            "username": "admin@internal",
        }
        mock_client = MagicMock()
        mock_client.test_connection.return_value = payload

        with patch("ovirt_mcp.server.get_client", return_value=mock_client):
            result = ovirt_test_connection()

        assert isinstance(result, SystemStatus)
        assert result.status == "connected"
        assert result.version == "4.5.0"

    def test_report_polling_progress_bounds(self) -> None:
        with patch("ovirt_mcp.tool_metadata.report_tool_progress") as mock_report:
            report_polling_progress(start_time=100.0, timeout_seconds=100.0, message="In flight")
            report_polling_progress(
                start_time=100.0, timeout_seconds=100.0, message="Done", completed=True
            )

        assert mock_report.call_count == 2
        first_pct, first_total, first_msg = mock_report.call_args_list[0].args
        assert 5.0 <= first_pct <= 95.0
        assert first_total == 100.0
        assert first_msg == "In flight"

        assert mock_report.call_args_list[1].args == (100.0, 100.0, "Done")

    def test_poll_until_retries_transient_errors_and_reports_progress(self) -> None:
        attempts = 0

        def check_fn(_elapsed: float) -> str | None:
            nonlocal attempts
            attempts += 1
            if attempts == 1:
                raise ConnectionError("temporary blip")
            if attempts == 2:
                return None
            return "ok"

        with (
            patch("ovirt_mcp.tool_metadata.time.sleep") as mock_sleep,
            patch("ovirt_mcp.tool_metadata.report_polling_progress") as mock_progress,
        ):
            outcome = poll_until(
                60.0,
                1.0,
                check_fn,
                "Waiting",
                "Ready",
            )

        assert outcome == "ok"
        assert attempts == 3
        assert mock_sleep.call_count == 3
        assert any(call.kwargs.get("completed") is True for call in mock_progress.call_args_list)

    def test_poll_until_propagates_ovirt_mcp_error_immediately(self) -> None:
        def failing_check(_elapsed: float) -> str | None:
            raise OvirtMCPError("status illegal")

        with (
            patch("ovirt_mcp.tool_metadata.time.sleep"),
            pytest.raises(OvirtMCPError, match="status illegal"),
        ):
            poll_until(60.0, 1.0, failing_check, "Waiting")


class TestMcpToolStrictTypingContract:
    """Enforce zero raw dict / Any return schemas across all registered MCP tools."""

    def test_all_mcp_tools_use_strict_typed_returns_and_annotated_params(self) -> None:
        server_path = Path(__file__).resolve().parents[2] / "src" / "ovirt_mcp" / "server.py"
        tree = ast.parse(server_path.read_text(encoding="utf-8"))

        bad_returns: list[tuple[str, str]] = []
        missing_param_annotations: list[tuple[str, str]] = []

        for node in tree.body:
            if not isinstance(node, ast.FunctionDef):
                continue
            is_tool = any(
                (isinstance(d, ast.Call) and getattr(d.func, "attr", "") == "tool")
                or getattr(d, "attr", "") == "tool"
                for d in node.decorator_list
            )
            if not is_tool:
                continue

            ret_str = ast.unparse(node.returns) if node.returns else "NONE"
            if ret_str == "NONE" or "Any" in ret_str or "dict" in ret_str:
                bad_returns.append((node.name, ret_str))

            for arg in node.args.args:
                if arg.annotation is None:
                    missing_param_annotations.append((node.name, arg.arg))

        assert bad_returns == [], f"Untyped/dict/Any tool returns found: {bad_returns}"
        assert missing_param_annotations == [], (
            f"Missing parameter type annotations: {missing_param_annotations}"
        )
