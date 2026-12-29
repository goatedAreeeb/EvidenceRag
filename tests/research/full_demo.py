"""Explicit full-corpus application smoke check. No evaluation query is required."""

import unittest

import httpx

from evidencerag.api.routes import create_app


class FullDemo(unittest.IsolatedAsyncioTestCase):
    async def test_scifact(self):
        transport = httpx.ASGITransport(app=create_app())
        async with httpx.AsyncClient(
            transport=transport, base_url="http://127.0.0.1:18765"
        ) as client:
            ready = (await client.get("/ready")).json()
            self.assertEqual(ready["documents"], 5183)
            experiment = (await client.get("/v1/experiments")).json()
            self.assertEqual(experiment["audit"]["v2"]["n"], 150)
            self.assertEqual(experiment["audit"]["v2"]["joint"], 23)
            self.assertEqual(experiment["audit"]["v1"]["joint"], 2)
            self.assertEqual(experiment["held_out"]["insufficient"]["insufficient"], 103)
            payload = {
                "corpus_id": "scifact",
                "query": "Sleep deprivation impairs memory.",
                "verifier": "v2",
            }
            check = (await client.post("/v1/answers", json=payload)).json()
            self.assertEqual(check["verification_id"], ready["v2_verification_id"])
            self.assertNotEqual(check["verification_id"], ready["verification_id"])
            for c in check["claims"][0]["citations"]:
                raw = (await client.get("/v1/evidence/" + c["span_id"])).json()
                self.assertEqual(raw["text"][c["start"] : c["end"]], c["quote"])
            invalid = await client.post("/v1/answers", json={**payload, "strategy": "bm25"})
            self.assertEqual(invalid.status_code, 422)
            runs = (await client.get("/v1/experiments")).json()["runs"]
            self.assertEqual([r["sample_count"] for r in runs], [743, 300])
            for run in runs:
                self.assertEqual(run["config_id"], ready["retrieval_id"])
                self.assertEqual(set(run["results"]), {"bm25", "dense", "hybrid", "reranked"})
            for text, route in [
                ("Sleep deprivation impairs memory.", "claim"),
                ("sleep quality versus memory consolidation", "comparison"),
                ("physical activity then blood pressure", "multi_hop"),
            ]:
                response = await client.post(
                    "/v1/answers", json={"query": text, "corpus_id": "scifact"}
                )
                self.assertEqual(response.status_code, 200)
                body = response.json()
                self.assertEqual(body["trace"]["route"], route)
                self.assertEqual(body["dataset_manifest_id"], ready["dataset_manifest_id"])
                self.assertEqual(body["verification_id"], ready["verification_id"])
                hit = body["trace"]["steps"][0]["hits"][0]
                source = (await client.get("/v1/evidence/" + hit["span_id"])).json()
                self.assertEqual(hit["document_id"], source["document_id"])
                raw = await client.get("/v1/reports/" + body["report_id"] + "?download=true")
                self.assertEqual(raw.content, response.content)
