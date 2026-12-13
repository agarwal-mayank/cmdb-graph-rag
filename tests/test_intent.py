"""Tests for the keyword question parser (Level 3, #21)."""

import pytest

from cmdb_graph_rag.intent import parse


@pytest.mark.parametrize("question, qtype", [
    ("If qf-san-n-03 fails, which business services are affected?", "impact"),
    ("The router is down, what is hit?", "impact"),
    ("Which databases does Quill Routes depend on, directly or indirectly?", "root_cause"),
    ("What hosts is the data warehouse running on?", "root_cause"),
    ("How many firewalls are there?", "counting"),
    ("Which group owns QuillBook?", "lookup"),
])
def test_type(question, qtype):
    assert parse(question)["type"] == qtype


def test_dependency_cue_beats_failure_cue():
    # Something is failing, but the question asks what the bridge depends on.
    assert parse("Integration hub is failing, which databases does the bridge depend on?")["type"] == "root_cause"


@pytest.mark.parametrize("question, cls", [
    ("If X fails, which business services are affected?", "business_service"),
    ("If X fails, which applications are affected?", "application"),
    ("Which app servers does X depend on?", "app_server"),
    ("Which load balancers does X depend on?", "load_balancer"),
    ("Which storage arrays does X depend on?", "storage"),
])
def test_answer_class(question, cls):
    assert parse(question)["answer_class"] == cls


def test_impact_without_a_class_means_business_services():
    assert parse("X is down, what is affected?")["answer_class"] == "business_service"


def test_root_cause_without_a_class_means_everything():
    assert parse("What does X depend on?")["answer_class"] is None


def test_words_inside_the_ci_name_are_ignored():
    # "Support" in "Customer Support" isn't a support-group lookup, and "Services" isn't a class.
    p = parse("Which databases does Customer Support depend on?", ci_name="Customer Support")
    assert (p["type"], p["answer_class"]) == ("root_cause", "database")


@pytest.mark.parametrize("question, attribute", [
    ("Which support group looks after ap-db-prod?", "support_group"),
    ("Which group owns QuillBook?", "owner_group"),
    ("Where is invoicing-batch-01 located?", "location"),
    ("Who is the vendor of Halvane Fleet Care?", "vendor"),
    ("Which environment is qf-vm-n-015 in?", "environment"),
])
def test_lookup_attribute(question, attribute):
    assert parse(question)["attribute"] == attribute


@pytest.mark.parametrize("question, filters", [
    ("How many production databases are in South DC?", {"class": "database", "environment": "production", "location": "South DC"}),
    ("How many physical servers are there?", {"class": "host", "virtual": False}),
    ("How many CIs are marked retired?", {"status": "retired"}),
    ("How many firewalls are there?", {"class": "network_device", "device_type": "firewall"}),
    ("how many hosts in North DC?", {"class": "host", "location": "North DC"}),
])
def test_counting_filters(question, filters):
    assert parse(question)["filters"] == filters
