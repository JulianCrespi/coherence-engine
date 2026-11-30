"""Compose the reviewed native overlays and test the scored launch gate offline."""

import argparse
from copy import deepcopy
from pathlib import Path

import yaml

from native_actor import AdmissionDenied, renderer_census, require_renderer_coverage, stage_actor_overlay
from native_world import patch_flow, validate_schedule
from study import copy_audited_source, file_sha, get, require, verify_frozen_inputs, write


def native_schedule(schedule):
    return validate_schedule({key: schedule[key] for key in ("dates", "cutoffs", "disruptions", "staffing")})


def paired_configuration(scenario):
    config = deepcopy(scenario)
    # Authored disruptions supply the common exogenous inputs. Leave native
    # employee responses and generated work under the simulator’s control.
    config["simulation"]["aws_alert_prob"] = 0.0
    config["simulation"]["snyk_alert_prob"] = 0.0
    return config


def stage(prepared, original, result):
    inputs = verify_frozen_inputs(prepared)
    source_pins = get(prepared / "common.json")["source_files"]
    schedule = native_schedule(get(prepared / "actor" / "schedule.json"))
    scenario = yaml.safe_load((prepared / "actor" / "scenario.yaml").read_bytes())
    require(not result.exists() and not result.is_symlink(), "Native staging destination already exists")
    result.mkdir()
    config = result / "paired-config.yaml"
    config.write_text(yaml.safe_dump(paired_configuration(scenario), sort_keys=False), encoding="utf-8")
    src = result / "src"
    copy_audited_source(original, src, source_pins)
    actor = stage_actor_overlay(src, scratch_root=result)
    flow = src / "flow.py"
    patched_flow_sha = patch_flow(flow, file_sha(flow))
    require(file_sha(flow) == patched_flow_sha, "The native flow overlay changed after staging")
    executed = {}
    for name in source_pins:
        target = src / name
        compile(target.read_bytes(), name, "exec")
        executed[name] = file_sha(target)
    census = renderer_census(scenario, {}, phases=("simulation", "post_export"))
    try:
        require_renderer_coverage(scenario, {}, expected_plan_sha256=census["plan_sha256"],
                                  phases=("simulation", "post_export"))
    except AdmissionDenied as exc:
        gate = {"decision": "blocked_before_model", "reason": str(exc)}
    else:
        raise RuntimeError("An empty renderer catalog passed the scored launch gate")
    receipt = {"input_sha256": inputs["common_inputs_sha256"], "model_calls": 0,
               "scripted_native_days": 0, "flow_sha256": patched_flow_sha,
               "paired_config_sha256": file_sha(config),
               "verified_staged_native_source_count": len(executed), "executed_source_candidates": executed,
               "factory_sites": len(actor["factory_sites"]), "crew_sites": len(actor["crew_sites"]),
               "business_days": len(schedule["dates"]), "staffing_slots": len(schedule["staffing"]),
               "disruption_slots": len(schedule["disruptions"]), "renderer_census": census,
               "gate": gate}
    write(result / "native-stage-receipt.json", receipt)
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("prepared", type=Path)
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    receipt = stage(args.prepared, args.source, args.destination)
    total = sum(len(row["missing_sites"]) for row in receipt["renderer_census"]["phases"].values())
    print(f"Native overlays compile. Scored launch blocked before model invocation at {total} renderer routes.")


if __name__ == "__main__":
    main()
