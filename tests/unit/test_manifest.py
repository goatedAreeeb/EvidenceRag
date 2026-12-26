import unittest
from dataclasses import FrozenInstanceError, replace

from evidencerag.core import ValidationError, sha256
from evidencerag.ingest.manifest import Passage, _judgments, _partition, _records, load_dataset
from evidencerag.ingest.sources import Source, read_source


class ParserTests(unittest.TestCase):
    def test_duplicate_keys_ids_empty_and_oversized_records(self):
        line = b'{"_id":"1","text":"private"}'
        for raw in (
            b"",
            b"\xff",
            b"not json",
            b'{"_id":"x","text":"private","text":"y"}',
            b'{"_id":"../2","text":"private"}',
            b'{"_id":"x","text":"  "}',
            b'{"_id":"x","text":123}',
            b'{"_id":true,"text":"private"}',
            b'{"_id":"x","text":"\\ud800"}',
            b'{"_id":"x","text":"\\u0000"}',
            line + b"\n" + line,
            b" " * 65537,
        ):
            with self.subTest(size=len(raw)), self.assertRaises(ValidationError) as error:
                list(_records(raw, corpus=False))
            self.assertNotIn("private", str(error.exception))

    def test_missing_title_and_nonobject_metadata(self):
        for line in (
            b'{"_id":"1","text":"x"}',
            b'{"_id":"1","text":"x","title":"a","metadata":0}',
        ):
            with self.assertRaises(ValidationError):
                list(_records(line, corpus=True))

    def test_binary_qrels_foreign_keys_duplicates_and_header(self):
        header = b"query-id\tcorpus-id\tscore\n"
        good = b"q\td\t1"
        self.assertEqual(_judgments(header + good, {"q"}, {"d"}), {"q": {"d"}})
        for row in (
            b"",
            b"q\td\t2",
            b"q\td\t-1",
            b"q\td\t0",
            b"q\tmissing\t1",
            b"other\td\t1",
            b"q\td",
            b"\xff",
            good + b"\n" + good,
        ):
            with self.subTest(row=row), self.assertRaises(ValidationError):
                _judgments(header + row, {"q"}, {"d"})
        with self.assertRaises(ValidationError):
            _judgments(good, {"q"}, {"d"})

    def test_split_rejects_shared_ids_unassigned_and_empty_development(self):
        texts = {"a": "storm", "b": "storm"}
        for train, test in (
            ({"a": {"1"}}, {"a": {"2"}}),
            ({"a": {"1"}}, {}),
            ({"a": {"1"}}, {"b": {"2"}}),
        ):
            with self.assertRaises(ValidationError):
                _partition(texts, train, test)

    def test_near_duplicate_boundary_and_held_out_exclusion(self):
        held = "one two three four five six seven eight nine ten"
        texts = {
            "a": held.upper() + "!",
            "b": held.replace("ten", "eleven"),
            "c": "winter snow",
            "test": held,
        }
        dev, split = _partition(texts, {k: {"1"} for k in "abc"}, {"test": {"2"}})
        self.assertEqual(split.exact_overlaps, 1)
        self.assertEqual(split.excluded_train_ids, ("a", "b"))
        self.assertEqual([q.query_id for q in dev], ["c"])
        self.assertEqual(dev[0].relevant, {"1"})


class CorpusTests(unittest.TestCase):
    def test_pins_enforced_and_unknown_sources_rejected(self):
        source = Source.load("fixture")
        corrupted = replace(source, files={**source.files, "queries.jsonl": "0" * 64})
        with self.assertRaises(ValidationError):
            read_source(corrupted)
        with self.assertRaises(ValidationError):
            load_dataset("../fixture")

    def test_manifest_immutable_and_repeatable(self):
        data = load_dataset("fixture")
        self.assertEqual(data.manifest(), load_dataset("fixture").manifest())
        self.assertEqual(len(data.passages), 6)
        self.assertNotIn("7", data.split.development_ids)
        with self.assertRaises(TypeError):
            data.source.files["corpus.jsonl"] = "changed"
        with self.assertRaises(FrozenInstanceError):
            data.split.name = "test"
        with self.assertRaises(TypeError):
            data.passages["fake"] = None

    def test_exact_unicode_sections_and_hashes(self):
        passage = Passage.create("scope", "d", "Åβ", " 雪\n🌏 ")
        record = passage.record(Source.load("fixture"))
        self.assertEqual(record["sha256"], sha256("Åβ\n 雪\n🌏 ".encode()))
        self.assertEqual(record["end"], len(passage.text))
        self.assertEqual(
            [passage.text[s["start"] : s["end"]] for s in record["sections"]], ["Åβ", " 雪\n🌏 "]
        )
        self.assertNotEqual(passage.span_id, Passage.create("other", "d", "Åβ", " 雪\n🌏 ").span_id)
        self.assertNotEqual(passage.span_id, Passage.create("scope", "d", "Åβ", "雪").span_id)

    def test_span_ids_cannot_cross_corpora(self):
        dataset = load_dataset("fixture")
        p = next(iter(dataset.passages.values()))
        self.assertIs(dataset.resolve(p.span_id), p)
        foreign = Passage.create("other", p.document_id, p.title, p.abstract)
        for bad in (foreign.span_id, p.document_id, "0" * 64, "../other", ""):
            with self.assertRaises(ValidationError):
                dataset.resolve(bad)
