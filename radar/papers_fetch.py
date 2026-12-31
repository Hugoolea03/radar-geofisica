"""Recolecta papers nuevos de TODA la geofísica (solo biblioteca estándar).
Fuentes: OpenAlex (casi todas las revistas, con abstract) y arXiv (physics.geo-ph).
Uso: python3 papers_fetch.py [dias=3] [salida.json]"""
import json, os, re, sys, time, datetime as dt, urllib.request, urllib.parse, xml.etree.ElementTree as ET

DIAS = int(sys.argv[1]) if len(sys.argv) > 1 else 3
OUT = sys.argv[2] if len(sys.argv) > 2 else f"papers_raw_{dt.date.today()}.json"
HOY = dt.date.today(); DESDE = HOY - dt.timedelta(days=DIAS)
UA = {"User-Agent": "geofisica-radar/1.0 (research dashboard)"}

def get(url, tries=3):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=40) as r:
                return r.read()
        except Exception as e:
            if i == tries - 1: raise
            time.sleep(3 * (i + 1))

def abstract(inv):
    if not inv: return ""
    pos = sorted((p, w) for w, ps in inv.items() for p in ps)
    return " ".join(w for _, w in pos)

def openalex(filtro, etiqueta, busqueda=None):
    sel = "id,doi,title,publication_date,authorships,primary_location,primary_topic,abstract_inverted_index,open_access,type"
    cursor, out = "*", []
    while cursor and len(out) < 2000:
        prm = {"filter": filtro, "per-page": 200, "cursor": cursor, "select": sel}
        if busqueda: prm["search"] = busqueda
        if os.environ.get("OPENALEX_API_KEY"): prm["api_key"] = os.environ["OPENALEX_API_KEY"]
        q = urllib.parse.urlencode(prm)
        d = json.loads(get("https://api.openalex.org/works?" + q))
        for w in d.get("results", []):
            if w.get("type") not in ("article", "preprint", "review", "letter"): continue
            loc = w.get("primary_location") or {}; src = loc.get("source") or {}; t = w.get("primary_topic") or {}
            doi = (w.get("doi") or "").replace("https://doi.org/", "").lower()
            out.append(dict(
                id=doi or w["id"].rsplit("/", 1)[-1], fecha=w.get("publication_date"), titulo=w.get("title") or "",
                autores=", ".join(a["author"]["display_name"] for a in (w.get("authorships") or [])[:4]) + (" et al." if len(w.get("authorships") or []) > 4 else ""),
                fuente=src.get("display_name") or "", url=("https://doi.org/" + doi) if doi else (loc.get("landing_page_url") or w["id"]),
                acceso_abierto=bool((w.get("open_access") or {}).get("is_oa")), tema=t.get("display_name", ""),
                subcampo=(t.get("subfield") or {}).get("display_name", ""), abstract=abstract(w.get("abstract_inverted_index")), origen=etiqueta))
        cursor = d.get("meta", {}).get("next_cursor"); time.sleep(0.2)
        if not d.get("results"): break
    return out

def crossref(issn, nombre):
    """Trabajos registrados desde DESDE en una revista (Crossref no pide clave)."""
    q = urllib.parse.urlencode({"filter": f"issn:{issn},from-created-date:{DESDE}", "rows": 300,
                                "select": "DOI,title,author,published,container-title,abstract,URL,type"})
    d = json.loads(get("https://api.crossref.org/works?" + q))
    out = []
    for w in d.get("message", {}).get("items", []):
        if w.get("type") not in ("journal-article", "posted-content"): continue
        au = w.get("author") or []
        nombres = [" ".join(x for x in [a.get("given"), a.get("family")] if x) or a.get("name", "") for a in au]
        fp = ((w.get("published") or {}).get("date-parts") or [[None]])[0]
        fecha = "-".join(f"{x:02d}" if i else str(x) for i, x in enumerate(fp) if x) if fp and fp[0] else ""
        doi = w.get("DOI", "").lower()
        out.append(dict(id=doi, fecha=fecha, titulo=" ".join(w.get("title") or []), autores=", ".join(nombres[:4]) + (" et al." if len(nombres) > 4 else ""),
                        fuente=(w.get("container-title") or [nombre])[0], url="https://doi.org/" + doi, acceso_abierto=None, tema="", subcampo="",
                        abstract=re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", w.get("abstract") or "")).strip(), origen="crossref"))
    return out

def arxiv():
    q = urllib.parse.urlencode({"search_query": "cat:physics.geo-ph", "sortBy": "submittedDate", "sortOrder": "descending", "max_results": 300})
    r = ET.fromstring(get("https://export.arxiv.org/api/query?" + q))
    ns = {"a": "http://www.w3.org/2005/Atom", "x": "http://arxiv.org/schemas/atom"}; out = []
    for e in r.findall("a:entry", ns):
        g = lambda t: (e.find(t, ns).text or "").strip().replace("\n", " ")
        fecha = g("a:published")[:10]
        if fecha < str(DESDE): continue
        au = [a.find("a:name", ns).text for a in e.findall("a:author", ns)]
        aid = g("a:id").rsplit("/", 1)[-1].split("v")[0]
        doi = e.find("x:doi", ns); jr = e.find("x:journal_ref", ns)
        out.append(dict(id=aid, fecha=fecha, titulo=g("a:title"), autores=", ".join(au[:4]) + (" et al." if len(au) > 4 else ""),
                        fuente="arXiv (preprint)", url=f"https://arxiv.org/abs/{aid}", acceso_abierto=True, tema="", subcampo="Geophysics",
                        abstract=g("a:summary"), origen="arxiv", doi=(doi.text.lower() if doi is not None else ""), journal_ref=(jr.text if jr is not None else "")))
    return out

rango = f"from_publication_date:{DESDE},to_publication_date:{HOY}"
filas, revistas = [], []
try:
    revistas = json.load(open(os.environ.get("REVISTAS", "data/revistas.json")))
except Exception as e:
    print("aviso: sin catálogo de revistas", e)
# 1) Crossref, revista por revista (todas las del catálogo con ISSN), 6 consultas a la vez
from concurrent.futures import ThreadPoolExecutor
fallos = 0
def una_revista(r):
    issns = [r.get("issn_l")] + [x for x in (r.get("issns") or []) if x != r.get("issn_l")]
    for issn in [x for x in issns if x][:2]:
        try:
            return crossref(issn, r["nombre"])
        except Exception:
            continue
    return None
with ThreadPoolExecutor(max_workers=6) as ex:
    for res in ex.map(una_revista, revistas):
        if res is None: fallos += 1
        else: filas += res
print(f"Crossref: {sum(1 for f in filas if f['origen'] == 'crossref')} trabajos de {len(revistas)} revistas ({fallos} revistas sin respuesta)")
# 2) OpenAlex (subcampo Geophysics y revistas principales); sin clave suele dar 429 desde GitHub
try:
    filas += openalex(f"primary_topic.subfield.id:subfields/1908,{rango}", "openalex-geofisica")
    ids = [r["openalex_id"] for r in revistas if r.get("openalex_id") and r.get("enfoque", "principal") == "principal"]
    for i in range(0, len(ids), 50):
        filas += openalex(f"primary_location.source.id:{'|'.join(ids[i:i + 50])},{rango}", "openalex-revistas")
except Exception as e:
    print("aviso: OpenAlex no disponible", e)
for termino in (["seismic", "geophysical", "petrophysics", "well log", "magnetotelluric", "ground penetrating radar", "gravity magnetic"] if os.environ.get("OPENALEX_API_KEY") else []):
    try:
        filas += openalex(rango, "openalex-palabras", termino)
    except Exception as e:
        print("aviso: OpenAlex búsqueda", termino, e)
# 3) arXiv
try:
    filas += arxiv()
except Exception as e:
    print("aviso: arXiv no disponible", e)
filas.sort(key=lambda f: 0 if f.get("abstract") else 1)  # si hay duplicados, se queda la versión con abstract
vistos, unicos = set(), []
for f in filas:
    k = f.get("doi") or f["id"]
    if k in vistos or f["id"] in vistos: continue
    vistos.update({k, f["id"]}); unicos.append(f)
os.makedirs(os.path.dirname(OUT) or ".", exist_ok=True)
json.dump({"generado": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "desde": str(DESDE), "rows": unicos}, open(OUT, "w"), ensure_ascii=False)
print(f"{len(unicos)} papers ({sum(1 for f in unicos if f['abstract'])} con abstract) desde {DESDE} -> {OUT}")
