"""Unit tests for Sidecar semantic vector RRF search and Delta SQLite overlay."""
from __future__ import annotations

import base64
import json
from pathlib import Path
import tempfile
import threading
import unittest
from urllib.request import Request, urlopen

import pcb_assistant.catalog.cli as catalog_cli
from pcb_assistant.catalog.common import digest_file
import pcb_assistant.catalog.delta as catalog_delta
import pcb_assistant.catalog.vectors as catalog_vectors
import pcb_assistant.interfaces.web_workbench as web_workbench
from tests.phase6_test_fixtures import SyntheticCatalogTestCase


def _http_json(url: str, *, method: str = "GET", body: dict | None = None):
    data = None if body is None else json.dumps(body, ensure_ascii=False).encode("utf-8")
    req = Request(url, data=data, headers={"Content-Type": "application/json"}, method=method)
    with urlopen(req, timeout=15) as resp:
        return resp.status, json.loads(resp.read().decode("utf-8"))


class VectorsAndDeltaTests(SyntheticCatalogTestCase):
    def test_sidecar_vectors_rrf_rescues_colloquial_query_without_mutating_catalog(self):
        base_db = self.catalog / "catalog.sqlite3"
        before_sha = digest_file(base_db)

        status = catalog_vectors.build_sidecar_index(self.catalog, backend="local_semantic_hash")
        self.assertTrue(status["present"])
        self.assertGreater(status["documents"], 0)
        self.assertEqual(digest_file(base_db), before_sha)

        # Colloquial query ("发白起雾") shares the canonical measling concept axis with "白斑"
        sem_hits = catalog_vectors.semantic_search(self.catalog, "板边发白起雾", limit=5)
        self.assertGreater(len(sem_hits), 0)

        res = catalog_cli.search(self.catalog, "板边发白起雾", limit=5)
        self.assertGreater(len(res["results"]), 0)
        self.assertTrue(res.get("hybrid_reranked"))

        # Clean up sidecar so sibling tests see the pristine synthetic catalog
        catalog_vectors.sidecar_path(self.catalog).unlink(missing_ok=True)

    def test_delta_overlay_ingests_and_unions_search_and_document_without_mutating_catalog(self):
        base_db = self.catalog / "catalog.sqlite3"
        before_sha = digest_file(base_db)

        added = catalog_delta.delta_add_document(
            self.catalog,
            title="2026新版高Tg压合规范",
            text="针对特氟龙高频混压板，采用分段升温速率 1.8 C/min，避免板边白斑与微裂纹。",
            doc_type="KNOWLEDGE",
            source_type="attachment",
            tags=("lamination",),
        )
        self.assertEqual(added["status"], "added")
        self.assertEqual(digest_file(base_db), before_sha)

        st = catalog_delta.delta_status(self.catalog)
        self.assertTrue(st["present"])
        self.assertEqual(st["documents"], 1)

        found = catalog_cli.search(self.catalog, "特氟龙高频混压板", limit=10)
        doc_ids = [r["doc_id"] for r in found["results"]]
        self.assertIn(added["doc_id"], doc_ids)

        full_doc = catalog_cli.document(self.catalog, added["doc_id"])
        self.assertEqual(full_doc["doc_id"], added["doc_id"])
        self.assertEqual(full_doc["overlay"], "delta")
        self.assertIn("分段升温速率", full_doc["original_text"])

        # Clean up delta file so sibling tests see the pristine synthetic catalog
        catalog_delta.delta_path(self.catalog).unlink(missing_ok=True)

    def test_web_storage_status_delta_import_and_vectors_build_endpoints(self):
        with tempfile.TemporaryDirectory() as tmp:
            server = web_workbench.create_server(
                host="127.0.0.1",
                port=0,
                catalog_directory=self.catalog,
                cases_dir=Path(tmp) / "cases",
                profile_path=Path(tmp) / "agent_profile.json",
                feedback_root=Path(tmp) / "feedback",
            )
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            host, port = server.server_address[:2]
            base = f"http://{host}:{port}"
            try:
                code, st = _http_json(base + "/api/storage-status")
                self.assertEqual(code, 200)
                self.assertIn("sidecar_vectors", st)
                self.assertIn("delta_overlay", st)

                txt = "新批次高频板压合管控标准：真空度保持 -0.095 MPa 以上。\n".encode("utf-8")
                code, imported = _http_json(
                    base + "/api/delta/import",
                    method="POST",
                    body={
                        "filename": "hf_spec.txt",
                        "title": "高频板压合管控标准",
                        "content_base64": base64.b64encode(txt).decode("ascii"),
                    },
                )
                self.assertEqual(code, 200)
                self.assertEqual(imported["overlay"], "delta")

                code, vec_st = _http_json(
                    base + "/api/vectors/build",
                    method="POST",
                    body={"backend": "local_semantic_hash"},
                )
                self.assertEqual(code, 200)
                self.assertTrue(vec_st["present"])
            finally:
                server.shutdown()
                server.server_close()
                catalog_delta.delta_path(self.catalog).unlink(missing_ok=True)
                catalog_vectors.sidecar_path(self.catalog).unlink(missing_ok=True)


if __name__ == "__main__":
    unittest.main()
