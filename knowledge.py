import re
from rdflib import Graph
from catalog import ROOT, NS

GRAPH = Graph().parse(ROOT / "enterprise.ttl")
QUERIES = {
    "aliases": "SELECT ?s ?alias WHERE { ?s of:alias ?alias }",
    "routing": "SELECT ?team ?priority WHERE { ?s of:owner/rdfs:label ?team ; of:priority ?priority }",
    "guides": "SELECT ?s ?guide WHERE { ?s of:guide ?guide }",
    "services": "SELECT ?s WHERE { ?s a of:Service }",
    "teams": "SELECT ?t WHERE { ?t a of:Team }",
    "owners": "SELECT ?s ?t WHERE { ?s of:owner ?t }",
    "urgent": "SELECT ?s WHERE { ?s of:priority 'high' }",
    "shared": "SELECT ?t WHERE { ?s of:owner ?t } GROUP BY ?t HAVING(COUNT(?s)>1)",
    "workload": "SELECT ?t (COUNT(?s) AS ?total) WHERE { ?s of:owner ?t } GROUP BY ?t",
    "distribution": "SELECT ?p (COUNT(?s) AS ?total) WHERE { ?s of:priority ?p } GROUP BY ?p",
    "labels": "SELECT ?s ?name WHERE { ?s a of:Service ; rdfs:label ?name }",
    "missing_owner": "SELECT ?s WHERE { ?s a of:Service FILTER NOT EXISTS { ?s of:owner ?t } }",
    "missing_guide": "SELECT ?s WHERE { ?s a of:Service FILTER NOT EXISTS { ?s of:guide ?g } }",
    "duplicates": "SELECT ?a WHERE { ?s of:alias ?a } GROUP BY ?a HAVING(COUNT(DISTINCT ?s)>1)",
    "classes": "SELECT ?c WHERE { ?c a owl:Class }",
    "properties": "SELECT ?p WHERE { ?p rdfs:domain of:Service }",
}


def query(key, **bindings):
    return list(GRAPH.query(QUERIES[key], initNs={"of": NS}, initBindings=bindings))


ALIASES = {str(a): str(s).split("#")[-1] for s, a in query("aliases")}
GUIDES = {str(s).split("#")[-1]: str(g) for s, g in query("guides")}


def identify(request):
    hits = {
        s
        for a, s in ALIASES.items()
        if re.search(r"\b" + re.escape(a) + r"\b", request.lower())
    }
    return hits.pop() if len(hits) == 1 else None


def route(service):
    team, priority = query("routing", s=NS[service])[0]
    return dict(team=str(team), priority=str(priority))


if __name__ == "__main__":
    import sys

    for row in query(sys.argv[1]):
        print(*row)
