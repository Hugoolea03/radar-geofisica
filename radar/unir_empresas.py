"""Une la semilla con los resultados de verificación de portales y escribe data/empresas.json.
Uso: python3 unir_empresas.py semilla.json lote1.json [lote2.json ...]"""
import json, sys, os
semilla = {e["nombre"]: e for e in json.load(open(sys.argv[1]))}
salida = "data/empresas.json"
actual = {e["nombre"]: e for e in json.load(open(salida))} if os.path.exists(salida) else {}
CAMPOS = ["web", "empleo_url", "ats", "ats_param", "verificado", "vacantes_api", "nota"]
def url(u):
    u = (u or "").strip()
    return u if not u or u.startswith("http") else "https://" + u
for f in sys.argv[2:]:
    for r in json.load(open(f)):
        base = actual.get(r["nombre"]) or semilla.get(r["nombre"]) or {}
        e = {k: base.get(k, "") for k in ("nombre", "categoria", "especialidades", "sede")}
        e["nombre"] = r["nombre"]
        for k in ("categoria", "especialidades", "sede"):
            e[k] = e.get(k) or r.get(k, "")
        for k in CAMPOS:
            e[k] = r.get(k, "" if k not in ("verificado",) else False)
        e["web"], e["empleo_url"] = url(e["web"]), url(e["empleo_url"])
        e["ats"] = e["ats"] or "desconocido"
        e["ats_param"] = e["ats_param"] or {}
        actual[e["nombre"]] = e
for n, s in semilla.items():
    actual.setdefault(n, dict(s, web="", empleo_url="", ats="desconocido", ats_param={}, verificado=False, vacantes_api=None, nota="Sin verificar"))
out = sorted(actual.values(), key=lambda e: (e["categoria"], e["nombre"].lower()))
json.dump(out, open(salida, "w"), ensure_ascii=False, indent=1)
print(len(out), "empresas;", sum(1 for e in out if e["verificado"]), "con portal verificado")
