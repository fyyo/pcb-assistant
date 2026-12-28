"""Unit tests for unified LanceDB Parent-Child Hybrid Engine + ONNX dense embeddings."""
from __future__ import annotations

import base64
import json
from pathlib import Path
import tempfile
import threading
import unittest
from urllib.request import Request, urlopen

import pcb_assistant.catalog.cli as catalog_cli
import pcb_assistant.catalog.embeddings as catalog_embeddings
import pcb_assistant.catalog.lance_store as lance_store
import pcb_assistant.catalog.reranker as catalog_reranker
import pcb_assistant.interfaces.web_workbench as web_workbench
from tests.phase6_test_fixtures import SyntheticCatalogTestCase

try:
    import lancedb as _lancedb  # noqa: F401
    _HAS_LANCEDB = True
except ImportError:
    _HAS_LANCEDB = False


def _http_json(url: str, *, method: str = "GET", body: dict | None = None):
    data = None if body is None else json.dumps(body, ensure_ascii=False).encode("utf-8")
    req = Request(url, data=data, headers={"Content-Type": "application/json"}, method=method)
    with urlopen(req, timeout=15) as resp:
        return resp.status, json.loads(resp.read().decode("utf-8"))


class LanceStoreUnitTests(SyntheticCatalogTestCase):
    def test_parent_child_chunker_filters_ocr_fragments_and_pins_table_headers(self):
        # 1. Tiny broken OCR fragments on KNOWLEDGE units are filtered out at index time
        self.assertEqual(lance_store.chunk_document_text("[实体]面靶标)", doc_type="KNOWLEDGE"), [])
        self.assertEqual(lance_store.chunk_document_text("1 组靶标", doc_type="KNOWLEDGE"), [])

        # 2. Multi-row tabular content pins header onto every table chunk
        header = "板材型号 | PP规格 | 升温速率 | 高压压力 | 保温时间"
        rows = [f"IT-180A | 1080 | {1.5 + (i % 3) * 0.2:.1f}C/min | 25kg/cm2 | {60 + i}min" for i in range(30)]
        table_text = "\n".join([header, *rows])
        chunks = lance_store.chunk_document_text(table_text, doc_type="KNOWLEDGE", target_chars=300)
        self.assertGreaterEqual(len(chunks), 2)
        for ch in chunks:
            self.assertTrue(ch["is_table"])
            self.assertIn("板材型号", ch["text"])
            self.assertIn("升温速率", ch["text"])

        # 3. Long mail is split cleanly with exact char offsets
        long_mail = "\n".join(
            f"第{i}段：8层板 IT-180A 压合后板边出现白斑，1080 PP 升温速率偏快导致局部树脂饥饿与流胶异常。"
            for i in range(40)
        )
        m_chunks = lance_store.chunk_document_text(long_mail, doc_type="MAIL", target_chars=400)
        self.assertGreaterEqual(len(m_chunks), 3)
        self.assertEqual(m_chunks[0]["char_start"], 0)
        self.assertGreater(m_chunks[-1]["char_end"], m_chunks[0]["char_end"])

    def test_extract_pcb_facets_parses_material_pp_layers_and_defects(self):
        facets = lance_store.extract_pcb_facets(
            "8层板 IT-180A 压合异常",
            "采用 1080 与 2116 PP 叠构，压合后板边白斑并伴随局部缺胶与翘曲。",
        )
        self.assertIn("|IT-180A|", facets["materials"])
        self.assertIn("|1080|", facets["pp_specs"])
        self.assertIn("|2116|", facets["pp_specs"])
        self.assertEqual(facets["layer_count"], 8)
        self.assertIn("|white_spot|", facets["defect_types"])
        self.assertIn("|resin_starvation|", facets["defect_types"])
        self.assertIn("|warpage|", facets["defect_types"])

    @unittest.skipUnless(_HAS_LANCEDB, "lancedb optional dependency not installed")
    def test_lancedb_build_hybrid_search_and_hot_delta_import_integrate_with_catalog_and_web(self):
        # 1. Build unified LanceDB index from synthetic read-only SQLite catalog
        receipt = lance_store.build_lance_index(self.catalog, backend="local_semantic_hash")
        self.assertEqual(receipt["status"], "built")
        self.assertGreater(receipt["chunks"], 0)
        self.assertGreater(receipt["documents"], 0)

        st = lance_store.lance_status(self.catalog)
        self.assertTrue(st["present"])
        self.assertEqual(st["chunks"], receipt["chunks"])

        # 2. Hot-import a brand-new SOP document directly into LanceDB without mutating catalog.sqlite3
        new_doc_bytes = (
            "型号 | PP规格 | 推荐升温速率 | 高压压力\n"
            "M6G-ULTRA | 1078 | 1.8C/min | 28kg/cm2\n"
            "压合异常对策：针对 12层板 M6G-ULTRA 板边微裂纹与白斑，建议将升温速率控制在 1.8C/min 以下。\n"
        ).encode("utf-8")
        imp = lance_store.lance_ingest_bytes(
            self.catalog,
            filename="m6g_ultra_sop.txt",
            raw_bytes=new_doc_bytes,
            title="M6G-ULTRA 12层板压合规范",
            tags=["M6G-ULTRA", "压合规范"],
        )
        self.assertEqual(imp["status"], "imported")
        self.assertEqual(imp["engine"], "lancedb")
        self.assertFalse(imp["catalog_mutated"])

        # 3. Unified catalog_cli.search() returns BOTH catalog docs (RRF) and newly imported LanceDB delta doc
        res = catalog_cli.search(self.catalog, "M6G-ULTRA 12层板 白斑", limit=10)
        found_ids = [r["doc_id"] for r in res["results"]]
        self.assertIn(imp["doc_id"], found_ids)
        self.assertTrue(res.get("hybrid_reranked"))

        # 4. catalog_cli.document() reads the incremental parent doc cleanly from LanceDB delta_docs
        doc = catalog_cli.document(self.catalog, imp["doc_id"])
        self.assertEqual(doc["title"], "M6G-ULTRA 12层板压合规范")
        self.assertIn("28kg/cm2", doc["original_text"])

        # 5. Rebuilding LanceDB index preserves existing delta_docs automatically
        rebuilt = lance_store.build_lance_index(self.catalog, backend="local_semantic_hash")
        self.assertEqual(rebuilt["delta_documents"], 1)

        # 6. Web Workbench /api/storage-status and /api/lance/import endpoints work end-to-end
        with tempfile.TemporaryDirectory() as tmp:
            server = web_workbench.create_server(
                host="127.0.0.1",
                port=0,
                catalog_directory=self.catalog,
                cases_dir=Path(tmp) / "cases",
                profile_path=Path(tmp) / "agent_profile.json",
                feedback_root=Path(tmp) / "feedback",
                toolset="single",
            )
            threading.Thread(target=server.serve_forever, daemon=True).start()
            host, port = server.server_address[:2]
            base = f"http://{host}:{port}"
            try:
                status, st_json = _http_json(base + "/api/storage-status")
                self.assertEqual(status, 200)
                self.assertTrue(st_json["lancedb"]["present"])
                self.assertEqual(st_json["lancedb"]["delta_documents"], 1)

                status, imp_resp = _http_json(
                    base + "/api/lance/import",
                    method="POST",
                    body={
                        "filename": "tu872_note.txt",
                        "title": "TU-872 压合试验记录",
                        "content_base64": base64.b64encode(
                            "TU-872 8层板使用 2116 PP 压合试验，真空度保持 -0.098MPa，无气泡分层。".encode("utf-8")
                        ).decode("ascii"),
                    },
                )
                self.assertEqual(status, 200)
                self.assertEqual(imp_resp["engine"], "lancedb")

                # List & delete hot-imported delta docs via REST API
                status, listed = _http_json(base + "/api/lance/docs")
                self.assertEqual(status, 200)
                self.assertTrue(any(d["doc_id"] == imp_resp["doc_id"] for d in listed["docs"]))

                status, del_resp = _http_json(
                    base + f"/api/lance/docs/{imp_resp['doc_id']}/delete",
                    method="POST",
                    body={},
                )
                self.assertEqual(status, 200)
                self.assertEqual(del_resp["status"], "deleted")
                status, listed2 = _http_json(base + "/api/lance/docs")
                self.assertFalse(any(d["doc_id"] == imp_resp["doc_id"] for d in listed2["docs"]))
            finally:
                server.shutdown()
                server.server_close()

    def test_reranker_demotes_non_process_noise_below_pcb_engineering_docs(self):
        noisy = {"doc_id": "D1", "title": "PDF 附件/第2页", "preview": "股东或员工身份表 行动电话 传真号码 离职员工"}
        sched = {"doc_id": "D2", "title": "PNG OCR 补充 1", "preview": "六重要量產6件 交貨日期及數量 目前站别 进度正常"}
        good = {"doc_id": "D3", "title": "IT-180A 白斑排障", "preview": "8层板 IT-180A 压合后板边白斑与 1080 PP 升温速率排查规范"}
        self.assertLess(catalog_reranker.noise_penalty_multiplier(noisy["title"], noisy["preview"]), 0.6)
        self.assertGreater(catalog_reranker.noise_penalty_multiplier(good["title"], good["preview"]), 1.0)
        ranked = catalog_reranker.rerank_search_results("8层板 IT-180A 白斑排查", [noisy, sched, good])
        self.assertEqual(ranked[0]["doc_id"], "D3")

    def test_onnx_bge_dense_encoder_when_weights_present(self):
        if not catalog_embeddings.onnx_model_available():
            self.skipTest("Local ONNX BGE-small-zh weights not present in this environment")
        q_mat, backend, model, dim = catalog_embeddings.embed_texts(
            ["烤完板子以后边角一层层鼓起来"], backend="onnx_bge", is_query=True
        )
        p_mat, _, _, _ = catalog_embeddings.embed_texts(
            ["吸湿受潮导致高温回流后板边分层爆板", "今天天气晴朗适合郊游"],
            backend="onnx_bge",
            is_query=False,
        )
        self.assertEqual(backend, "onnx_bge")
        self.assertEqual(dim, 512)
        self.assertGreater(float(p_mat[0] @ q_mat[0]), float(p_mat[1] @ q_mat[0]) + 0.12)


if __name__ == "__main__":
    unittest.main()
