"""Exercise the actual sealed BSON versions and both case tool backends offline."""

from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import os
import re
import unittest

import relate

from case_sessions import CaseOperations, FlatCaseJournal, RelateCaseJournal
from native_actor import AdmissionDenied
from native_case_records import NativeCaseBackend, NativeCaseRecords, OperatingReferences
from native_world import DISRUPTIONS, _native_record, _read_bson, stamp
from relate_arm import RelateArm, Startup, TreatmentDenied, build
from scope_check import normalized
from study import file_sha, get
from test_native_world import Database


ADMISSION = Path(os.environ.get("ASTER_OPERATING_REF_ADMISSION", "."))
PREPARED = Path(os.environ.get("ASTER_OPERATING_REF_PREPARED", "."))
SNAPSHOT = Path(os.environ.get("ASTER_OPERATING_REF_SNAPSHOT", "."))


def native_pages():
    path = SNAPSHOT / "collections" / "confluence_pages.ejsonl"
    return [_read_bson(line) for line in path.read_bytes().splitlines()]


class OperatingReferenceTests(unittest.TestCase):
    def setUp(self):
        if not (ADMISSION.is_file() and (PREPARED / "actor" / "roster.json").is_file()
                and (SNAPSHOT / "manifest.json").is_file()):
            self.skipTest("Set the paired operating-reference admission, prepared inputs and native snapshot paths")
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.schedule = get(PREPARED / "actor" / "schedule.json")
        self.roster = get(PREPARED / "actor" / "roster.json")
        self.packet = get(ADMISSION)
        self.admission = OperatingReferences(ADMISSION, file_sha(ADMISSION), self.packet["common_inputs_sha256"],
                                             file_sha(SNAPSHOT / "manifest.json"),
                                             self.roster, self.schedule["work_owners"])
        self.pbc = self.root / "pbc.rl"
        build(self.roster, self.pbc)

    def restore(self, **kwargs):
        with relate.connect(str(self.pbc), read_only=True) as graph:
            return Startup(graph).restore(**kwargs)

    def setup_arm(self, arm, db, tag=None):
        folder = self.root / arm
        folder.mkdir()
        db["confluence_pages"].insert_many(native_pages(), ordered=True)
        graph = None
        if arm == "relate_pass":
            graph = RelateArm(folder / "relate.rl", self.roster, case_owners=self.schedule["work_owners"])
            graph.initialize()
        night = SimpleNamespace(schedule=self.schedule, arm=graph) if graph else None
        records = NativeCaseRecords(arm, self.roster, self.schedule, database_name=db.name,
                                    night=night, operating_references=self.admission, verification_tag=tag)
        if graph:
            journal = RelateCaseJournal(records.journal)
        else:
            journal = FlatCaseJournal(folder / "journal.sqlite", self.roster, records.owners, records.grants)
            journal.initialize()
        records.seed_operating_references(db, journal)
        for row in self.schedule["disruptions"]:
            db[DISRUPTIONS].insert_one(_native_record(row))
        if graph:
            graph.ingest(map(normalized, self.schedule["disruptions"]))
        else:
            journal.ingest(map(normalized, self.schedule["disruptions"]))
        return NativeCaseBackend(journal, records, self.restore, db)

    def validate_parity(self, baseline, treatment):
        seen = set()
        for row in self.schedule["disruptions"]:
            name = self.schedule["work_owners"][row["case_id"]]
            work, at = row["case_id"], row["recorded_at"]
            source_ids = set(self.admission.by_work[work])
            expected = [item["id"] for item in self.schedule["disruptions"]
                        if item["case_id"] == work and name in item["audience"] and item["recorded_at"] <= at]
            self.assertIn(work, baseline.records.owners)
            seed = baseline.bind(name, at, work, session_id=f"plain:{row['id']}")
            graph = treatment.bind(name, at, work, session_id=f"relate:{row['id']}")
            targets = (baseline, seed), (treatment, graph)
            self.assertEqual(baseline.rows(seed), treatment.rows(graph))
            self.assertEqual({item["id"] for item in baseline.source_refs(seed)}, source_ids | set(expected))
            self.assertEqual(baseline.source_refs(seed), treatment.source_refs(graph))
            for source_id in source_ids:
                expected_source = baseline.records.project(self.admission.sources[source_id])
                for backend, session in targets:
                    operations = CaseOperations(backend, session, allow_request=True)
                    result = operations.call("case_search", {"query": source_id})
                    self.assertIn(expected_source, result["records"])
                    evidence = {"id": source_id, "version": expected_source["version"]}
                    note = operations.call("case_observe", {"action_id": f"probe:{row['id']}:{source_id}",
                        "subject": "work", "evidence": evidence, "text": "The source is available at this cutoff."})
                    self.assertEqual(note["record"]["evidence"]["sha256"], expected_source["sha256"])
                seen.add((work, source_id))
        self.assertEqual(len(seen), 15)

    def test_all_source_paths_and_exact_citations(self):
        baseline = self.setup_arm("baseline", Database("baseline"))
        treatment = self.setup_arm("relate_pass", Database("relate_pass"))
        self.validate_parity(baseline, treatment)

    def test_future_identity_scope_and_exact_cutoff(self):
        baseline = self.setup_arm("baseline", Database("baseline"))
        treatment = self.setup_arm("relate_pass", Database("relate_pass"))
        early = (stamp("2026-11-16T09:00:00-03:00") - timedelta(seconds=1)).isoformat()
        for backend in (baseline, treatment):
            with self.assertRaisesRegex(AdmissionDenied, "originating disruption"):
                backend.bind("Lian", early, "AH-WORK-04", session_id="early")
            with self.assertRaisesRegex(TreatmentDenied, "grant"):
                backend.bind("Sora", "2026-11-16T09:00:00-03:00", "AH-WORK-04", session_id="other-work")
            with self.assertRaisesRegex(TreatmentDenied, "assignment"):
                backend.bind("Ava", "2026-11-18T09:00:00-03:00", "AH-WORK-01", session_id="departed")
            with self.assertRaisesRegex(AdmissionDenied, "originating disruption"):
                backend.bind("Talia", "2026-11-12T08:59:59-03:00", "AH-WORK-03", session_id="later-audience")
            selected = backend.bind("Sora", "2026-11-12T09:00:00-03:00", "AH-WORK-03", session_id="field")
            denied = self.admission.sources["CONF-MKT-002"]
            with self.assertRaisesRegex(TreatmentDenied, "outside the native work"):
                selected.observe("unrelated", "work", {"id": denied["id"], "version": denied["version"]}, "out of case")

    def test_baseline_always_reads_native_and_treatment_retains_sealed_version(self):
        baseline = self.setup_arm("baseline", Database("baseline"))
        treatment = self.setup_arm("relate_pass", Database("relate_pass"))
        def bound(backend):
            return backend.bind("Sora", "2026-11-10T09:00:00-03:00", "AH-WORK-03", session_id=backend.mode)
        plain, graph = bound(baseline), bound(treatment)
        rows = baseline.database["confluence_pages"].rows
        edited = next(row for row in rows if row["_id"] == "CONF-ENG-002")
        edited["content"] += " Native content drift."
        with self.assertRaisesRegex(AdmissionDenied, "differs from sealed version"):
            baseline.source_refs(plain)
        with self.assertRaisesRegex(AdmissionDenied, "differs from sealed version"):
            baseline.search(plain, "CONF-ENG-002")
        with self.assertRaisesRegex(AdmissionDenied, "differs from sealed version"):
            plain.observe("stale-source", "work",
                          {"id": edited["_id"], "version": self.admission.sources[edited["_id"]]["version"]}, "stale")
        rows.remove(edited)
        with self.assertRaisesRegex(AdmissionDenied, "missing from native Confluence"):
            baseline.search(plain, "CONF-ENG-002")
        self.assertFalse(plain.observations())
        treatment_page = next(row for row in treatment.database["confluence_pages"].rows
                              if row["_id"] == "CONF-ENG-002")
        treatment_page["content"] += " A later native version."
        self.assertIn("CONF-ENG-002", {row["id"] for row in treatment.source_refs(graph)})

    def test_seed_references_do_not_open_work(self):
        from paired_arm_runtime import case_opening
        baseline = self.setup_arm("baseline", Database("baseline"))
        starts = []
        open_work = case_opening(SimpleNamespace(run=lambda *args, **kwargs: starts.append((args, kwargs))),
                                 baseline.records)
        open_work(None, 1, self.schedule["dates"][0])
        self.assertFalse(starts)
        open_work(None, 2, self.schedule["dates"][1])
        self.assertEqual([args[1] for args, _ in starts], ["AH-WORK-01"])

    def test_hash_and_evidence_span_admission(self):
        with self.assertRaisesRegex(AdmissionDenied, "reviewed artifact"):
            OperatingReferences(ADMISSION, "0" * 64, self.packet["common_inputs_sha256"],
                                file_sha(SNAPSHOT / "manifest.json"), self.roster, self.schedule["work_owners"])
        self.packet["work_anchors"]["AH-WORK-03"][0]["start"] += 1
        target = self.root / "bad-anchors.json"
        import json
        target.write_text(json.dumps(self.packet))
        with self.assertRaisesRegex(AdmissionDenied, "span"):
            OperatingReferences(target, file_sha(target), self.packet["common_inputs_sha256"],
                               file_sha(SNAPSHOT / "manifest.json"), self.roster, self.schedule["work_owners"])

    @unittest.skipUnless(os.environ.get("ASTER_OPERATING_REF_MONGO_TAG"), "native Mongo qualification is opt-in")
    def test_actual_native_mongo_both_arms(self):
        from shared_genesis import connection
        tag = os.environ["ASTER_OPERATING_REF_MONGO_TAG"]
        self.assertIsNotNone(re.fullmatch(r"oprefs[a-z0-9]{1,6}", tag))
        pair = f"aster4w_v3_verify_{tag}"
        baseline_name = f"orgforge_aster_paired_{pair}_baseline"
        treatment_name = f"orgforge_aster_paired_{pair}_relate_pass"
        with connection(baseline_name) as client:
            self.assertFalse(client[treatment_name].list_collection_names())
            baseline = self.setup_arm("baseline", client[baseline_name], tag)
            treatment = self.setup_arm("relate_pass", client[treatment_name], tag)
            self.validate_parity(baseline, treatment)
            print("Verified native BSON source parity in", baseline_name, "and", treatment_name)
