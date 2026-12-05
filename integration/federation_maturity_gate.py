#!/usr/bin/env python3
from __future__ import annotations
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
REG=ROOT/"registry"

def load(name:str):
    return json.loads((REG/name).read_text(encoding="utf-8"))

def main()->int:
    errors = []
    inventory = load("SYNERGY_REPOSITORIES.json")
    portfolio = load("SYNERGY_115_ASSOCIATIVE_MAP_2026-12-02.json")

    def repository_names(document, name_key, count_key):
        entries = document["repositories"]
        names = [row.get(name_key) for row in entries]
        if (not names or len(names) != document.get(count_key)
                or any(not isinstance(name, str) or not name.startswith("Shtenco/")
                       or not name.removeprefix("Shtenco/") for name in names)
                or len(set(names)) != len(names)):
            errors.append(f"invalid repository identities or count in {document['schema']}")
        return set(names)

    owners = repository_names(inventory, "full_name", "repository_count")
    portfolio_names = repository_names(portfolio, "repository", "live_owner_inventory_count")
    # The dated expansion records the previous inventory and its exact delta.
    additions = portfolio["newly_discovered_since_previous_registry"]
    initial = portfolio_names - set(additions)
    if (len(initial) != portfolio["previous_registry_count"] or not initial <= owners
            or owners - portfolio_names or len(set(additions)) != len(additions)
            or not set(additions) <= portfolio_names):
        errors.append("owner inventory does not match the baseline of the dated portfolio expansion")

    interfaces=load("REPOSITORY_INTERFACES.json")
    contracts=load("CONTRACT_REGISTRY.json")
    gaps=load("INTEGRATION_GAPS.json")
    backlog=load("FEDERATION_BACKLOG.json")
    security=load("SECURITY_BLOCKERS.json")

    repos = interfaces["repositories"]
    names = repository_names(interfaces, "repo", "repository_count")
    if names - owners:
        errors.append(f"interface repositories missing from inventory: {sorted(names - owners)}")

    allowed=set(interfaces.get("interface_status_vocabulary",[]))
    if not allowed:
        errors.append("interface status vocabulary missing")
    unknown=[(r.get("repo"),r.get("interface_status")) for r in repos if r.get("interface_status") not in allowed]
    if unknown:
        errors.append(f"unknown interface statuses: {unknown}")
    unclassified=[r["repo"] for r in repos if r.get("interface_status")=="ARCHITECTURAL_ONLY"]
    if unclassified:
        errors.append(f"post-audit ARCHITECTURAL_ONLY remains: {unclassified}")

    contract_map={c["contract_id"]:c for c in contracts.get("contracts",[])}
    gap_map={c["contract_id"]:c for c in gaps.get("contracts",[])}
    if set(contract_map)!=set(gap_map):
        errors.append("CONTRACT_REGISTRY and INTEGRATION_GAPS contract-id sets differ")
    for cid,g in gap_map.items():
        if g.get("missing_endpoints"):
            errors.append(f"{cid}: missing endpoints remain")

    edge_count=0
    for r in repos:
        for e in r.get("runtime_out",[]):
            if e.get("status") not in {"ADAPTER_IMPLEMENTED","E2E_TESTED","DEPLOYED"}:
                continue
            edge_count+=1
            cid=e.get("contract_id")
            c=contract_map.get(cid)
            if not c:
                errors.append(f"{r['repo']} -> {e.get('to')}: unregistered contract {cid}")
                continue
            if c.get("producer")!=r["repo"]:
                errors.append(f"{cid}: producer mismatch {r['repo']} != {c.get('producer')}")
            if e.get("to") not in c.get("consumers",[]):
                errors.append(f"{cid}: consumer {e.get('to')} absent from contract registry")
            target=next((x for x in repos if x["repo"]==e.get("to")),None)
            if not target:
                errors.append(f"{cid}: target repo missing {e.get('to')}")
            elif not any(x.get("from")==r["repo"] and x.get("contract_id")==cid for x in target.get("runtime_in",[])):
                errors.append(f"{cid}: reciprocal runtime_in missing on {e.get('to')}")

    declared_edges=gaps.get("totals",{}).get("runtime_adapter_edges")
    if declared_edges!=edge_count:
        errors.append(f"runtime edge total mismatch: registry={edge_count}, gaps={declared_edges}")

    integrated={r["repo"] for r in repos if r.get("interface_status")=="ADAPTER_INTEGRATED"}
    non_integrated=set(names)-integrated
    backlog_entries=backlog.get("entries",[])
    backlog_names={x.get("repo") for x in backlog_entries}
    if backlog.get("repository_count") != len(names) or len(backlog_names) != len(backlog_entries):
        errors.append("backlog scope or number of unique entries is inconsistent")
    interface_status = {row["repo"]: row["interface_status"] for row in repos}
    if any(row.get("maturity_status") != interface_status.get(row["repo"]) for row in backlog_entries):
        errors.append("backlog maturity status differs from interface status")
    if backlog_names!=non_integrated:
        errors.append(f"backlog/non-integrated set mismatch: missing={sorted(non_integrated-backlog_names)} extra={sorted(backlog_names-non_integrated)}")
    if backlog.get("integrated_count")!=len(integrated) or backlog.get("non_integrated_count")!=len(non_integrated):
        errors.append("backlog integrated/non-integrated counters mismatch")
    if backlog.get("unclassified_count")!=0:
        errors.append("backlog unclassified_count must be zero after full maturity audit")

    blocked={x["repo"] for x in security.get("blockers",[]) if x.get("status")!="RESOLVED" and x.get("federation_promotion_blocked")}
    status_blocked={r["repo"] for r in repos if r.get("interface_status")=="SECURITY_BLOCKED"}
    if blocked!=status_blocked:
        errors.append(f"security blocker/status mismatch: blockers={sorted(blocked)} statuses={sorted(status_blocked)}")

    if errors:
        print("FEDERATION MATURITY GATE: FAIL")
        for e in errors:
            print("-",e)
        return 1

    counts={}
    for r in repos:
        counts[r["interface_status"]]=counts.get(r["interface_status"],0)+1
    print("FEDERATION MATURITY GATE: PASS")
    print("repositories",len(repos))
    print("contracts",len(contract_map))
    print("runtime_edges",edge_count)
    print("status_counts",json.dumps(counts,sort_keys=True))
    print("unclassified",0)
    return 0

if __name__=="__main__":
    raise SystemExit(main())
