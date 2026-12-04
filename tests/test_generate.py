"""Checks that the generated CMDB matches docs/schema.md."""

import re
from collections import Counter
from pathlib import Path

import networkx as nx
import pytest

from cmdb_graph_rag.cmdb import build_graph, load_cis, load_graph, load_relationships, read_jsonl
from cmdb_graph_rag.generate import APPS, CLASS_COUNTS, CYCLE_APPS, MESS_KINDS, SEED, generate, winning_source, write

# Which classes each relationship type may connect: (from, to). Arrows point from "needs" to "needed".
ALLOWED = {
    "depends_on": {
        ("business_service", "application"), ("application", "application"),
        ("application", "database"), ("application", "load_balancer"),
    },
    "runs_on": {("application", "app_server")},
    "routes_to": {("load_balancer", "app_server")},
    "hosted_on": {("app_server", "host"), ("database", "host"), ("host", "host")},
    "stores_on": {("database", "storage"), ("host", "storage")},
    "uplinks_to": {("host", "network_device"), ("network_device", "network_device"), ("load_balancer", "network_device")},
    "connects_to": {("network_device", "network_device")},
}
EXPECTED_MESS = {
    "exact_duplicate": 4, "near_duplicate": 4, "source_conflict": 5, "stale_owner": 5,
    "incomplete_discovery": 5, "orphan": 4, "retired_linked": 4, "missing_owner": 3, "circular_dependency": 3,
}
DATA_DIR = Path(__file__).resolve().parents[1] / "data"


@pytest.fixture(scope="module")
def cmdb():
    return generate(SEED)


@pytest.fixture(scope="module")
def by_id(cmdb):
    return {ci["id"]: ci for ci in cmdb.cis}


@pytest.fixture(scope="module")
def graph(cmdb):
    return build_graph(cmdb.cis, cmdb.relationships)


# --- shape -------------------------------------------------------------------

def test_counts_per_class_match_the_schema(cmdb):
    assert Counter(ci["class"] for ci in cmdb.cis) == CLASS_COUNTS
    assert len(cmdb.cis) == 250


def test_ids_are_unique_and_sequential(cmdb):
    assert [ci["id"] for ci in cmdb.cis] == [f"CI{i:04d}" for i in range(1, 251)]


def test_every_ci_has_the_schema_attributes(cmdb):
    for ci in cmdb.cis:
        assert {"id", "name", "class", "environment", "status", "owner_group",
                "support_group", "location", "source"} <= ci.keys()
        assert ci["environment"] in {"production", "test", "development", "dr"}
        assert ci["status"] in {"operational", "maintenance", "retired"}
        assert ci["source"] in {"discovery", "manual", "import"}


def test_only_services_and_apps_have_no_location(cmdb):
    for ci in cmdb.cis:
        if ci["class"] in {"business_service", "application"}:
            assert ci["location"] is None
        else:
            assert ci["location"] in {"North DC", "South DC", "Cloud Region A"}


def test_relationships_point_the_right_way(cmdb, by_id):
    for rel in cmdb.relationships + cmdb.hidden_relationships:
        pair = (by_id[rel["source"]]["class"], by_id[rel["target"]]["class"])
        assert pair in ALLOWED[rel["type"]], rel


def test_vms_sit_on_physical_hosts_not_the_other_way(cmdb, by_id):
    for rel in cmdb.relationships:
        if rel["type"] == "hosted_on" and by_id[rel["source"]]["class"] == "host":
            assert by_id[rel["source"]]["virtual"] is True
            assert by_id[rel["target"]]["virtual"] is False


def test_no_pair_of_cis_is_linked_twice(cmdb):
    pairs = [(r["source"], r["target"]) for r in cmdb.relationships]
    assert len(pairs) == len(set(pairs))


def test_apps_have_a_product_type_and_vendors_only_when_bought(cmdb):
    apps = [ci for ci in cmdb.cis if ci["class"] == "application"]
    assert Counter(a["product_type"] for a in apps) == {"in-house": 12, "commercial": 10, "saas": 8}
    for app in apps:
        assert (app["vendor"] is None) == (app["product_type"] == "in-house")


def test_saas_apps_have_no_servers_or_databases_of_ours(cmdb, by_id, graph):
    for ci in cmdb.cis:
        if ci.get("product_type") == "saas":
            needed = {by_id[t]["class"] for t in graph.successors(ci["id"])}
            assert needed <= {"application"}, ci["name"]  # only other apps, e.g. single sign-on


def test_in_house_and_commercial_apps_run_on_servers(cmdb, graph):
    for ci in cmdb.cis:
        if ci.get("product_type") in {"in-house", "commercial"}:
            assert any(graph.edges[ci["id"], t]["type"] == "runs_on" for t in graph.successors(ci["id"])), ci["name"]


def test_every_business_service_depends_on_an_application(graph, cmdb):
    for ci in cmdb.cis:
        if ci["class"] == "business_service":
            assert graph.out_degree(ci["id"]) >= 1


# --- planted mess ------------------------------------------------------------

def test_mess_mix_matches_the_schema(cmdb):
    mess = cmdb.manifest["mess"]
    assert {kind: len(mess[kind]) for kind in MESS_KINDS} == EXPECTED_MESS


def test_37_cis_carry_exactly_one_problem_each(cmdb):
    all_ids = [ci for kind in MESS_KINDS for ci in cmdb.manifest["mess"][kind]]
    assert len(all_ids) == 37
    assert len(set(all_ids)) == 37, "a CI carries more than one planted problem"
    assert cmdb.manifest["mess_share"] == 0.148


def test_exact_duplicates_share_a_name_in_pairs(cmdb, by_id):
    ids = cmdb.manifest["mess"]["exact_duplicate"]
    names = Counter(by_id[i]["name"] for i in ids)
    assert sorted(names.values()) == [2, 2]


def test_near_duplicates_are_similar_but_not_equal(cmdb, by_id):
    names = {by_id[i]["name"] for i in cmdb.manifest["mess"]["near_duplicate"]}
    assert names == {"Quill Routes", "Quill Routes v2", "booking-db-prod", "booking_db_prod"}


def test_orphans_have_no_relationships(cmdb, graph):
    for ci_id in cmdb.manifest["mess"]["orphan"]:
        assert graph.degree(ci_id) == 0


def test_only_the_planted_orphans_are_isolated(cmdb, graph):
    assert set(nx.isolates(graph)) == set(cmdb.manifest["mess"]["orphan"])


def test_stale_owners_point_at_disbanded_groups(cmdb, by_id):
    inactive = {g["name"] for g in cmdb.groups if not g["active"]}
    for ci_id in cmdb.manifest["mess"]["stale_owner"]:
        assert by_id[ci_id]["owner_group"] in inactive
    others = [ci for ci in cmdb.cis if ci["id"] not in cmdb.manifest["mess"]["stale_owner"]]
    assert all(ci["owner_group"] not in inactive for ci in others)


def test_missing_owners_are_blank(cmdb, by_id):
    blank = {ci["id"] for ci in cmdb.cis if ci["owner_group"] is None}
    assert blank == set(cmdb.manifest["mess"]["missing_owner"])


def test_retired_cis_are_still_needed_by_something(cmdb, by_id, graph):
    retired = {ci["id"] for ci in cmdb.cis if ci["status"] == "retired"}
    assert retired == set(cmdb.manifest["mess"]["retired_linked"])
    for ci_id in retired:
        assert graph.in_degree(ci_id) >= 1


def test_there_is_exactly_one_dependency_loop(graph, by_id):
    depends = nx.DiGraph((u, v) for u, v, t in graph.edges(data="type") if t == "depends_on")
    cycles = list(nx.simple_cycles(depends))
    assert len(cycles) == 1
    names = {short: name for short, name, *_ in APPS}
    assert {by_id[c]["name"] for c in cycles[0]} == {names[short] for short in CYCLE_APPS}


def test_source_conflicts_disagree_and_the_rule_picks_the_kept_value(cmdb, by_id):
    conflicts = cmdb.manifest["conflicts"]
    assert len(conflicts) == 5
    for conflict in conflicts:
        attribute = conflict["attribute"]
        records = [r for r in cmdb.source_records if r["ci_id"] == conflict["ci_id"]]
        assert len(records) == 2
        values = {r["source"]: r[attribute] for r in records}
        assert len(set(values.values())) == 2, "the two sources should disagree"
        winner = winning_source(attribute, list(values))
        assert by_id[conflict["ci_id"]][attribute] == values[winner]


def test_winning_source_rule():
    assert winning_source("location", ["manual", "discovery"]) == "discovery"
    assert winning_source("owner_group", ["discovery", "manual"]) == "manual"
    assert winning_source("support_group", ["import", "manual"]) == "manual"
    assert winning_source("owner_group", ["import", "discovery"]) == "discovery"


# --- hidden relationships (incomplete discovery) -----------------------------

def test_hidden_relationships_are_not_in_the_cmdb(cmdb):
    visible = {(r["source"], r["type"], r["target"]) for r in cmdb.relationships}
    assert len(cmdb.hidden_relationships) == 5
    for r in cmdb.hidden_relationships:
        assert (r["source"], r["type"], r["target"]) not in visible


def test_hidden_relationships_are_not_loaded_into_the_graph(cmdb, graph):
    for r in cmdb.hidden_relationships:
        assert not graph.has_edge(r["source"], r["target"])


def test_incomplete_discovery_cis_are_the_hidden_dependents(cmdb):
    assert sorted(r["source"] for r in cmdb.hidden_relationships) == cmdb.manifest["mess"]["incomplete_discovery"]


# --- repeatability and the files on disk ------------------------------------

def test_same_seed_gives_the_same_cmdb(tmp_path):
    write(generate(SEED), tmp_path / "a")
    write(generate(SEED), tmp_path / "b")
    for f in (tmp_path / "a").iterdir():
        assert f.read_bytes() == (tmp_path / "b" / f.name).read_bytes(), f.name


def test_a_different_seed_still_meets_the_schema():
    other = generate(7)
    assert Counter(ci["class"] for ci in other.cis) == CLASS_COUNTS
    assert other.manifest["mess_ci_count"] == 37


def test_committed_data_is_up_to_date(tmp_path):
    """data/ must be exactly what the generator makes; rerun scripts/generate_cmdb.py if this fails."""
    write(generate(SEED), tmp_path)
    for f in tmp_path.iterdir():
        assert f.read_bytes() == (DATA_DIR / f.name).read_bytes(), f"data/{f.name} is stale"


def test_load_graph_reads_the_committed_files():
    graph = load_graph(DATA_DIR)
    assert graph.number_of_nodes() == 250
    assert graph.number_of_edges() == len(load_relationships(DATA_DIR))
    hidden = read_jsonl(DATA_DIR / "hidden_relationships.jsonl")
    assert all(not graph.has_edge(r["source"], r["target"]) for r in hidden)
    assert len(load_cis(DATA_DIR)) == 250


def test_no_real_vendor_or_employer_names_in_the_data():
    text = "".join(p.read_text(encoding="utf-8").lower() for p in DATA_DIR.iterdir())
    banned = ("servicenow", "northwind", "contoso", "microsoft", "amazon", "azure", "aws", "google",
              "salesforce", "sap", "workday", "oracle", "okta", "slack", "zendesk", "adp")
    for word in banned:
        assert not re.search(rf"\b{word}\b", text), word
