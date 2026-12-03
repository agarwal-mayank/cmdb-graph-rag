# CMDB schema (Level 1 draft)

> **Status:** draft for review. The generator is not written yet; it waits for this schema to be approved.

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
| `application` | 30 | Software that delivers a service | Shipment Booking, Route Planner, Driver Payroll |
| `app_server` | 45 | A running instance of an application tier (web, API, batch) | `booking-web-01`, `routeplan-api-02` |
| `database` | 28 | A database instance | `booking-db-prod`, `payroll-db-prod` |
| `host` | 80 | 64 virtual machines and 16 physical servers (attribute `virtual`) | `qf-vm-n-031`, `qf-esx-s-04` |
| `load_balancer` | 8 | Spreads traffic across app servers | `qf-lb-n-01` |
| `network_device` | 35 | Switches, routers and firewalls (attribute `device_type`) | `qf-sw-n-12`, `qf-fw-s-01` |
| `storage` | 12 | Storage arrays and volumes | `qf-san-n-02` |
| **Total** | **250** | | |

Names follow a loose `qf-<type>-<site>-<nn>` pattern for infrastructure (`n` North, `s` South, `c` Cloud), and plain English for services and applications. The pattern is broken on purpose in a few places (see [Deliberate mess](#deliberate-mess)).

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

Class-specific extras: `host.virtual` (true/false), `network_device.device_type` (`switch`, `router`, `firewall`), `business_service.criticality` (`high`, `medium`, `low`).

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

Seven relationship types in all. `connects_to` is the only one not followed: following a two-way peer link would mark half the network as impacted by any one switch.

Rough edge counts: about 450 to 500 edges in total, most of them `hosted_on`, `runs_on` and `uplinks_to`.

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

An impact example: storage array `qf-san-n-02` fails → `payroll-db-prod` (stores_on) → Driver Payroll (depends_on) → business service **Pay Drivers** (depends_on). Three hops, four records. A vector search for "what breaks if qf-san-n-02 fails" will find the storage record and probably the database, but is unlikely to reach the business service.

## Deliberate mess

Real CMDBs are messy, and a clean one would flatter both methods. The generator plants these, and records each one in a manifest so tests and the exam can refer to them:

| Mess | How many | Why it matters |
|---|---:|---|
| Orphans: CIs with no relationships at all | 6 | Impact of an orphan is "nothing", which a vector search may not say |
| Exact duplicate names (two CIs, same name, different ids) | 2 pairs | A name lookup is ambiguous; the answer must say so |
| Near-duplicate names (`booking-db-prod` vs `booking_db_prod`, `Route Planner` vs `Route Planner v2`) | 3 pairs | Tests whether retrieval picks the right one |
| Retired CIs still linked to live ones | 5 | Should a retired CI count in an impact answer? (open question 3) |
| One circular dependency: three applications that depend on each other in a loop | 1 loop | A naive graph walk never ends; BFS must track what it has visited |
| CIs with no `owner_group` | 8 | "Who owns X?" has no answer; the right reply is "not recorded" |

## What the exam will ask

The 40-question exam (separate issue) uses this schema in four ways:

- **Lookup:** one record answers it ("Which support group looks after `booking-db-prod`?")
- **Impact (downstream):** walk backwards from a failing CI to the business services affected
- **Root cause (upstream):** walk forwards from a failing service to the infrastructure it needs
- **Counting:** "How many production databases are in South DC?"

## Open questions for Mayank

1. **Upstream and downstream.** Here "downstream" means the things that depend on a CI (the blast radius) and "upstream" means what a CI depends on. Does that match the way you and your teams use the words, or is it the other way round in your experience?
2. **Redundancy.** A load balancer pair or a clustered database means one failure often doesn't take the service down. Should Level 1 model redundant pairs (so impact says "degraded" rather than "down"), or keep every dependency as a single point of failure for now?
3. **Retired CIs.** When a retired CI is still linked, should impact answers leave it out, or include it with a warning that the record looks stale?
4. **Missing classes.** Is anything missing that matters for real impact analysis: clusters, certificates, message queues or middleware, cloud services, or a service offering layer between business service and application?
5. **How messy is realistic?** The plan is about 30 CIs (12%) with some planted problem. From the CMDBs you've run, is that too clean, too messy, or about right, and which problem is most common in practice?
