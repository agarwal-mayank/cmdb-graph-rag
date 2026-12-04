"""Build the synthetic Quillmere Freight CMDB described in docs/schema.md.

Everything is decided by the seed: run it twice with the same seed and you get
byte-for-byte the same files. No network calls, no LLM.
"""

from __future__ import annotations

import json
import random
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

SEED = 20261203

NORTH, SOUTH, CLOUD = "North DC", "South DC", "Cloud Region A"
SITE_CODE = {NORTH: "n", SOUTH: "s", CLOUD: "c"}

CLASS_COUNTS = {
    "business_service": 12,
    "application": 30,
    "app_server": 45,
    "database": 28,
    "host": 80,
    "load_balancer": 8,
    "network_device": 35,
    "storage": 12,
}

# (name, active). The inactive ones are disbanded teams: the source of "stale owners".
GROUPS = [
    ("Freight Ops IT", True),
    ("Customer Channels", True),
    ("Fleet Systems", True),
    ("Warehouse Systems", True),
    ("People Systems", True),
    ("Finance Systems", True),
    ("Corporate IT", True),
    ("Infrastructure Services", True),
    ("Data Services", True),
    ("Application Support", True),
    ("Database Team", True),
    ("Platform Engineering", True),
    ("Cloud Operations", True),
    ("Network Operations", True),
    ("Storage and Backup", True),
    ("Service Desk", True),
    ("Legacy Apps Team", False),
    ("Data Centre Migration Team", False),
    ("Mobile Squad", False),
]
INACTIVE_GROUPS = [name for name, active in GROUPS if not active]

# (short code, name, product type, vendor, owner group, home location)
# Product types: "in-house" (built by Quillmere), "commercial" (bought, run in our own data centres),
# "saas" (run by the vendor: no servers or databases of ours behind it).
# All vendor and product names are made up.
APPS = [
    ("booking", "QuillBook", "in-house", None, "Freight Ops IT", NORTH),
    ("trackportal", "QuillTrack Portal", "in-house", None, "Customer Channels", CLOUD),
    ("trackapi", "QuillTrack API", "in-house", None, "Customer Channels", CLOUD),
    ("routeplan", "Quill Routes", "in-house", None, "Fleet Systems", NORTH),
    ("routeplan2", "Quill Routes v2", "in-house", None, "Fleet Systems", NORTH),
    ("telematics", "Halvane Telematics", "commercial", "Halvane", "Fleet Systems", NORTH),
    ("vehmaint", "Halvane Fleet Care", "commercial", "Halvane", "Fleet Systems", SOUTH),
    ("fuelcard", "Quill Fuel", "in-house", None, "Finance Systems", SOUTH),
    ("whscan", "Tessory Scan", "commercial", "Tessory", "Warehouse Systems", NORTH),
    ("wms", "Tessory WMS", "commercial", "Tessory", "Warehouse Systems", NORTH),
    ("dock", "Quill Dock", "in-house", None, "Warehouse Systems", NORTH),
    ("payroll", "Larkvane Payroll", "commercial", "Larkvane", "People Systems", NORTH),
    ("timeatt", "Larkvane Time", "saas", "Larkvane", "People Systems", None),
    ("invoicing", "Ombrell Billing", "commercial", "Ombrell", "Finance Systems", NORTH),
    ("rates", "Quill Rates", "in-house", None, "Freight Ops IT", CLOUD),
    ("ap", "Ombrell Payables", "commercial", "Ombrell", "Finance Systems", NORTH),
    ("ledger", "Ombrell Ledger", "commercial", "Ombrell", "Finance Systems", NORTH),
    ("recruit", "Larkvane Recruit", "saas", "Larkvane", "People Systems", None),
    ("hr", "Larkvane HR", "saas", "Larkvane", "People Systems", None),
    ("learning", "Wrenmoor Learning", "saas", "Wrenmoor", "People Systems", None),
    ("contact", "Callwick Contact Centre", "saas", "Callwick", "Customer Channels", None),
    ("cases", "Callwick Cases", "saas", "Callwick", "Customer Channels", None),
    ("notify", "Quill Notify", "in-house", None, "Customer Channels", CLOUD),
    ("mailgw", "Quorbit Mail Relay", "commercial", "Quorbit", "Corporate IT", NORTH),
    ("chat", "Wrenmoor Chat", "saas", "Wrenmoor", "Corporate IT", None),
    ("docs", "Wrenmoor Drive", "saas", "Wrenmoor", "Corporate IT", None),
    ("identity", "Quorbit Directory", "commercial", "Quorbit", "Corporate IT", NORTH),
    ("inthub", "Quill Bridge", "in-house", None, "Corporate IT", NORTH),
    ("dwh", "Quill Data Warehouse", "in-house", None, "Corporate IT", NORTH),
    ("dashboards", "Quill Insights", "in-house", None, "Corporate IT", CLOUD),
]

# Apps still being tested; everything else is production.
APP_ENVIRONMENT = {"routeplan2": "test"}

# App server tiers per app (SaaS apps have none). 44 in all, plus one orphan.
SERVERS = {
    "booking": ["web-01", "api-01", "batch-01"],
    "trackportal": ["web-01", "web-02"],
    "trackapi": ["api-01", "api-02"],
    "routeplan": ["app-01"],
    "routeplan2": ["web-01", "api-01"],
    "telematics": ["api-01", "ingest-01", "ingest-02"],
    "vehmaint": ["app-01"],
    "fuelcard": ["app-01"],
    "whscan": ["app-01", "app-02"],
    "wms": ["web-01", "app-01", "app-02"],
    "dock": ["app-01"],
    "payroll": ["web-01", "app-01", "batch-01"],
    "invoicing": ["app-01", "batch-01"],
    "rates": ["api-01", "api-02"],
    "ap": ["app-01"],
    "ledger": ["app-01", "app-02", "batch-01"],
    "notify": ["api-01"],
    "mailgw": ["relay-01", "relay-02"],
    "identity": ["dir-01", "dir-02", "sso-01"],
    "inthub": ["esb-01", "esb-02"],
    "dwh": ["etl-01", "etl-02", "query-01"],
    "dashboards": ["web-01"],
}

# Databases per app (SaaS apps have none). 25 in all, plus a DR copy, a duplicate import and an orphan.
DATABASES = {
    "booking": ["db-prod"],
    "trackportal": ["db-prod"],
    "routeplan": ["db-prod"],
    "routeplan2": ["db-test"],
    "telematics": ["db-prod", "ts-prod"],
    "vehmaint": ["db-prod"],
    "fuelcard": ["db-prod"],
    "whscan": ["db-prod"],
    "wms": ["db-prod", "db-rpt"],
    "dock": ["db-prod"],
    "payroll": ["db-prod", "db-rpt"],
    "invoicing": ["db-prod", "db-rpt"],
    "rates": ["db-prod"],
    "ap": ["db-prod"],
    "ledger": ["db-prod", "db-rpt"],
    "mailgw": ["db-prod"],
    "identity": ["db-prod"],
    "inthub": ["db-prod"],
    "dwh": ["db-stage", "db-prod"],
}
# Large databases that get a physical server instead of a VM.
PHYSICAL_DBS = [
    "booking-db-prod", "telematics-db-prod", "wms-db-prod", "payroll-db-prod",
    "invoicing-db-prod", "ledger-db-prod", "identity-db-prod", "dwh-db-prod",
]

# (name, criticality, owner group, applications it depends on)
SERVICES = [
    ("Book a Shipment", "high", "Freight Ops IT", ["booking", "rates", "trackportal"]),
    ("Track a Parcel", "high", "Customer Channels", ["trackportal", "trackapi", "notify"]),
    ("Plan Delivery Routes", "high", "Fleet Systems", ["routeplan", "routeplan2"]),
    ("Manage the Fleet", "medium", "Fleet Systems", ["telematics", "vehmaint", "fuelcard"]),
    ("Run Warehouses", "high", "Warehouse Systems", ["wms", "whscan", "dock"]),
    ("Pay Drivers", "high", "People Systems", ["payroll", "timeatt"]),
    ("Bill Customers", "high", "Finance Systems", ["invoicing", "rates"]),
    ("Pay Suppliers", "medium", "Finance Systems", ["ap", "ledger"]),
    ("Hire and Onboard Staff", "low", "People Systems", ["recruit", "hr", "learning"]),
    ("Customer Support", "medium", "Customer Channels", ["contact", "cases"]),
    ("Staff Email and Collaboration", "medium", "Corporate IT", ["mailgw", "chat", "docs"]),
    ("Report to Management", "low", "Corporate IT", ["dashboards", "dwh"]),
]

# Integrations: (app, app it calls). SaaS apps still sign in through the directory.
# The last three form the one deliberate loop.
APP_TO_APP = [
    ("booking", "identity"), ("booking", "inthub"),
    ("trackportal", "identity"), ("trackportal", "trackapi"),
    ("trackapi", "telematics"), ("routeplan", "telematics"), ("routeplan2", "telematics"),
    ("notify", "mailgw"),
    ("payroll", "identity"), ("payroll", "timeatt"),
    ("invoicing", "rates"), ("invoicing", "inthub"), ("invoicing", "ledger"),
    ("ap", "ledger"),
    ("hr", "identity"), ("timeatt", "identity"), ("recruit", "identity"), ("learning", "identity"),
    ("chat", "identity"), ("docs", "identity"), ("cases", "identity"),
    ("contact", "identity"), ("contact", "cases"),
    ("mailgw", "identity"),
    ("inthub", "identity"), ("inthub", "hr"),
    ("dwh", "inthub"),
    ("dashboards", "dwh"), ("dashboards", "identity"),
    ("dock", "wms"), ("wms", "whscan"), ("whscan", "dock"),
]
CYCLE_APPS = ["dock", "wms", "whscan"]

# Apps with a load balancer in front of their servers.
LB_APPS = ["booking", "trackportal", "trackapi", "routeplan2", "wms", "payroll", "mailgw", "identity"]

# Conflicting attributes, and which source wins each (the precedence rule in docs/schema.md).
TECHNICAL_ATTRIBUTES = ("location", "environment", "status")
OWNERSHIP_ATTRIBUTES = ("owner_group", "support_group")
FALLBACK_ORDER = ("discovery", "manual", "import")

MESS_KINDS = (
    "exact_duplicate", "near_duplicate", "source_conflict", "stale_owner", "incomplete_discovery",
    "orphan", "retired_linked", "missing_owner", "circular_dependency",
)


def winning_source(attribute: str, sources: list[str]) -> str:
    """Which source's value the CMDB keeps when sources disagree on `attribute`."""
    if attribute in TECHNICAL_ATTRIBUTES and "discovery" in sources:
        return "discovery"
    if attribute in OWNERSHIP_ATTRIBUTES and "manual" in sources:
        return "manual"
    return next(s for s in FALLBACK_ORDER if s in sources)


@dataclass
class Cmdb:
    cis: list[dict] = field(default_factory=list)
    relationships: list[dict] = field(default_factory=list)
    hidden_relationships: list[dict] = field(default_factory=list)
    source_records: list[dict] = field(default_factory=list)
    groups: list[dict] = field(default_factory=list)
    manifest: dict = field(default_factory=dict)


class _Builder:
    def __init__(self, seed: int) -> None:
        self.rng = random.Random(seed)
        self.seed = seed
        self.cis: list[dict] = []
        self.by_id: dict[str, dict] = {}
        self.rels: list[dict] = []

    # --- helpers -------------------------------------------------------------
    def add(self, cls: str, name: str, *, owner: str | None, support: str, location: str | None,
            environment: str = "production", source: str = "discovery", **extra) -> str:
        ci_id = f"CI{len(self.cis) + 1:04d}"
        ci = {
            "id": ci_id, "name": name, "class": cls, "environment": environment, "status": "operational",
            "owner_group": owner, "support_group": support, "location": location, "source": source,
        }
        ci.update(extra)
        self.cis.append(ci)
        self.by_id[ci_id] = ci
        return ci_id

    def link(self, source: str, rel_type: str, target: str) -> None:
        self.rels.append({"source": source, "type": rel_type, "target": target})

    # --- topology ------------------------------------------------------------
    def build(self) -> Cmdb:
        services = [
            self.add("business_service", name, owner=owner, support="Service Desk", location=None,
                     source="manual", criticality=crit)
            for name, crit, owner, _ in SERVICES
        ]
        app_id: dict[str, str] = {}
        home_of: dict[str, str | None] = {}
        for short, name, product_type, vendor, owner, home in APPS:
            app_id[short] = self.add("application", name, owner=owner, support="Application Support", location=None,
                                     environment=APP_ENVIRONMENT.get(short, "production"), source="manual",
                                     product_type=product_type, vendor=vendor)
            home_of[short] = home
        for svc, (_, _, _, apps) in zip(services, SERVICES):
            for short in apps:
                self.link(svc, "depends_on", app_id[short])
        for a, b in APP_TO_APP:
            self.link(app_id[a], "depends_on", app_id[b])

        # App servers for in-house and commercial apps, plus one orphan.
        guests_by_site: dict[str, list[str]] = {NORTH: [], SOUTH: [], CLOUD: []}
        servers_by_app: dict[str, list[str]] = {}
        for short, tiers in SERVERS.items():
            home = home_of[short]
            env = APP_ENVIRONMENT.get(short, "production")
            servers_by_app[short] = []
            for tier in tiers:
                s = self.add("app_server", f"{short}-{tier}", owner="Infrastructure Services",
                             support="Application Support", location=home, environment=env)
                self.link(app_id[short], "runs_on", s)
                servers_by_app[short].append(s)
                guests_by_site[home].append(s)
        orphan_server = self.add("app_server", "legacy-ftp-01", owner="Infrastructure Services",
                                 support="Application Support", location=NORTH)

        # Databases, plus a DR copy, a duplicate import and an orphan.
        db_on_vm: list[str] = []
        db_on_physical: list[str] = []
        db_by_name: dict[str, str] = {}
        for short, suffixes in DATABASES.items():
            home = home_of[short]
            env = APP_ENVIRONMENT.get(short, "production")
            for suffix in suffixes:
                name = f"{short}-{suffix}"
                d = self.add("database", name, owner="Data Services", support="Database Team",
                             location=home, environment=env)
                self.link(app_id[short], "depends_on", d)
                db_by_name[name] = d
                (db_on_physical if name in PHYSICAL_DBS else db_on_vm).append(d)
        dr_db = self.add("database", "booking-db-dr", owner="Data Services", support="Database Team",
                         location=SOUTH, environment="dr")
        self.link(app_id["booking"], "depends_on", dr_db)
        db_on_vm.append(dr_db)
        near_dup_db = self.add("database", "booking_db_prod", owner="Data Services", support="Database Team",
                               location=NORTH, source="import")
        orphan_db = self.add("database", "archive-db-2019", owner="Data Services", support="Database Team",
                             location=NORTH, source="import")
        for d in db_on_vm:
            guests_by_site[self.by_id[d]["location"]].append(d)

        # Hosts: 12 hypervisors + 4 database servers (physical), then one VM per guest.
        hypervisors = {NORTH: [], SOUTH: []}
        for site, n in ((NORTH, 8), (SOUTH, 4)):
            for i in range(1, n + 1):
                hypervisors[site].append(self.add(
                    "host", f"qf-esx-{SITE_CODE[site]}-{i:02d}", owner="Infrastructure Services",
                    support="Platform Engineering", location=site, virtual=False))
        db_servers = [
            self.add("host", f"qf-db-n-{i:02d}", owner="Infrastructure Services", support="Platform Engineering",
                     location=NORTH, virtual=False)
            for i in range(1, 5)
        ]
        for i, d in enumerate(db_on_physical):
            self.link(d, "hosted_on", db_servers[i // 2])
        self.link(near_dup_db, "hosted_on", db_servers[0])  # same server as booking-db-prod

        vms_by_site: dict[str, list[str]] = {NORTH: [], SOUTH: [], CLOUD: []}
        vm_counter = Counter()
        for site in (NORTH, SOUTH, CLOUD):
            for guest in guests_by_site[site]:
                vm_counter[site] += 1
                g = self.by_id[guest]
                vm = self.add("host", f"qf-vm-{SITE_CODE[site]}-{vm_counter[site]:03d}",
                              owner="Infrastructure Services",
                              support="Cloud Operations" if site == CLOUD else "Platform Engineering",
                              location=site, environment=g["environment"], virtual=True)
                self.link(guest, "hosted_on", vm)
                vms_by_site[site].append(vm)
        for site in (NORTH, SOUTH):
            for i, vm in enumerate(vms_by_site[site]):
                self.link(vm, "hosted_on", hypervisors[site][i % len(hypervisors[site])])
        # The exact duplicate VM: a second record of an existing VM, from an import.
        original_vm = vms_by_site[NORTH][5]
        dup_vm = self.add("host", self.by_id[original_vm]["name"], owner="Infrastructure Services",
                          support="Platform Engineering", location=NORTH, source="import", virtual=True)
        self.link(dup_vm, "hosted_on", hypervisors[NORTH][5 % len(hypervisors[NORTH])])
        vm_counter[NORTH] += 1
        orphan_vm = self.add("host", f"qf-vm-n-{vm_counter[NORTH]:03d}", owner="Infrastructure Services",
                             support="Platform Engineering", location=NORTH, virtual=True)

        # Load balancers in front of the LB apps.
        lbs = []
        lb_counter = Counter()
        for short in LB_APPS:
            home = home_of[short]
            lb_counter[home] += 1
            lb = self.add("load_balancer", f"qf-lb-{SITE_CODE[home]}-{lb_counter[home]:02d}",
                          owner="Infrastructure Services", support="Network Operations", location=home,
                          environment=APP_ENVIRONMENT.get(short, "production"), source="import")
            self.link(app_id[short], "depends_on", lb)
            for s in servers_by_app[short]:
                self.link(lb, "routes_to", s)
            lbs.append(lb)

        # Network: firewalls, routers and switches per site.
        net = {}
        def device(site: str, kind: str, code: str, i: int) -> str:
            return self.add("network_device", f"qf-{code}-{SITE_CODE[site]}-{i:02d}", owner="Network Operations",
                            support="Network Operations", location=site, device_type=kind)
        for site, n_switches in ((NORTH, 13), (SOUTH, 9), (CLOUD, 0)):
            fws = [device(site, "firewall", "fw", i) for i in (1, 2)]
            rts = [device(site, "router", "rt", i) for i in (1, 2)]
            sws = [device(site, "switch", "sw", i) for i in range(1, n_switches + 1)]
            net[site] = {"fw": fws, "rt": rts, "sw": sws}
            for rt, fw in zip(rts, fws):
                self.link(rt, "uplinks_to", fw)
            self.link(rts[0], "connects_to", rts[1])
            self.link(fws[0], "connects_to", fws[1])
        orphan_switch = net[SOUTH]["sw"].pop()  # qf-sw-s-09: on the books, cabled to nothing
        for site in (NORTH, SOUTH):
            for i, sw in enumerate(net[site]["sw"]):
                self.link(sw, "uplinks_to", net[site]["rt"][i % 2])
        # The exact duplicate switch: a second record of qf-sw-n-03, from an import.
        original_sw = net[NORTH]["sw"][2]
        dup_sw = self.add("network_device", self.by_id[original_sw]["name"], owner="Network Operations",
                          support="Network Operations", location=NORTH, source="import", device_type="switch")
        self.link(dup_sw, "uplinks_to", net[NORTH]["rt"][2 % 2])

        physical = {NORTH: hypervisors[NORTH] + db_servers, SOUTH: hypervisors[SOUTH]}
        for site in (NORTH, SOUTH):
            for i, h in enumerate(physical[site]):
                self.link(h, "uplinks_to", net[site]["sw"][i % len(net[site]["sw"])])
        for i, vm in enumerate(vms_by_site[CLOUD]):
            self.link(vm, "uplinks_to", net[CLOUD]["rt"][i % 2])
        for lb in lbs:
            site = self.by_id[lb]["location"]
            self.link(lb, "uplinks_to", net[site]["rt"][0])

        # Storage: arrays in each data centre, blob storage in the cloud.
        storage = {
            site: [self.add("storage", f"qf-{code}-{SITE_CODE[site]}-{i:02d}", owner="Infrastructure Services",
                            support="Storage and Backup", location=site, source="import")
                   for i in range(1, n + 1)]
            for site, code, n in ((NORTH, "san", 5), (SOUTH, "san", 4), (CLOUD, "blob", 3))
        }
        store_counter = Counter()
        def store(ci: str) -> None:
            site = self.by_id[ci]["location"]
            arrays = storage[site]
            self.link(ci, "stores_on", arrays[store_counter[site] % len(arrays)])
            store_counter[site] += 1
        for d in db_by_name.values():
            store(d)
        store(dr_db)
        for site in (NORTH, SOUTH):
            for h in physical[site]:
                store(h)
        for vm in vms_by_site[CLOUD]:  # cloud VMs keep their disks in blob storage
            if not any(r["source"] == vm and r["type"] == "stores_on" for r in self.rels):
                store(vm)

        structural = {
            "exact_duplicate": [original_vm, dup_vm, original_sw, dup_sw],
            "near_duplicate": [app_id["routeplan"], app_id["routeplan2"], db_by_name["booking-db-prod"], near_dup_db],
            "orphan": [orphan_server, orphan_db, orphan_vm, orphan_switch],
            "circular_dependency": [app_id[a] for a in CYCLE_APPS],
        }
        return self.plant_mess(structural)

    # --- mess ----------------------------------------------------------------
    def plant_mess(self, structural: dict[str, list[str]]) -> Cmdb:
        used = {ci for ids in structural.values() for ci in ids}
        mess: dict[str, list] = {k: list(v) for k, v in structural.items()}

        def pick(pool: list[str], n: int) -> list[str]:
            choices = self.rng.sample(sorted(set(pool) - used), n)
            used.update(choices)
            return sorted(choices)

        ids_of = lambda *classes: [c["id"] for c in self.cis if c["class"] in classes]

        # Incomplete discovery: real dependencies that never made it into the CMDB.
        degree = Counter()
        for r in self.rels:
            degree[r["source"]] += 1
            degree[r["target"]] += 1
        candidates = [
            r for r in self.rels
            if r["source"] not in used and r["target"] not in used
            and degree[r["source"]] > 1 and degree[r["target"]] > 1
            and (
                (r["type"] == "depends_on" and self.by_id[r["source"]]["class"] == "application")
                or (r["type"] == "uplinks_to" and self.by_id[r["source"]]["class"] == "host")
            )
        ]
        hidden = []
        touched: set[str] = set()  # keep the five missing links apart from each other
        for r in self.rng.sample(candidates, len(candidates)):
            if len(hidden) == 5:
                break
            if r["source"] in touched or r["target"] in touched or degree[r["target"]] <= 1:
                continue
            hidden.append(r)
            used.add(r["source"])
            touched.update((r["source"], r["target"]))
            degree[r["target"]] -= 1
        self.rels = [r for r in self.rels if r not in hidden]
        mess["incomplete_discovery"] = sorted(r["source"] for r in hidden)

        # Source conflicts: two sources disagree on one attribute.
        conflict_ids = pick(ids_of("host", "database", "app_server", "storage"), 5)
        attributes = ["location", "location", "environment", "owner_group", "support_group"]
        source_records = []
        conflicts = []
        for ci_id, attribute in zip(conflict_ids, attributes):
            ci = self.by_id[ci_id]
            true_value = ci[attribute]
            if attribute in TECHNICAL_ATTRIBUTES:
                winner, loser = "discovery", "manual"
                options = {"location": [NORTH, SOUTH, CLOUD], "environment": ["production", "test", "development"]}[attribute]
            else:
                winner, loser = "manual", "import"
                options = [g for g, active in GROUPS if active]
            wrong = self.rng.choice([o for o in options if o != true_value])
            ci["source"] = winner
            source_records.append({"ci_id": ci_id, "source": winner, attribute: true_value})
            source_records.append({"ci_id": ci_id, "source": loser, attribute: wrong})
            conflicts.append({"ci_id": ci_id, "attribute": attribute, "kept": winner, "rejected": loser})

        # Stale owners: owner group has been disbanded.
        stale = pick(ids_of("application", "app_server", "database", "storage"), 5)
        for ci_id in stale:
            self.by_id[ci_id]["owner_group"] = self.rng.choice(INACTIVE_GROUPS)

        # Retired CIs that something live still depends on.
        has_dependents = {r["target"] for r in self.rels if r["type"] != "connects_to"}
        retired = pick([c for c in ids_of("app_server", "database", "host", "storage") if c in has_dependents], 4)
        for ci_id in retired:
            self.by_id[ci_id]["status"] = "retired"

        # No owner recorded at all.
        missing = pick(ids_of("app_server", "database", "host", "network_device"), 3)
        for ci_id in missing:
            self.by_id[ci_id]["owner_group"] = None

        # A little harmless variety: two CIs in maintenance (not counted as mess).
        for ci_id in pick(ids_of("app_server", "host"), 2):
            self.by_id[ci_id]["status"] = "maintenance"

        mess["source_conflict"] = conflict_ids
        mess["stale_owner"] = stale
        mess["retired_linked"] = retired
        mess["missing_owner"] = missing

        all_mess = sorted({ci for kind in MESS_KINDS for ci in mess[kind]})
        manifest = {
            "seed": self.seed,
            "total_cis": len(self.cis),
            "mess_ci_count": len(all_mess),
            "mess_share": round(len(all_mess) / len(self.cis), 3),
            "mess": {kind: sorted(mess[kind]) for kind in MESS_KINDS},
            "conflicts": conflicts,
            "hidden_relationships": hidden,
        }
        return Cmdb(
            cis=self.cis,
            relationships=self.rels,
            hidden_relationships=hidden,
            source_records=source_records,
            groups=[{"name": n, "active": a} for n, a in GROUPS],
            manifest=manifest,
        )


def generate(seed: int = SEED) -> Cmdb:
    """Build the whole CMDB in memory."""
    return _Builder(seed).build()


def _write_jsonl(path: Path, rows: list[dict]) -> None:
    with path.open("w", encoding="utf-8", newline="\n") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")


def write(cmdb: Cmdb, data_dir: Path) -> None:
    """Write the CMDB to data_dir as JSON Lines files plus a manifest."""
    data_dir.mkdir(parents=True, exist_ok=True)
    _write_jsonl(data_dir / "cis.jsonl", cmdb.cis)
    _write_jsonl(data_dir / "relationships.jsonl", cmdb.relationships)
    _write_jsonl(data_dir / "hidden_relationships.jsonl", cmdb.hidden_relationships)
    _write_jsonl(data_dir / "source_records.jsonl", cmdb.source_records)
    _write_jsonl(data_dir / "groups.jsonl", cmdb.groups)
    with (data_dir / "mess_manifest.json").open("w", encoding="utf-8", newline="\n") as f:
        json.dump(cmdb.manifest, f, indent=2, ensure_ascii=False)
        f.write("\n")
