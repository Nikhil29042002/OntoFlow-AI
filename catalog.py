"""Build the sample ontology and labeled evaluation set."""

import json
from pathlib import Path
from rdflib import Graph, Namespace, Literal, RDF, RDFS, OWL

ROOT = Path(__file__).parent
NS = Namespace("https://example.org/ontoflow#")
SERVICES = [
    (
        "vpn",
        "Network",
        "high",
        "remote access",
        "tunnel",
        "Check the VPN client status and confirm internet connectivity.",
    ),
    (
        "email",
        "Messaging",
        "normal",
        "mailbox",
        "outlook",
        "Check mailbox capacity and the messaging status page.",
    ),
    (
        "payroll",
        "Finance",
        "high",
        "payslip",
        "salary",
        "Confirm the pay period in the employee portal.",
    ),
    (
        "laptop",
        "Hardware",
        "normal",
        "notebook",
        "workstation",
        "Record the asset tag and check the charging indicator.",
    ),
    (
        "printer",
        "Hardware",
        "low",
        "printing",
        "toner",
        "Check the print queue and paper tray.",
    ),
    (
        "wifi",
        "Network",
        "normal",
        "wireless",
        "wi-fi",
        "Confirm the office location and network name.",
    ),
    (
        "calendar",
        "Messaging",
        "low",
        "meetings",
        "scheduling",
        "Check the meeting time zone and organizer.",
    ),
    (
        "crm",
        "SalesOps",
        "high",
        "salesforce",
        "leads",
        "Record the affected sales view and timestamp.",
    ),
    (
        "storage",
        "Cloud",
        "normal",
        "drive",
        "files",
        "Check the cloud quota and synchronization status.",
    ),
    (
        "benefits",
        "HR",
        "low",
        "insurance",
        "enrollment",
        "Review the enrollment window in the HR portal.",
    ),
]


def build():
    g = Graph()
    g.bind("of", NS)
    for cls in (NS.Service, NS.Team):
        g.add((cls, RDF.type, OWL.Class))
    for prop in (NS.alias, NS.priority, NS.guide, NS.owner):
        g.add(
            (
                prop,
                RDF.type,
                OWL.ObjectProperty if prop == NS.owner else OWL.DatatypeProperty,
            )
        )
        g.add((prop, RDFS.domain, NS.Service))
    g.add((NS.owner, RDFS.range, NS.Team))
    rows = []
    for name, team, priority, a, b, guide in SERVICES:
        service = NS[name]
        g.add((service, RDF.type, NS.Service))
        g.add((service, RDFS.label, Literal(name)))
        g.add((service, NS.owner, NS[team]))
        g.add((NS[team], RDF.type, NS.Team))
        g.add((NS[team], RDFS.label, Literal(team)))
        g.add((service, NS.priority, Literal(priority)))
        g.add((service, NS.guide, Literal(guide)))
        for alias in (name, a, b):
            g.add((service, NS.alias, Literal(alias)))
        for i, pattern in enumerate(
            [
                "{} unavailable",
                "Need help with {}",
                "My {} stopped working",
                "{} error today",
                "Cannot use {}",
                "{} issue after update",
                "Please check {}",
                "{} is slow",
                "Unable to open {}",
                "{} fails on startup",
            ]
        ):
            rows.append(
                dict(
                    request=pattern.format((name, a, b)[i % 3]),
                    service=name,
                    team=team,
                    priority=priority,
                )
            )
    g.serialize(ROOT / "enterprise.ttl", format="turtle")
    (ROOT / "golden.json").write_text(
        json.dumps(rows, indent=2) + "\n", encoding="utf8"
    )
    print(len(g), "triples,", len(rows), "cases")


if __name__ == "__main__":
    build()
