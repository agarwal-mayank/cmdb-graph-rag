# CMDB schema (Level 1 draft)

> **Status:** open questions answered by Mayank on 3 Dec 2026 (see [Decisions](#decisions)). The generator is not written yet; it starts once this PR is merged.

This is the design of the synthetic CMDB that every later level is tested on. It fixes the classes, attributes, relationship types (with direction), how many of each to generate, and the deliberate mess that makes the exam realistic.

## The fictional company

**Quillmere Freight** is a made-up regional freight and parcel company: depots, a fleet of trucks, two warehouses, a customer tracking website and the usual back office. Web searches for "Quillmere", "Quillmere Freight" and "Quillmere Logistics" found no real company of that name (checked 3 Dec 2026). Everything below is invented.

IT runs from three locations:

| Location | What it is |
|---|---|
| `North DC` | Main data centre |
| `South DC` | Secondary data centre, used for disaster recovery (DR) |
| `Cloud Region A` | A public cloud region (no provider named) |

## CI classes and counts

About 250 configuration items (CIs) in total.

| Class | Count | What it is | Example names |
|---|---:|---|---|
| `business_service` | 12 | Something the business would notice if it stopped | Book a Shipment, Track a Parcel, Pay Drivers |
| `application` | 30 | Software that delivers a service: 12 built in-house, 10 bought and run in our data centres, 8 SaaS | QuillBook, Tessory WMS, Larkvane HR |
| `app_server` | 45 | A running instance of an application tier (web, API, batch) | `booking-web-01`, `routeplan2-api-01` |
| `database` | 28 | A database instance | `booking-db-prod`, `payroll-db-prod` |
| `host` | 80 | 64 virtual machines and 16 physical servers (attribute `virtual`) | `qf-vm-n-031`, `qf-esx-s-04` |
| `load_balancer` | 8 | Spreads traffic across app servers | `qf-lb-n-01` |
| `network_device` | 35 | Switches, routers and firewalls (attribute `device_type`) | `qf-sw-n-12`, `qf-fw-s-01` |
| `storage` | 12 | Storage arrays and volumes | `qf-san-n-02` |
| **Total** | **250** | | |

Names follow a loose `qf-<type>-<site>-<nn>` pattern for infrastructure (`n` North, `s` South, `c` Cloud), plain English for business services, and product-style names for applications. In-house apps carry the company's own "Quill" brand; bought software carries a made-up vendor name (Halvane, Tessory, Larkvane, Ombrell, Quorbit, Callwick, Wrenmoor; web searches found no software companies by these names, 4 Dec 2026). No real vendor or product names are used, so a model can't answer from what it already knows about a real product. The pattern is broken on purpose in a few places (see [Deliberate mess](#deliberate-mess)).

## Attributes

Every CI has:

| Attribute | Values | Notes |
|---|---|---|
| `id` | `CI0001` … `CI0250` | Unique, stable across rebuilds (seeded) |
| `name` | text | Not guaranteed unique (deliberate) |
| `class` | one of the 8 classes | |
| `environment` | `production`, `test`, `development`, `dr` | |
| `status` | `operational`, `maintenance`, `retired` | |
| `owner_group` | e.g. `Freight Ops IT`, `Finance Systems` | Accountable for the CI. Missing on some (deliberate) |
| `support_group` | e.g. `Platform Engineering`, `Database Team`, `Network Operations` | Who fixes it |
| `location` | `North DC`, `South DC`, `Cloud Region A` | Business services and applications have none |
| `source` | `discovery`, `manual`, `import` | Where the record came from: a discovery tool, a person, or a bulk import from another system |

Class-specific extras: `application.product_type` (`in-house`, `commercial`, `saas`), `application.vendor` (blank for in-house), `host.virtual` (true/false), `network_device.device_type` (`switch`, `router`, `firewall`), `business_service.criticality` (`high`, `medium`, `low`).

Groups live in their own small list (`data/groups.jsonl`), each with an `active` flag, so an owner group that has been disbanded can still appear on old CI records.

## Relationship types

**Direction rule:** every edge points from the CI that **needs** something to the CI it needs. `A → B` means "if B fails, A is affected".

So two questions become two walks:

- **Impact** ("if X fails, what is affected?"): walk edges **backwards** from X, to everything that needs X, directly or indirectly. This is what `impacted_by(ci)` will do.
- **Root cause** ("Y is down, what could be causing it?"): walk edges **forwards** from Y, to everything Y needs.

| Type | From → To | Meaning | Followed for impact? |
|---|---|---|---|
| `depends_on` | business_service → application | The service is delivered by this application | yes |
| `depends_on` | application → application | Integration: one app calls another | yes |
| `depends_on` | application → database | The app reads and writes this database | yes |
| `depends_on` | application → load_balancer | The app's traffic goes through this load balancer | yes |
| `runs_on` | application → app_server | The app runs on this server instance | yes |
| `routes_to` | load_balancer → app_server | The load balancer sends traffic to this server | yes |
| `hosted_on` | app_server → host, database → host | Runs on this machine | yes |
| `hosted_on` | host (VM) → host (physical) | The VM runs on this physical server | yes |
| `stores_on` | database → storage, host (physical) → storage | Data lives on this storage | yes |
| `uplinks_to` | host → network_device, network_device → network_device | Network path: access switch → core router → firewall | yes |
| `connects_to` | network_device ↔ network_device | Peer link between a redundant pair. Stored once, no direction | **no** |

Every relationship is a **single point of failure** in Level 1: if what you need fails, you fail. Redundant pairs ("degraded, not down") come in as a Level 3 twist.

Seven relationship types in all. `connects_to` is the only one not followed: following a two-way peer link would mark half the network as impacted by any one switch.

**SaaS apps** are run by their vendor, so the CMDB records no servers or databases behind them: just the app, its vendor, and its sign-in through the company directory (Quorbit Directory). That is how real CMDBs look, and it means impact stops at a SaaS app's own record.

Edge counts from the generator: 399 visible relationships (hosted_on 124, depends_on 92, uplinks_to 61, stores_on 52, runs_on 44, routes_to 20, connects_to 6), plus 5 hidden ones.

## Diagram

Class-level view: one box per class, one arrow per relationship type (arrows point from "needs" to "needed").

```mermaid
flowchart LR
    BS[business_service] -->|depends_on| APP[application]
    APP -->|depends_on| APP
    APP -->|depends_on| DB[database]
    APP -->|depends_on| LB[load_balancer]
    APP -->|runs_on| AS[app_server]
    LB -->|routes_to| AS
    AS -->|hosted_on| H[host]
    DB -->|hosted_on| H
    H -->|"hosted_on (VM to physical)"| H
    DB -->|stores_on| ST[storage]
    H -->|stores_on| ST
    H -->|uplinks_to| NET[network_device]
    NET -->|uplinks_to| NET
    NET -.-|connects_to| NET
```

An impact example: storage array `qf-san-n-05` fails → `payroll-db-prod` (stores_on) → Larkvane Payroll (depends_on) → business service **Pay Drivers** (depends_on). Three hops, four records. A vector search for "what breaks if qf-san-n-05 fails" will find the storage record and probably the database, but is unlikely to reach the business service.

## Deliberate mess

Real CMDBs are messy, and a clean one would flatter both methods. Following Mayank's experience, most of the mess is **reconciliation** trouble: duplicates, sources that disagree, stale owners and incomplete discovery. The generator plants these and records each one in a manifest (`data/mess_manifest.json`) so tests and the exam can refer to them.

**37 CIs out of 250 (14.8%)** carry a planted problem, and no CI carries more than one, so each can be tested on its own.

| Mess | CIs affected | Why it matters |
|---|---:|---|
| Exact duplicate names (2 pairs: same name, different ids) | 4 | A name lookup is ambiguous; the answer must say so |
| Near-duplicate names (2 pairs: `booking-db-prod` vs `booking_db_prod`, `Quill Routes` vs `Quill Routes v2`) | 4 | Tests whether retrieval picks the right one |
| Multi-source conflicts: two sources disagree on an attribute | 5 | "Which data do we take?" (see the rule below) |
| Stale owners: `owner_group` is a group that has been disbanded (`active: false`) | 5 | The record has an owner, but nobody to call; different from a missing owner |
| Incomplete discovery: a real dependency missing from the CMDB | 5 | The graph can't see it; Level 4 should find it in runbooks and incident notes |
| Orphans: CIs with no relationships at all | 4 | Impact of an orphan is "nothing", which a vector search may not say |
| Retired CIs still linked to live ones | 4 | Kept in impact answers with a stale-record warning |
| No `owner_group` at all | 3 | "Who owns X?" has no answer; the right reply is "not recorded" |
| One circular dependency: three applications that depend on each other in a loop | 3 | A naive graph walk never ends; BFS must track what it has visited |
| **Total** | **37** | |

Reconciliation problems (the first five rows) are 23 of the 37.

**Multi-source conflicts.** For the 5 conflicting CIs, `data/source_records.jsonl` keeps each source's raw values (for example, discovery says `location: South DC`, a manual record says `North DC`). The CI record holds the reconciled value, picked by a fixed precedence rule:

- Technical attributes (`location`, `environment`, `status`): **discovery wins**, because the tool saw the machine.
- Ownership attributes (`owner_group`, `support_group`): **manual wins**, because a tool can't know who is accountable.
- Otherwise: discovery, then manual, then import.

**Incomplete discovery.** The 5 missing dependencies are written to a separate ground-truth file (`data/hidden_relationships.jsonl`) that is **never loaded into the graph**. Graph search can't find them by design; they are there for Level 4 to recover from text, and to show where a CMDB-only answer is wrong.

## What the exam will ask

The 40-question exam (separate issue) uses this schema in four ways:

- **Lookup:** one record answers it ("Which support group looks after `booking-db-prod`?")
- **Impact (downstream):** walk backwards from a failing CI to the business services affected
- **Root cause (upstream):** walk forwards from a failing service to the infrastructure it needs
- **Counting:** "How many production databases are in South DC?"

## Decisions

The draft's five open questions, answered by Mayank on 3 Dec 2026:

1. **Upstream and downstream.** Agreed: downstream is what depends on a CI (the blast radius), upstream is what a CI depends on.
2. **Redundancy.** Every dependency is a single point of failure in Level 1. Redundant pairs ("degraded, not down") come in as a Level 3 twist.
3. **Retired CIs.** Kept in impact answers, with a warning that the record looks stale: the data problem should be visible, not hidden.
4. **Missing classes.** No new classes for Level 1; keep the 8. Clusters, message queues, cloud services and a service-offering layer are parked for later. Certificates are planned for Level 4: expired certificates cause surprise outages and show up naturally in runbooks and incident notes, which suits entity extraction.
5. **How messy is realistic?** Duplicates are common too, along with conflicting data from multiple sources ("which data to take"), rightful ownership (stale owners still listed), and incomplete discovery. The mess mix above was reweighted to match: 37 CIs (14.8%), 23 of them reconciliation problems.
