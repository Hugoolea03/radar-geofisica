"""Recolecta vacantes de geofísica y geociencias en todo el mundo.
Fuentes: portales de empresas con API pública (Workday, Greenhouse, Breezy) y, si está instalado, JobSpy
(LinkedIn, Indeed, Glassdoor). Uso: python3 jobs_fetch.py [salida.json]"""
import json, sys, time, datetime as dt, urllib.request, urllib.error, re

OUT = sys.argv[1] if len(sys.argv) > 1 else f"jobs_raw_{dt.date.today()}.json"
UA = {"User-Agent": "geofisica-radar/1.0 (job dashboard)", "Content-Type": "application/json", "Accept": "application/json"}
TERMINOS = ["geophysicist", "seismic", "petrophysicist", "geoscientist", "geologist"]
RELEVANTE = re.compile(r"geophys|seismic|petrophys|geoscien|geolog|imaging geo|reservoir|subsurface|well log|wireline|logging|geotherm|"
                       r"magnetotell|gravity|hydrograph|interpretation|velocity model|inversion|fwi|carbon storage|ccs|geodata|earth scien", re.I)

def req(url, data=None, intentos=4):
    body = json.dumps(data).encode() if data is not None else None
    for i in range(intentos):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, data=body, headers=UA), timeout=60) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            if e.code != 429 or i == intentos - 1: raise
            time.sleep(20 * (i + 1))  # el portal pide bajar el ritmo

filas, avisos = [], []
def add(**k):
    if RELEVANTE.search(k.get("puesto", "") + " " + k.get("descripcion", "")[:400]):
        k.setdefault("descripcion", ""); k["descripcion"] = k["descripcion"][:1500]; filas.append(k)

# Workday: (empresa, host, tenant, sitio)
WORKDAY = [("Viridien", "cgg.wd103.myworkdayjobs.com", "cgg", "viridiencareers"),
           ("Viridien", "cgg.wd103.myworkdayjobs.com", "cgg", "viridiengraduate"),
           ("Baker Hughes", "bakerhughes.wd5.myworkdayjobs.com", "bakerhughes", "BakerHughes"),
           ("Shell", "shell.wd3.myworkdayjobs.com", "shell", "ShellCareers")]
for emp, host, ten, sitio in WORKDAY:
    vistos = set()
    for t in TERMINOS:
        try:
            d = req(f"https://{host}/wday/cxs/{ten}/{sitio}/jobs", {"appliedFacets": {}, "limit": 20, "offset": 0, "searchText": t})
        except Exception as e:
            avisos.append(f"Workday {emp}/{sitio} '{t}': {e}"); continue
        for j in d.get("jobPostings", []):
            path = j.get("externalPath", "")
            if path in vistos: continue
            vistos.add(path)
            add(empresa=emp, puesto=j.get("title", ""), ubicacion=j.get("locationsText", ""), publicada_texto=j.get("postedOn", ""),
                req_id=(j.get("bulletFields") or [""])[0], url=f"https://{host}/{sitio}{path}", fuente=f"Workday {sitio}")
        time.sleep(4)

# Greenhouse (boards públicos)
for emp, board, api in [("Quaise Energy", "quaise", "https://boards-api.greenhouse.io/v1/boards/quaise/jobs"),
                        ("Fervo Energy", "fervoenergy", "https://boards-api.greenhouse.io/v1/boards/fervoenergy/jobs")]:
    try:
        for j in req(api).get("jobs", []):
            add(empresa=emp, puesto=j.get("title", ""), ubicacion=(j.get("location") or {}).get("name", ""),
                publicada_texto=j.get("updated_at", "")[:10], req_id=str(j.get("id", "")), url=j.get("absolute_url", ""), fuente="Greenhouse")
    except Exception as e:
        avisos.append(f"Greenhouse {emp}: {e}")

# Breezy (DUG)
try:
    for j in req("https://dug.breezy.hr/json"):
        loc = j.get("location") or {}
        add(empresa="DUG", puesto=j.get("name", ""), ubicacion=loc.get("name", "") if isinstance(loc, dict) else str(loc),
            publicada_texto=str(j.get("published_date", ""))[:10], req_id=str(j.get("id", "")), url=j.get("url", ""), fuente="Breezy")
except Exception as e:
    avisos.append(f"Breezy DUG: {e}")

# JobSpy (LinkedIn, Indeed, Glassdoor, Google)
try:
    from jobspy import scrape_jobs
    BUSQUEDAS = ["geophysicist", "seismic processing geophysicist", "seismic imaging", "petrophysicist", "geoscientist machine learning",
                 "graduate geophysicist", "geofísico", "geocientista", "quantitative interpretation geophysicist", "geothermal geoscientist"]
    PAISES = [("USA", "Houston, TX"), ("UK", "United Kingdom"), ("Mexico", "Mexico"), ("Brazil", "Brazil"), ("Canada", "Canada"),
              ("Norway", "Norway"), ("France", "France"), ("Netherlands", "Netherlands"), ("Saudi Arabia", "Saudi Arabia"),
              ("United Arab Emirates", "United Arab Emirates"), ("Malaysia", "Malaysia"), ("Australia", "Australia"), ("India", "India"),
              ("Indonesia", "Indonesia"), ("Germany", "Germany"), ("Colombia", "Colombia"), ("Qatar", "Qatar"), ("Singapore", "Singapore")]
    for termino in BUSQUEDAS:
        for pais, lugar in PAISES:
            try:
                df = scrape_jobs(site_name=["indeed", "linkedin", "glassdoor"], search_term=termino,
                                 location=lugar, country_indeed=pais, results_wanted=15, hours_old=96, description_format="markdown", verbose=0)
            except Exception as e:
                avisos.append(f"JobSpy {termino}/{pais}: {str(e)[:150]}"); continue
            for _, r in df.iterrows():
                g = lambda c: "" if c not in r or str(r[c]) in ("nan", "None", "NaT") else str(r[c])
                add(empresa=g("company"), puesto=g("title"), ubicacion=g("location"), publicada_texto=g("date_posted"), req_id=g("id"),
                    url=g("job_url_direct") or g("job_url"), fuente=f"JobSpy {g('site')}", descripcion=g("description"),
                    nivel_texto=g("job_level"), remoto=g("is_remote"))
            time.sleep(2)
except ImportError:
    avisos.append("JobSpy no está instalado: solo portales de empresas")

vistos, unicos = set(), []
for f in filas:
    k = (f["empresa"].lower(), f["puesto"].lower(), f["ubicacion"].lower())
    if k in vistos or f["url"] in vistos: continue
    vistos.update({k, f["url"]}); unicos.append(f)
json.dump({"generado": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "avisos": avisos, "rows": unicos}, open(OUT, "w"), ensure_ascii=False)
print(f"{len(unicos)} vacantes relevantes; {len(avisos)} avisos -> {OUT}")
for a in avisos[:15]: print("  aviso:", a)
