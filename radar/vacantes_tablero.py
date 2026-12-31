"""Une las vacantes recolectadas con la corrida anterior y las clasifica con reglas (solo biblioteca estándar).

Uso: python3 radar/vacantes_tablero.py [carpeta=data/vacantes]
Lee:     portales.json, jobspy-*.json (o jobspy.json), ../empresas.json y tablero.json (corrida anterior).
Escribe: tablero.json (vacantes), empresas_tablero.json y corridas.json.
No guarda el texto de los anuncios: solo lo usa para detectar si mencionan patrocinio de visa.
"""
import datetime as dt
import glob
import hashlib
import json
import os
import re
import sys

DIAS_BORRAR = 45
CORRIDAS_CIERRE = 3

# ---------- reglas ----------
FAMILIAS = [
    ("Procesamiento e imagen", r"process|imaging|velocity model|\bfwi\b|depth imag|seismic data|demultiple|migration"),
    ("Interpretación y QI", r"interpret|\bqi\b|quantitative|reservoir charac|\bavo\b|rock physics|prospect|seismic analyst"),
    ("Petrofísica y registros", r"petrophys|wireline|logging|well log|\bmwd\b|\blwd\b|formation eval|mud ?log|log analyst"),
    ("Adquisición y campo", r"acquisition|field (geo|engineer|tech|special)|survey|crew|observer|navigat|\bqc\b|offshore|vessel|node"),
    ("Datos, ML y software", r"data scien|machine learning|\bml\b|\bai\b|artificial intel|software|developer|geodata|digital|programmer|gis\b"),
    ("Minería y exploración mineral", r"mining|\bmine\b|\bore\b|mineral|resource geolog|grade control|exploration geolog|drill(ing)? geolog|minería|mina\b"),
    ("Hidrogeología, geotecnia y ambiental", r"hydrogeo|groundwater|geotech|environmental|engineering geolog|contaminat|remediat|hidrogeól|geotécn|ambiental"),
    ("Geotermia, CCS y transición", r"geotherm|\bccs\b|carbon (capture|storage)|\bco2\b|hydrogen|storage geolog"),
    ("Sismología y monitoreo", r"seismolog|microseism|monitoring|earthquake|seismic hazard|induced seism"),
    ("Investigación y docencia", r"research scien|postdoc|professor|lecturer|phd|doctoral|faculty|investigador"),
]
GEOFISICA = re.compile(r"geophys|seismi|petrophys|wireline|logging|\bmwd\b|\blwd\b|gravity|magnetic|electromag|\bgpr\b|ground penetrating|"
                       r"\bdas\b|fib(er|re) optic|velocity|imaging|geofís|sísmic|petrofís", re.I)
GEOLOGIA = re.compile(r"geolog|hydrogeo|geotech|mining|\bmine\b|\bore\b|mineral|stratigraph|sedimentolog|structural|geólog|hidrogeól|geotécn|minería", re.I)
ENTRADA = re.compile(r"intern(ship)?\b|trainee|graduate|\bgrad\b|entry|junior|\bjr\.?\b|early career|new grad|apprentice|becari|practicante|"
                     r"recién egresad|egresado|estagi|\b(i|1)\b\s*$|level (i|1)\b|assistant geo", re.I)
SENIOR = re.compile(r"senior|\bsr\.?\b|lead\b|principal|chief|head of|manager|director|staff\b|expert|advisor|\b(iii|iv|v|3|4)\b\s*$|level (iii|iv|3|4)", re.I)
# Solo se guardan las vacantes cuyo TÍTULO es de geología o geofísica (los portales traen todos los puestos de la empresa).
PUESTO_GEO = re.compile(r"geophys|seismi|petrophys|geoscien|geolog|geólog|geofís|geocien|sísmic|petrofís|wireline|well ?log|mud ?log|"
                        r"logging (engineer|geolog|specialist|analyst|field)|geotherm|magnetotell|gravity|gravim|electromag|\bgpr\b|"
                        r"interpret|velocity model|depth imag|seismic imag|\bfwi\b|carbon storage|co2 storage|\bccs\b|earth scien|"
                        r"fib(er|re) optic sens|microseism|explorationist|exploration (geo|manager|lead|advisor|specialist)|hydrogeo|groundwater|"
                        r"geotech|grade control|sedimentolog|stratigraph|hidrogeól|geotécn|geoquím|geochem|mineralog|petrolog|paleontolog|"
                        r"biostrat|core analys|subsurface|geomodel|geostatist|reservoir (geo|model|charact)|seismolog|volcanolog|exploración", re.I)
PATROCINA = re.compile(r"visa sponsorship (is |will be )?(available|provided|offered)|will sponsor|sponsorship (is )?available|we (can|will) sponsor|"
                       r"relocation and visa|visa support", re.I)
RESTRINGE = re.compile(r"no (visa )?sponsorship|not (be )?(able|eligible) to sponsor|without (the need for )?(visa )?sponsorship|unable to sponsor|"
                       r"must (be|hold) (a |an )?(u\.?s\.? |us |british |canadian |australian )?citizen|citizens only|nationals only|security clearance|"
                       r"(must|need to) have (the )?(full )?right to work|authori[sz]ed to work in the (us|united states|uk) without", re.I)

PAISES = {
    "Norteamérica": {"United States": ["united states", "usa", "u.s.", "estados unidos"], "Canada": ["canada", "canadá"]},
    "Latinoamérica": {"Mexico": ["mexico", "méxico", "cdmx", "villahermosa", "monterrey", "tabasco", "campeche", "veracruz"],
                      "Brazil": ["brazil", "brasil", "rio de janeiro", "são paulo", "macaé"], "Colombia": ["colombia", "bogotá", "bogota"],
                      "Chile": ["chile", "santiago", "antofagasta"], "Peru": ["peru", "perú", "lima"], "Argentina": ["argentina", "buenos aires", "neuquén"],
                      "Ecuador": ["ecuador"], "Venezuela": ["venezuela"], "Trinidad and Tobago": ["trinidad"], "Guyana": ["guyana"], "Suriname": ["suriname"], "Bolivia": ["bolivia"]},
    "Europa": {"United Kingdom": ["united kingdom", "uk", "england", "scotland", "aberdeen", "london", "crawley", "wales"], "Norway": ["norway", "noruega", "stavanger", "oslo", "bergen"],
               "France": ["france", "francia", "paris", "massy", "pau"], "Netherlands": ["netherlands", "países bajos", "the hague", "amsterdam", "delft"],
               "Germany": ["germany", "alemania"], "Spain": ["spain", "españa", "madrid"], "Italy": ["italy", "italia"], "Denmark": ["denmark"],
               "Ireland": ["ireland"], "Poland": ["poland"], "Sweden": ["sweden"], "Finland": ["finland"], "Portugal": ["portugal"], "Switzerland": ["switzerland"],
               "Austria": ["austria"], "Belgium": ["belgium"], "Romania": ["romania"], "Bulgaria": ["bulgaria"], "Greece": ["greece"], "Azerbaijan": ["azerbaijan", "baku"], "Turkey": ["turkey", "türkiye"], "Kazakhstan": ["kazakhstan"]},
    "Medio Oriente y África": {"Saudi Arabia": ["saudi", "dhahran", "riyadh", "khobar", "dammam", "jeddah"], "United Arab Emirates": ["united arab emirates", "uae", "abu dhabi", "dubai"],
                               "Qatar": ["qatar", "doha"], "Kuwait": ["kuwait"], "Oman": ["oman", "muscat"], "Bahrain": ["bahrain"], "Iraq": ["iraq"],
                               "Egypt": ["egypt", "cairo"], "Algeria": ["algeria"], "Libya": ["libya", "tripoli"], "Nigeria": ["nigeria", "lagos"], "Angola": ["angola", "luanda"],
                               "South Africa": ["south africa", "johannesburg", "cape town"], "Ghana": ["ghana"], "Namibia": ["namibia"], "Mozambique": ["mozambique"],
                               "Morocco": ["morocco"], "Kenya": ["kenya"], "Tanzania": ["tanzania"], "Zambia": ["zambia"], "Botswana": ["botswana"], "Israel": ["israel"],
                               "Syria": ["syria"], "Yemen": ["yemen"], "Cyprus": ["cyprus"], "Rwanda": ["rwanda"], "Congo": ["congo"], "Ivory Coast": ["cote d'ivoire", "côte d'ivoire", "ivory coast"],
                               "Senegal": ["senegal"], "Mauritania": ["mauritania"], "Gabon": ["gabon"], "Equatorial Guinea": ["equatorial guinea"], "Iran": ["iran"], "Jordan": ["jordan"]},
    "Asia-Pacífico": {"Australia": ["australia", "perth", "brisbane", "sydney", "melbourne", "adelaide", "western australia", "queensland", "qld"],
                      "New Zealand": ["new zealand"], "Malaysia": ["malaysia", "kuala lumpur"], "Indonesia": ["indonesia", "jakarta"], "India": ["india", "mumbai", "bangalore", "bengaluru", "dehradun", "pune", "hyderabad"],
                      "Singapore": ["singapore"], "China": ["china", "beijing", "shanghai"], "Japan": ["japan"], "South Korea": ["korea"], "Thailand": ["thailand"],
                      "Vietnam": ["vietnam"], "Philippines": ["philippines"], "Brunei": ["brunei"], "Papua New Guinea": ["papua"], "Pakistan": ["pakistan"], "Mongolia": ["mongolia"]},
}
NOMBRES_EEUU = {"alabama", "alaska", "arizona", "arkansas", "california", "colorado", "connecticut", "delaware", "florida", "georgia", "hawaii", "idaho",
                "illinois", "indiana", "iowa", "kansas", "kentucky", "louisiana", "maine", "maryland", "massachusetts", "michigan", "minnesota", "mississippi",
                "missouri", "montana", "nebraska", "nevada", "new hampshire", "new jersey", "new mexico", "new york", "north carolina", "north dakota", "ohio",
                "oklahoma", "oregon", "pennsylvania", "rhode island", "south carolina", "south dakota", "tennessee", "texas", "utah", "vermont", "virginia",
                "washington", "west virginia", "wisconsin", "wyoming"}
NOMBRES_CANADA = {"alberta", "british columbia", "manitoba", "new brunswick", "newfoundland and labrador", "nova scotia", "ontario", "quebec", "québec",
                  "saskatchewan", "yukon", "northwest territories", "nunavut", "prince edward island"}
ESTADOS_EEUU = {"AL", "AK", "AZ", "AR", "CA", "CO", "CT", "DE", "FL", "GA", "HI", "ID", "IL", "IN", "IA", "KS", "KY", "LA", "ME", "MD", "MA", "MI", "MN", "MS", "MO",
                "MT", "NE", "NV", "NH", "NJ", "NM", "NY", "NC", "ND", "OH", "OK", "OR", "PA", "RI", "SC", "SD", "TN", "TX", "UT", "VT", "VA", "WA", "WV", "WI", "WY", "DC"}
PROVINCIAS_CANADA = {"AB", "BC", "MB", "NB", "NL", "NS", "ON", "PE", "QC", "SK", "YT", "NT", "NU"}
ISO2 = {"US": "United States", "CA": "Canada", "MX": "Mexico", "BR": "Brazil", "CO": "Colombia", "CL": "Chile", "PE": "Peru", "AR": "Argentina", "GB": "United Kingdom",
        "UK": "United Kingdom", "NO": "Norway", "FR": "France", "NL": "Netherlands", "DE": "Germany", "ES": "Spain", "IT": "Italy", "SA": "Saudi Arabia", "AE": "United Arab Emirates",
        "QA": "Qatar", "KW": "Kuwait", "OM": "Oman", "EG": "Egypt", "NG": "Nigeria", "ZA": "South Africa", "AU": "Australia", "NZ": "New Zealand", "MY": "Malaysia",
        "ID": "Indonesia", "IN": "India", "SG": "Singapore", "CN": "China", "BN": "Brunei", "DK": "Denmark", "IE": "Ireland", "KZ": "Kazakhstan"}
REGION_DE = {pais: region for region, ps in PAISES.items() for pais in ps}


def pais_de(ubicacion):
    """Devuelve el país (en inglés) de un texto de ubicación, o '' si no se reconoce."""
    u = " " + str(ubicacion or "").lower().strip() + " "
    if not u.strip():
        return ""
    partes = [p.strip() for p in re.split(r"[,;/|]", str(ubicacion)) if p.strip()]
    if partes:
        ult = partes[-1].upper()
        if ult in ESTADOS_EEUU and len(partes) == 2:  # "Denver, CO" (formato de EE. UU.)
            return "United States"
        if ult in ISO2 and len(partes) > 1:
            return ISO2[ult]
        if ult in ESTADOS_EEUU and len(partes) > 1:
            return "United States"
        if ult in PROVINCIAS_CANADA and len(partes) > 1:
            return "Canada"
        if len(partes) > 1 and ult.lower() in NOMBRES_EEUU and "tbilisi" not in u:
            return "United States"
        if len(partes) > 1 and ult.lower() in NOMBRES_CANADA:
            return "Canada"
    for region, ps in PAISES.items():
        for pais, claves in ps.items():
            for c in claves:
                if re.search(r"(?<![a-zà-ÿ])" + re.escape(c) + r"(?![a-zà-ÿ])", u):
                    return pais
    if re.search(r"\b(houston|denver|dallas|midland|oklahoma city|anchorage|reno|tucson|salt lake|new orleans)\b", u):
        return "United States"
    if re.search(r"\b(calgary|vancouver|toronto|edmonton|halifax)\b", u):
        return "Canada"
    return ""


def familia_de(puesto):
    for nombre, patron in FAMILIAS:
        if re.search(patron, puesto or "", re.I):
            return nombre
    return "Otro"


def disciplina_de(puesto, categoria=""):
    t = f"{puesto} {categoria}"
    g, l = bool(GEOFISICA.search(t)), bool(GEOLOGIA.search(t))
    if g and not l:
        return "Geofísica"
    if l and not g:
        return "Geología"
    return "Geociencias"


def nivel_de(puesto, nivel_texto=""):
    t = f"{puesto} {nivel_texto}"
    if ENTRADA.search(t) and not re.search(r"senior|lead|principal|manager", t, re.I):
        return "Entrada"
    if SENIOR.search(t):
        return "Senior"
    if re.search(r"\b(ii|2)\b\s*$|mid|experienced|intermediate", t, re.I):
        return "Intermedio"
    return "Sin indicar"


def visa_de(descripcion):
    d = descripcion or ""
    if RESTRINGE.search(d):
        return "Restringe"
    if PATROCINA.search(d):
        return "Patrocina"
    return "No dice"


def fecha_publicada(texto, hoy):
    """'2026-12-28', 'Posted 3 Days Ago', 'Posted Today', 'Wed, 24 Dec 2026 …' -> ISO o ''."""
    t = str(texto or "").strip()
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})", t)
    if m:
        return m.group(0)
    tl = t.lower()
    if "today" in tl or "just posted" in tl or "hoy" in tl:
        return hoy.isoformat()
    if "yesterday" in tl:
        return (hoy - dt.timedelta(days=1)).isoformat()
    m = re.search(r"(\d+)\+?\s*(day|días|dia)", tl)
    if m:
        return (hoy - dt.timedelta(days=int(m.group(1)))).isoformat()
    m = re.search(r"(\d{1,2}) (jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)\w* (\d{4})", tl)
    if m:
        mes = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"].index(m.group(2)) + 1
        return f"{m.group(3)}-{mes:02d}-{int(m.group(1)):02d}"
    return ""


def clave(f):
    """Identificador estable: URL normalizada, o empresa+puesto+ubicación."""
    url = re.sub(r"[?#].*$", "", str(f.get("url") or "").strip().lower()).rstrip("/")
    base = url or f"{f.get('empresa', '')}|{f.get('puesto', '')}|{f.get('ubicacion', '')}".lower()
    return hashlib.sha1(base.encode()).hexdigest()[:16]


def fila(j, hoy):
    """Una vacante cruda del recolector -> fila clasificada (sin texto del anuncio)."""
    pais = pais_de(j.get("ubicacion", ""))
    return dict(
        id=clave(j), empresa=(j.get("empresa") or "").strip(), categoria=j.get("categoria", ""), puesto=(j.get("puesto") or "").strip(),
        ubicacion=(j.get("ubicacion") or "").strip(), pais=pais, region=REGION_DE.get(pais, "Sin región"),
        disciplina=disciplina_de(j.get("puesto", ""), j.get("categoria", "")), familia=familia_de(j.get("puesto", "")),
        nivel=nivel_de(j.get("puesto", ""), j.get("nivel_texto", "")), visa=visa_de(j.get("descripcion", "")),
        remoto="Sí" if str(j.get("remoto", "")).lower() in ("true", "1", "yes") else "",
        fuente=j.get("fuente", ""), url=j.get("url", ""), publicada=fecha_publicada(j.get("publicada_texto", ""), hoy))


def es_portal(f):
    return str(f.get("fuente", "")).startswith("Portal")


def fusionar(previas, nuevas, portales_ok, hoy):
    """Une la corrida anterior con la actual y decide abiertas y cerradas."""
    hoy_s = hoy.isoformat()
    por_id = {f["id"]: dict(f) for f in previas}
    vistas = set()
    for n in nuevas:
        vistas.add(n["id"])
        vieja = por_id.get(n["id"])
        if vieja:
            n["primera_vez"] = vieja.get("primera_vez") or hoy_s
            if not n["publicada"]:
                n["publicada"] = vieja.get("publicada", "")
            if n["visa"] == "No dice" and vieja.get("visa") in ("Patrocina", "Restringe"):
                n["visa"] = vieja["visa"]
        else:
            n["primera_vez"] = hoy_s
        n.update(ultima_vez=hoy_s, corridas_sin_ver=0, estado="Abierta", cerrada_desde="")
        por_id[n["id"]] = n
    for f in por_id.values():
        if f["id"] in vistas:
            continue
        f["corridas_sin_ver"] = int(f.get("corridas_sin_ver", 0)) + 1
        if f.get("estado") == "Abierta":
            if (es_portal(f) and f.get("empresa") in portales_ok) or f["corridas_sin_ver"] >= CORRIDAS_CIERRE:
                f.update(estado="Cerrada", cerrada_desde=hoy_s)
    limite = (hoy - dt.timedelta(days=DIAS_BORRAR)).isoformat()
    filas = [f for f in por_id.values() if not (f.get("estado") == "Cerrada" and f.get("cerrada_desde", "") and f["cerrada_desde"] < limite)]
    return sorted(filas, key=lambda f: (f["estado"] != "Abierta", f.get("publicada") or f.get("primera_vez") or ""), reverse=False)


def leer(ruta, defecto):
    try:
        return json.load(open(ruta, encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return defecto


def correr(carpeta="data/vacantes", hoy=None):
    hoy = hoy or dt.date.today()
    crudas, portales, avisos, generados = [], [], [], []
    for ruta in sorted(glob.glob(os.path.join(carpeta, "portales.json")) + glob.glob(os.path.join(carpeta, "jobspy*.json"))):
        d = leer(ruta, {})
        crudas += d.get("rows", []); portales += d.get("portales", []); avisos += d.get("avisos", [])
        if d.get("generado"):
            generados.append(f"{os.path.basename(ruta)} {d['generado'][:16]}")
    portales_ok = {p["empresa"] for p in portales if p.get("ok")}
    nuevas, vistos = [], set()
    for j in crudas:
        f = fila(j, hoy)
        if f["id"] in vistos or not f["puesto"] or not PUESTO_GEO.search(f["puesto"]):
            continue
        vistos.add(f["id"]); nuevas.append(f)
    previas = [f for f in leer(os.path.join(carpeta, "tablero.json"), {}).get("rows", []) if PUESTO_GEO.search(f.get("puesto", ""))]
    filas = fusionar(previas, nuevas, portales_ok, hoy)
    ahora = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    json.dump({"generado": ahora, "rows": filas}, open(os.path.join(carpeta, "tablero.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    # Empresas: base del perfil con el estado de su portal y sus vacantes abiertas.
    empresas = leer(os.path.join(carpeta, "..", "empresas.json"), [])
    estado_portal = {p["empresa"]: p for p in portales}
    abiertas = {}
    for f in filas:
        if f["estado"] == "Abierta":
            abiertas[f["empresa"]] = abiertas.get(f["empresa"], 0) + 1
    emp = []
    for e in empresas:
        p = estado_portal.get(e.get("nombre"))
        emp.append(dict(empresa=e.get("nombre", ""), categoria=e.get("categoria", ""), sede=e.get("sede", ""), especialidades=e.get("especialidades", ""),
                        empleo_url=e.get("empleo_url", ""), web=e.get("web", ""), portal=("Leído" if p and p.get("ok") else "Falló" if p else "Sin lector"),
                        abiertas=abiertas.get(e.get("nombre"), 0)))
    json.dump({"rows": emp}, open(os.path.join(carpeta, "empresas_tablero.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    corridas = leer(os.path.join(carpeta, "corridas.json"), {}).get("rows", [])
    nuevas_hoy = sum(1 for f in filas if f.get("primera_vez") == hoy.isoformat())
    corridas.insert(0, dict(fecha=ahora, abiertas=sum(1 for f in filas if f["estado"] == "Abierta"), nuevas=nuevas_hoy,
                            cerradas_hoy=sum(1 for f in filas if f.get("cerrada_desde") == hoy.isoformat()),
                            portales=f"{len(portales_ok)} de {len(portales)} leídos", recoleccion="; ".join(generados) or "Sin archivos",
                            avisos=len(avisos)))
    json.dump({"rows": corridas[:300]}, open(os.path.join(carpeta, "corridas.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps(corridas[0], ensure_ascii=False))
    return filas


if __name__ == "__main__":
    correr(sys.argv[1] if len(sys.argv) > 1 else "data/vacantes")
