#!/usr/bin/env python3
"""Find cross-reference conflicts between a hub ontology (e.g. MONDO) and another ontology.

Idea: if hub term H says it is equivalent to external ID X *and* to term B1 of the other
ontology, then the other ontology should also put X on B1. If it puts X only on a different
term B2, one of the two ontologies has a wrong mapping (or they disagree on granularity).

Usage:
  python xref_conflicts.py --hub mondo.obo --other doid.obo --other-prefix DOID --out conflicts.csv
"""
import argparse, collections, csv, re

# other-ontology xref prefix -> hub prefix
PREFIX_MAP = {"ORDO": "Orphanet", "MIM": "OMIM", "UMLS_CUI": "UMLS", "NCI": "NCIT",
              "MSH": "MESH", "MeSH": "MESH", "ICD-10": "ICD10WHO", "ICD-11": "icd11.foundation"}

def norm(x):
    if ":" not in x: return x
    p, i = x.split(":", 1)
    if p.startswith("SNOMEDCT"): p = "SCTID"
    p = PREFIX_MAP.get(p, p)
    if p == "OMIM" and i.startswith("PS"): p, i = "OMIMPS", i[2:]
    return p + ":" + i

def parse_obo(path):
    terms, cur = {}, None
    with open(path, encoding="utf8") as f:
        for l in f:
            l = l.rstrip("\n")
            if l == "[Term]": cur = {"x": [], "p": set(), "obs": False, "name": ""}; continue
            if l.startswith("["): cur = None; continue
            if cur is None: continue
            if l.startswith("id: "): cur["id"] = l[4:].strip(); terms[cur["id"]] = cur
            elif l.startswith("name: "): cur["name"] = l[6:]
            elif l.startswith("is_obsolete: true"): cur["obs"] = True
            elif l.startswith("is_a: "): cur["p"].add(l[6:].split(" ")[0])
            elif l.startswith("xref: "): cur["x"].append((l[6:].split(" ")[0], l[6:]))
    return terms

def parse_ordo_owl(path, exact_only=True):
    """Minimal reader for Orphanet's ORDO OWL file (classes, labels, parents, xrefs)."""
    txt = open(path, encoding="utf8").read()
    oid = lambda iri: "Orphanet:" + iri.rsplit("_", 1)[1]
    terms = {}
    for m in re.finditer(r'<(?:owl:)?Class rdf:about="[^"]*?(Orphanet_\d+)">(.*?)</(?:owl:)?Class>', txt, re.S):
        b = m.group(2); i = oid(m.group(1))
        lab = re.search(r"<rdfs:label[^>]*>([^<]*)<", b)
        terms[i] = {"id": i, "name": lab.group(1) if lab else "", "obs": (lab.group(1) if lab else "").upper().startswith("OBSOLETE") or "deprecated" in b,
                    "p": {oid(p) for p in re.findall(r'<(?:rdfs:subClassOf|(?:owl:)?someValuesFrom) rdf:resource="[^"]*?(Orphanet_\d+)"', b)}, "x": []}
        if not exact_only:
            terms[i]["x"] = [(x, x) for x in re.findall(r"<oboInOwl:hasDbXref[^>]*>([^<]*)<", b)]
    if exact_only:
        for m in re.finditer(r"<(?:owl:)?Axiom>(.*?)</(?:owl:)?Axiom>", txt, re.S):
            b = m.group(1)
            s = re.search(r'annotatedSource rdf:resource="[^"]*?(Orphanet_\d+)"', b)
            t = re.search(r"<(?:owl:)?annotatedTarget[^>]*>([^<]*)<", b)
            q = re.search(r"<obo:ECO_0000218[^>]*>([^<]*)<", b)
            if s and t and q and q.group(1).strip().startswith("E ") and oid(s.group(1)) in terms:
                terms[oid(s.group(1))]["x"].append((t.group(1), t.group(1)))
    return terms

def ancestors(terms, x):
    seen, stack = set(), [x]
    while stack:
        for p in terms.get(stack.pop(), {}).get("p", ()):
            if p not in seen: seen.add(p); stack.append(p)
    return seen

def find_conflicts(hub, other, other_prefix, prefixes=None, equiv_tag="MONDO:equivalentTo"):
    hub_ext = collections.defaultdict(set); hub_b = collections.defaultdict(set)
    for t in hub.values():
        if t["obs"]: continue
        for i, body in t["x"]:
            if equiv_tag and equiv_tag not in body: continue
            if i.startswith(other_prefix + ":"): hub_b[t["id"]].add(i)
            else: hub_ext[i].add(t["id"])
    oth_ext = collections.defaultdict(set)
    for t in other.values():
        if t["obs"]: continue
        for i, _ in t["x"]: oth_ext[norm(i)].add(t["id"])
    rows, agree = [], collections.Counter()
    for x, hs in sorted(hub_ext.items()):
        pfx = x.split(":")[0]
        if prefixes and pfx not in prefixes: continue
        if x not in oth_ext: continue
        for h in sorted(hs):
            bs = hub_b.get(h)
            if not bs: continue
            ds = oth_ext[x]
            if bs & ds: agree[pfx] += 1; continue
            for b in sorted(bs):
                for d in sorted(ds):
                    if b not in other or other[b]["obs"]: kind = "hub_points_to_obsolete_or_missing"
                    elif d in ancestors(other, b) or b in ancestors(other, d): kind = "granularity"
                    else: kind = "unrelated"
                    rows.append({"kind": kind, "prefix": pfx, "external_id": x, "hub_id": h, "hub_name": hub[h]["name"],
                                 "hub_maps_to": b, "hub_maps_to_name": other.get(b, {}).get("name", ""),
                                 "other_has_id_on": d, "other_has_id_on_name": other[d]["name"]})
    return rows, agree

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--hub", required=True, help="hub ontology in OBO format (e.g. mondo.obo)")
    ap.add_argument("--other", required=True, help="other ontology: .obo, or Orphanet's ORDO .owl")
    ap.add_argument("--other-prefix", required=True, help="ID prefix of the other ontology, e.g. DOID or Orphanet")
    ap.add_argument("--prefixes", help="comma-separated external ID prefixes to check (default: all shared)")
    ap.add_argument("--all-ordo-xrefs", action="store_true", help="for ORDO: use all xrefs, not only exact (E) ones")
    ap.add_argument("--out", default="conflicts.csv")
    a = ap.parse_args()
    hub = parse_obo(a.hub)
    other = parse_ordo_owl(a.other, not a.all_ordo_xrefs) if a.other.endswith(".owl") else parse_obo(a.other)
    rows, agree = find_conflicts(hub, other, a.other_prefix, set(a.prefixes.split(",")) if a.prefixes else None)
    with open(a.out, "w", newline="", encoding="utf8") as f:
        w = csv.DictWriter(f, fieldnames=["kind", "prefix", "external_id", "hub_id", "hub_name", "hub_maps_to",
                                          "hub_maps_to_name", "other_has_id_on", "other_has_id_on_name"])
        w.writeheader(); w.writerows(rows)
    c = collections.Counter((r["prefix"], r["kind"]) for r in rows)
    ids = collections.Counter()
    for p, k, x in {(r["prefix"], r["kind"], r["external_id"]) for r in rows}: ids[(p, k)] += 1
    print(f"{'prefix':18}{'agree':>8}{'unrelated':>11}{'granularity':>13}{'obsolete':>10}   (distinct external IDs)")
    for p in sorted(set(agree) | {p for p, _ in c}):
        print(f"{p:18}{agree[p]:>8}{ids[(p,'unrelated')]:>11}{ids[(p,'granularity')]:>13}{ids[(p,'hub_points_to_obsolete_or_missing')]:>10}")
    print(f"{len(rows)} rows written to {a.out}")

if __name__ == "__main__":
    main()
