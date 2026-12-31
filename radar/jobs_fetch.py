"""Recolecta vacantes de geofísica y geociencias en todo el mundo.
1) Portales de las empresas de data/empresas.json con API pública (Workday, Greenhouse, Lever, SmartRecruiters,
   Ashby, Breezy, Recruitee, Personio). 2) JobSpy (LinkedIn, Indeed, Glassdoor) por términos y países.
Uso: python3 jobs_fetch.py [salida.json] [empresas.json]"""
import json, os, sys, time, datetime as dt, urllib.request, urllib.error, urllib.parse, re, xml.etree.ElementTree as ET

OUT = sys.argv[1] if len(sys.argv) > 1 else f"jobs_raw_{dt.date.today()}.json"
EMP = sys.argv[2] if len(sys.argv) > 2 else "data/empresas.json"
MODO = sys.argv[3] if len(sys.argv) > 3 else "todo"   # portales | jobspy-geofisica | jobspy-geologia | todo
UA = {"User-Agent": "Mozilla/5.0 (geofisica-radar)", "Content-Type": "application/json", "Accept": "application/json"}
TERMINOS = ["geophysicist", "seismic", "petrophysicist", "geoscientist", "geologist", "hydrogeologist", "geotechnical"]
RELEVANTE = re.compile(r"geophys|seismi|petrophys|geoscien|geolog|reservoir|subsurface|well ?log|wireline|logging|geotherm|"
                       r"magnetotell|gravity|gravim|hydrograph|interpret|velocity|inversion|fwi|imaging|carbon storage|\bccs\b|"
                       r"geodata|earth scien|das\b|fib(er|re) optic|microseism|survey|exploration|geofís|geocien|sísmic|petrofís|"
                       r"hydrogeo|groundwater|geotech|mining|\bmine\b|mineral|\bore\b|resource geolog|grade control|sedimentolog|"
                       r"stratigraph|structural geolog|geólog|geolog|hidrogeól|geotécn|minería", re.I)
PEQUENA = 80  # empresas con pocas vacantes: se guardan todas y la tarea de Claude decide

def req(url, data=None, intentos=4, raw=False):
    body = json.dumps(data).encode() if data is not None else None
    for i in range(intentos):
        try:
            h = dict(UA, Accept="application/rss+xml, application/xml, text/xml, */*") if raw else UA
            with urllib.request.urlopen(urllib.request.Request(url, data=body, headers=h), timeout=60) as r:
                b = r.read(); return b if raw else json.loads(b)
        except urllib.error.HTTPError as e:
            if e.code != 429 or i == intentos - 1: raise
            time.sleep(20 * (i + 1))

def workday(p):
    base = f"https://{p['host']}/wday/cxs/{p['tenant']}/{p['site']}/jobs"
    total = req(base, {"appliedFacets": {}, "limit": 1, "offset": 0, "searchText": ""}).get("total", 0)
    consultas = [""] if total <= PEQUENA else TERMINOS
    for t in consultas:
        off = 0
        while off < (200 if not t else 60):
            d = req(base, {"appliedFacets": {}, "limit": 20, "offset": off, "searchText": t}); time.sleep(2)
            js = d.get("jobPostings", [])
            for j in js:
                yield dict(puesto=j.get("title", ""), ubicacion=j.get("locationsText", ""), publicada_texto=j.get("postedOn", ""),
                           req_id=(j.get("bulletFields") or [""])[0], url=f"https://{p['host']}/{p['site']}{j.get('externalPath', '')}")
            if len(js) < 20: break
            off += 20
    yield {"_total": total}

def greenhouse(p):
    d = req(f"https://boards-api.greenhouse.io/v1/boards/{p['token']}/jobs")
    for j in d.get("jobs", []):
        yield dict(puesto=j.get("title", ""), ubicacion=(j.get("location") or {}).get("name", ""), publicada_texto=j.get("updated_at", "")[:10],
                   req_id=str(j.get("id", "")), url=j.get("absolute_url", ""))
    yield {"_total": len(d.get("jobs", []))}

def lever(p):
    host = "api.eu.lever.co" if str(p.get("region", "")).lower() == "eu" else "api.lever.co"
    d = req(f"https://{host}/v0/postings/{p['empresa']}?mode=json")
    for j in d:
        c = j.get("categories") or {}
        yield dict(puesto=j.get("text", ""), ubicacion=c.get("location", ""), publicada_texto=str(dt.date.fromtimestamp(j.get("createdAt", 0) / 1000)),
                   req_id=j.get("id", ""), url=j.get("hostedUrl", ""), descripcion=j.get("descriptionPlain", ""))
    yield {"_total": len(d)}

def smartrecruiters(p):
    off, total = 0, 0
    while True:
        q = f"&q={urllib.parse.quote(p['filtro_q'])}" if p.get("filtro_q") else ""
        d = req(f"https://api.smartrecruiters.com/v1/companies/{p['id']}/postings?limit=100&offset={off}{q}")
        total = d.get("totalFound", 0)
        for j in d.get("content", []):
            l = j.get("location") or {}
            yield dict(puesto=j.get("name", ""), ubicacion=", ".join(x for x in [l.get("city"), l.get("country")] if x),
                       publicada_texto=str(j.get("releasedDate", ""))[:10], req_id=j.get("refNumber") or j.get("id", ""),
                       url=f"https://jobs.smartrecruiters.com/{p['id']}/{j.get('id')}")
        off += 100
        if off >= total or off >= 1000: break
    yield {"_total": total}

def ashby(p):
    d = req(f"https://api.ashbyhq.com/posting-api/job-board/{p['org']}")
    for j in d.get("jobs", []):
        yield dict(puesto=j.get("title", ""), ubicacion=j.get("location", ""), publicada_texto=str(j.get("publishedAt", ""))[:10],
                   req_id=j.get("id", ""), url=j.get("jobUrl", ""), descripcion=j.get("descriptionPlain", ""))
    yield {"_total": len(d.get("jobs", []))}

def breezy(p):
    d = req(f"https://{p['empresa']}.breezy.hr/json")
    for j in d:
        l = j.get("location") or {}
        yield dict(puesto=j.get("name", ""), ubicacion=l.get("name", "") if isinstance(l, dict) else str(l),
                   publicada_texto=str(j.get("published_date", ""))[:10], req_id=str(j.get("id", "")), url=j.get("url", ""))
    yield {"_total": len(d)}

def recruitee(p):
    d = req(f"https://{p['empresa']}.recruitee.com/api/offers/")
    for j in d.get("offers", []):
        yield dict(puesto=j.get("title", ""), ubicacion=j.get("location", ""), publicada_texto=str(j.get("published_at", ""))[:10],
                   req_id=str(j.get("id", "")), url=j.get("careers_url", ""))
    yield {"_total": len(d.get("offers", []))}

def personio(p):
    r = ET.fromstring(req(f"https://{p['empresa']}.jobs.personio.de/xml", raw=True)); n = 0
    for j in r.findall("position"):
        n += 1; g = lambda t: (j.findtext(t) or "").strip()
        yield dict(puesto=g("name"), ubicacion=g("office"), publicada_texto=g("createdAt")[:10], req_id=g("id"),
                   url=f"https://{p['empresa']}.jobs.personio.de/job/{g('id')}")
    yield {"_total": n}

def oracle(p):
    import urllib.parse
    base = f"https://{p['host']}/hcmRestApi/resources/latest/recruitingCEJobRequisitions?onlyData=true&expand=requisitionList&finder="
    def pedir(kw, off):
        f = f"findReqs;siteNumber={p['site']},limit=25,offset={off}" + (f',keyword="{kw}"' if kw else "")
        it = (req(base + urllib.parse.quote(f, safe=";=,")).get("items") or [{}])[0]
        return it.get("TotalJobsCount", 0), it.get("requisitionList") or []
    total, _ = pedir("", 0)
    for kw in ([""] if total <= PEQUENA else TERMINOS):
        off = 0
        while off < 200:
            _, js = pedir(kw, off); time.sleep(1)
            for j in js:
                yield dict(puesto=j.get("Title", ""), ubicacion=j.get("PrimaryLocation", ""), publicada_texto=str(j.get("PostedDate", ""))[:10],
                           req_id=str(j.get("Id", "")), url=f"https://{p['host']}/hcmUI/CandidateExperience/en/sites/{p['site']}/job/{j.get('Id')}")
            if len(js) < 25: break
            off += 25
    yield {"_total": total}

def teamtailor(p):
    r = ET.fromstring(req(p["rss"], raw=True)); n = 0
    for it in r.iter("item"):
        n += 1
        yield dict(puesto=(it.findtext("title") or "").strip(), ubicacion="", publicada_texto=(it.findtext("pubDate") or "")[:16],
                   req_id=(it.findtext("guid") or "").strip(), url=(it.findtext("link") or "").strip())
    yield {"_total": n}

def bamboohr(p):
    d = req(f"https://{p['empresa']}.bamboohr.com/careers/list").get("result", [])
    for j in d:
        l = j.get("location") or {}
        yield dict(puesto=j.get("jobOpeningName", ""), ubicacion=", ".join(x for x in [l.get("city"), l.get("state")] if x),
                   publicada_texto="", req_id=str(j.get("id", "")), url=f"https://{p['empresa']}.bamboohr.com/careers/{j.get('id')}")
    yield {"_total": len(d)}

def rippling(p):
    d = req(f"https://api.rippling.com/platform/api/ats/v1/board/{p['empresa']}/jobs")
    d = d if isinstance(d, list) else d.get("items") or d.get("jobs") or []
    for j in d:
        loc = j.get("workLocation") or j.get("location") or {}
        yield dict(puesto=j.get("name") or j.get("title", ""), ubicacion=loc.get("label", "") if isinstance(loc, dict) else str(loc),
                   publicada_texto="", req_id=str(j.get("uuid") or j.get("id", "")), url=j.get("url", ""))
    yield {"_total": len(d)}

def successfactors(p):
    rss = p.get("rss", "")
    if not rss: return
    consultas = TERMINOS + ["geophysics", "geoscience"] if rss.endswith("keywords=") else [""]
    vistos = set()
    for kw in consultas:
        r = ET.fromstring(req(rss + urllib.parse.quote(kw), raw=True)); time.sleep(1)
        for it in r.iter("item"):
            link = (it.findtext("link") or "").strip()
            if link in vistos: continue
            vistos.add(link)
            yield dict(puesto=(it.findtext("title") or "").strip(), ubicacion="", publicada_texto=(it.findtext("pubDate") or "")[:16],
                       req_id=link.rstrip("/").rsplit("/", 1)[-1], url=link)
    yield {"_total": None}

def ukg_ready(p):
    d = req(p["api"])
    js = d.get("job_requisitions") or d.get("jobRequisitions") or d.get("items") or []
    for j in js:
        loc = j.get("location") or {}
        jid = j.get("id") or j.get("job_requisition_id") or ""
        yield dict(puesto=j.get("job_title") or j.get("title", ""), ubicacion=(loc.get("city", "") if isinstance(loc, dict) else str(loc)),
                   publicada_texto=str(j.get("published_date") or "")[:10], req_id=str(jid),
                   url=f"https://{p.get('host', 'secure7.saashr.com')}/ta/{p.get('company_id', '')}.careers?ShowJob={jid}")
    yield {"_total": d.get("total", len(js))}

def adp_workforce_now(p):
    api = p.get("api") or (f"https://workforcenow.adp.com/mascsr/default/careercenter/public/events/staffing/v1/job-requisitions"
                           f"?cid={p['cid']}&ccId={p.get('ccId', '')}&lang=en_US&locale=en_US")
    d = req(api)
    js = d.get("jobRequisitions") or []
    for j in js:
        locs = j.get("requisitionLocations") or [{}]
        a = (locs[0].get("address") or {}) if locs else {}
        jid = j.get("itemID", "")
        yield dict(puesto=j.get("requisitionTitle", ""), ubicacion=", ".join(x for x in [a.get("cityName"), (a.get("countryCode") or "")] if x),
                   publicada_texto=str(j.get("postDate", ""))[:10], req_id=str(jid),
                   url=f"https://workforcenow.adp.com/mascsr/default/mdf/recruitment/recruitment.html?cid={p['cid']}&ccId={p.get('ccId', '')}&jobId={jid}")
    yield {"_total": d.get("meta", {}).get("totalNumber", len(js))}

def eightfold(p):
    vistos, n = set(), 0
    for kw in TERMINOS + ["geophysics", "geoscience", "petrophysics", "wireline"]:
        start = 0
        while start < 100:
            d = req(f"https://{p['host']}/api/pcsx/search?domain={p['domain']}&query={urllib.parse.quote(kw)}&location=&start={start}&sort_by=relevance")
            pos = (d.get("data") or {}).get("positions") or []; time.sleep(1)
            for j in pos:
                if j["id"] in vistos: continue
                vistos.add(j["id"]); n += 1
                yield dict(puesto=j.get("name", ""), ubicacion="; ".join(j.get("locations") or []),
                           publicada_texto=str(dt.date.fromtimestamp(j["postedTs"])) if j.get("postedTs") else "",
                           req_id=str(j.get("displayJobId") or j["id"]), url=f"https://{p['host']}{j.get('positionUrl', '')}")
            if len(pos) < 10: break
            start += 10
    yield {"_total": None}

def wordpress(p):
    d = req(p["api"] + ("&" if "?" in p["api"] else "?") + "per_page=100")
    for j in d:
        titulo = re.sub(r"<[^>]+>", "", (j.get("title") or {}).get("rendered", "")).strip()
        titulo = titulo or re.sub(r"-\d+$", "", j.get("slug", "")).replace("-", " ").strip().capitalize()  # sin título en la API: se usa el slug
        yield dict(puesto=titulo, ubicacion="",
                   publicada_texto=str(j.get("date", ""))[:10], req_id=str(j.get("id", "")), url=j.get("link", ""))
    yield {"_total": len(d)}

def workable(p):
    d = req(f"https://apply.workable.com/api/v3/accounts/{p['empresa']}/jobs",
            {"query": "", "location": [], "department": [], "worktype": [], "remote": []})
    js = d.get("results") or []
    for j in js:
        l = j.get("location") or {}
        yield dict(puesto=j.get("title", ""), ubicacion=", ".join(x for x in [l.get("city"), l.get("country")] if x),
                   publicada_texto=str(j.get("published", ""))[:10], req_id=j.get("shortcode", ""),
                   url=f"https://apply.workable.com/{p['empresa']}/j/{j.get('shortcode', '')}/")
    yield {"_total": d.get("total", len(js))}

LECTORES = dict(workday=workday, greenhouse=greenhouse, lever=lever, smartrecruiters=smartrecruiters, ashby=ashby,
                breezy=breezy, recruitee=recruitee, personio=personio, oracle=oracle, teamtailor=teamtailor,
                bamboohr=bamboohr, rippling=rippling, successfactors=successfactors,
                ukg_ready=ukg_ready, adp_workforce_now=adp_workforce_now,
                eightfold=eightfold, wordpress=wordpress, workable=workable)

filas, avisos, estado = [], [], []
try:
    empresas = json.load(open(EMP))
except Exception as e:
    empresas = []; avisos.append(f"Sin base de empresas ({e})")
for emp in (empresas if MODO in ("portales", "todo") else []):
    tipo = emp.get("ats")
    if tipo == "otro": tipo = (emp.get("ats_param") or {}).get("plataforma") or (emp.get("ats_param") or {}).get("tipo")
    if tipo == "adp_workforcenow": tipo = "adp_workforce_now"
    if tipo in ("otro", None) and "/wp-json/" in str((emp.get("ats_param") or {}).get("api", "")): tipo = "wordpress"
    if tipo == "teamtailor" and not (emp.get("ats_param") or {}).get("rss"): tipo = None
    lector = LECTORES.get(tipo)
    if not lector or not emp.get("ats_param"): continue
    n, total = 0, None
    try:
        items = list(lector(emp["ats_param"]))
        total = next((j["_total"] for j in items if "_total" in j), None)
        for j in items:
            if "_total" in j: continue
            if total is None or total > PEQUENA:
                if not RELEVANTE.search(j["puesto"] + " " + j.get("descripcion", "")[:400]): continue
            j.update(empresa=emp["nombre"], categoria=emp.get("categoria", ""), fuente=f"Portal {emp['ats']}")
            j["descripcion"] = j.get("descripcion", "")[:1500]; filas.append(j); n += 1
        estado.append(dict(empresa=emp["nombre"], ats=emp["ats"], ok=True, total_portal=total, guardadas=n))
    except Exception as e:
        estado.append(dict(empresa=emp["nombre"], ats=emp["ats"], ok=False, error=str(e)[:150]))
    time.sleep(1)

try:
    if MODO not in ("jobspy-geofisica", "jobspy-geologia", "todo"): raise ImportError("modo sin JobSpy")
    from jobspy import scrape_jobs
    GEOFISICA = ["geophysicist", "seismic processing geophysicist", "seismic imaging", "petrophysicist", "geoscientist machine learning",
                 "graduate geophysicist", "geofísico", "geocientista", "quantitative interpretation geophysicist", "geothermal geoscientist"]
    GEOLOGIA = ["geologist", "exploration geologist", "mining geologist", "hydrogeologist", "engineering geologist",
                "graduate geologist", "geólogo", "geólogo de exploración", "resource geologist", "environmental geologist"]
    BUSQUEDAS = GEOFISICA if MODO == "jobspy-geofisica" else GEOLOGIA if MODO == "jobspy-geologia" else GEOFISICA + GEOLOGIA
    PAISES = [("USA", "Houston, TX"), ("USA", "Denver, CO"), ("UK", "United Kingdom"), ("Mexico", "Mexico"), ("Brazil", "Brazil"), ("Canada", "Canada"),
              ("Norway", "Norway"), ("France", "France"), ("Netherlands", "Netherlands"), ("Saudi Arabia", "Saudi Arabia"),
              ("United Arab Emirates", "United Arab Emirates"), ("Malaysia", "Malaysia"), ("Australia", "Australia"), ("India", "India"),
              ("Indonesia", "Indonesia"), ("Germany", "Germany"), ("Colombia", "Colombia"), ("Qatar", "Qatar"), ("Singapore", "Singapore"),
              ("Chile", "Chile"), ("Peru", "Peru"), ("Argentina", "Argentina"), ("South Africa", "South Africa"), ("Oman", "Oman"),
              ("Kuwait", "Kuwait"), ("Spain", "Spain"), ("New Zealand", "New Zealand")]
    limite = time.time() + 60 * float(os.environ.get("JOBSPY_MINUTOS", "75"))
    for termino in BUSQUEDAS:
        for pais, lugar in PAISES:
            if time.time() > limite:
                avisos.append(f"JobSpy se detuvo por tiempo antes de {termino}/{pais}"); break
            try:
                df = scrape_jobs(site_name=["indeed", "linkedin", "glassdoor"], search_term=termino, location=lugar, country_indeed=pais,
                                 results_wanted=15, hours_old=96, description_format="markdown", verbose=0)
            except Exception as e:
                avisos.append(f"JobSpy {termino}/{pais}: {str(e)[:150]}"); continue
            for _, r in df.iterrows():
                g = lambda c: "" if c not in r or str(r[c]) in ("nan", "None", "NaT") else str(r[c])
                if not RELEVANTE.search(g("title") + " " + g("description")[:400]): continue
                filas.append(dict(empresa=g("company"), categoria="", puesto=g("title"), ubicacion=g("location"), publicada_texto=g("date_posted"),
                                  req_id=g("id"), url=g("job_url_direct") or g("job_url"), fuente=f"JobSpy {g('site')}",
                                  descripcion=g("description")[:1500], nivel_texto=g("job_level"), remoto=g("is_remote")))
            time.sleep(2)
except ImportError as e:
    if MODO != "portales": avisos.append(f"JobSpy no corrió: {e}")

vistos, unicos = set(), []
for f in filas:
    k = (f["empresa"].lower(), f["puesto"].lower(), f["ubicacion"].lower())
    if k in vistos or (f["url"] and f["url"] in vistos): continue
    vistos.update({k, f["url"]}); unicos.append(f)
os.makedirs(os.path.dirname(OUT) or ".", exist_ok=True)
json.dump({"generado": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "portales": estado, "avisos": avisos, "rows": unicos},
          open(OUT, "w"), ensure_ascii=False)
print(f"{len(unicos)} vacantes; portales leídos {sum(e['ok'] for e in estado)}/{len(estado)}; {len(avisos)} avisos -> {OUT}")
