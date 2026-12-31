import datetime as dt, json, os, sys, tempfile, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "radar"))
import vacantes_tablero as V

HOY = dt.date(2026, 12, 31)

class Pruebas(unittest.TestCase):
    def test_pais_y_region(self):
        casos = {"Houston, TX, US": "United States", "Houston, TX": "United States", "Calgary, AB": "Canada", "Villahermosa, Tabasco, México": "Mexico",
                 "Perth, WA, Australia": "Australia", "Seattle, WA": "United States", "Crawley, England, United Kingdom": "United Kingdom",
                 "Climax, CO": "United States", "Lima, Peru": "Peru", "Dhahran": "Saudi Arabia", "": "", "Remote": ""}
        for u, esperado in casos.items():
            self.assertEqual(V.pais_de(u), esperado, u)
        self.assertEqual(V.REGION_DE["Mexico"], "Latinoamérica")

    def test_nivel(self):
        self.assertEqual(V.nivel_de("Graduate Geophysicist"), "Entrada")
        self.assertEqual(V.nivel_de("Geologist I"), "Entrada")
        self.assertEqual(V.nivel_de("Senior Geophysicist"), "Senior")
        self.assertEqual(V.nivel_de("Lead Graduate Programme Manager"), "Senior")
        self.assertEqual(V.nivel_de("Geophysicist II"), "Intermedio")
        self.assertEqual(V.nivel_de("Geophysicist"), "Sin indicar")

    def test_disciplina_y_familia(self):
        self.assertEqual(V.disciplina_de("Seismic Processing Geophysicist"), "Geofísica")
        self.assertEqual(V.disciplina_de("Mining Geologist"), "Geología")
        self.assertEqual(V.disciplina_de("Geoscientist"), "Geociencias")
        self.assertEqual(V.familia_de("Seismic Imaging Analyst"), "Procesamiento e imagen")
        self.assertEqual(V.familia_de("Hydrogeologist"), "Hidrogeología, geotecnia y ambiental")
        self.assertEqual(V.familia_de("Resource Geologist"), "Minería y exploración mineral")
        self.assertEqual(V.familia_de("Field Engineer MWD"), "Petrofísica y registros")

    def test_visa(self):
        self.assertEqual(V.visa_de("Visa sponsorship is available for this role."), "Patrocina")
        self.assertEqual(V.visa_de("We are unable to sponsor visas."), "Restringe")
        self.assertEqual(V.visa_de("Must be a U.S. citizen."), "Restringe")
        self.assertEqual(V.visa_de(""), "No dice")

    def test_fecha(self):
        self.assertEqual(V.fecha_publicada("Posted 3 Days Ago", HOY), "2026-12-28")
        self.assertEqual(V.fecha_publicada("Posted 30+ Days Ago", HOY), "2026-12-01")
        self.assertEqual(V.fecha_publicada("Posted Today", HOY), "2026-12-31")
        self.assertEqual(V.fecha_publicada("Wed, 24 Dec 2026 10:00:00 GMT", HOY), "2026-12-24")
        self.assertEqual(V.fecha_publicada("2026-12-20T00:00", HOY), "2026-12-20")
        self.assertEqual(V.fecha_publicada("", HOY), "")

    def test_cierre_portal_y_jobspy(self):
        a = V.fila({"empresa": "Viridien", "puesto": "Geophysicist", "url": "https://x/1", "fuente": "Portal workday"}, HOY)
        b = V.fila({"empresa": "Otra", "puesto": "Geologist", "url": "https://y/2", "fuente": "JobSpy indeed"}, HOY)
        r1 = V.fusionar([], [a, b], {"Viridien"}, HOY - dt.timedelta(days=4))
        self.assertTrue(all(f["estado"] == "Abierta" for f in r1))
        r2 = V.fusionar(r1, [], {"Viridien"}, HOY - dt.timedelta(days=2))
        est = {f["empresa"]: f["estado"] for f in r2}
        self.assertEqual(est, {"Viridien": "Cerrada", "Otra": "Abierta"})
        r3 = V.fusionar(V.fusionar(r2, [], set(), HOY), [], set(), HOY)
        self.assertEqual({f["empresa"]: f["estado"] for f in r3}["Otra"], "Cerrada")
        viejo = V.fusionar(r3, [], set(), HOY + dt.timedelta(days=50))
        self.assertEqual(viejo, [])

    def test_reaparece_y_conserva_primera_vez(self):
        a = V.fila({"empresa": "E", "puesto": "Geophysicist", "url": "https://x/1?utm=3", "fuente": "JobSpy linkedin"}, HOY)
        r = V.fusionar([dict(a, primera_vez="2026-12-01", estado="Cerrada", cerrada_desde="2026-12-20")],
                       [V.fila({"empresa": "E", "puesto": "Geophysicist", "url": "https://x/1", "fuente": "JobSpy linkedin"}, HOY)], set(), HOY)
        self.assertEqual((r[0]["estado"], r[0]["primera_vez"], r[0]["cerrada_desde"]), ("Abierta", "2026-12-01", ""))

    def test_correr_sin_texto_de_anuncio(self):
        with tempfile.TemporaryDirectory() as d:
            car = os.path.join(d, "vacantes"); os.makedirs(car)
            json.dump([{"nombre": "Viridien", "categoria": "Procesamiento"}], open(os.path.join(d, "empresas.json"), "w"))
            json.dump({"generado": "2026-12-31T01:00:00+00:00", "portales": [{"empresa": "Viridien", "ok": True}], "avisos": [],
                       "rows": [{"empresa": "Viridien", "puesto": "Graduate Geophysicist", "ubicacion": "Crawley, UK", "url": "https://v/1",
                                 "fuente": "Portal workday", "descripcion": "Visa sponsorship is available. SECRET TEXT"}]}, open(os.path.join(car, "portales.json"), "w"))
            filas = V.correr(car, HOY)
            self.assertEqual((filas[0]["nivel"], filas[0]["visa"], filas[0]["pais"]), ("Entrada", "Patrocina", "United Kingdom"))
            self.assertNotIn("SECRET", open(os.path.join(car, "tablero.json")).read())
            emp = json.load(open(os.path.join(car, "empresas_tablero.json")))["rows"][0]
            self.assertEqual((emp["portal"], emp["abiertas"]), ("Leído", 1))

    def test_solo_puestos_de_geociencias(self):
        for p in ["Geophysicist", "Senior Explorationist", "Environmental Geoscientist", "Hydrogeologist II", "Petrophysicist", "Geotechnical Engineer"]:
            self.assertTrue(V.PUESTO_GEO.search(p), p)
        for p in ["3rd Assistant Engineer Marine", "Heavy Duty Mechanic", "Product Owner", "Reservoir Engineer", "Assistant Driller"]:
            self.assertFalse(V.PUESTO_GEO.search(p), p)

    def test_estados_con_nombre_completo(self):
        self.assertEqual(V.pais_de("Deer Park, Texas"), "United States")
        self.assertEqual(V.pais_de("Mississauga, Ontario"), "Canada")
        self.assertEqual(V.pais_de("Bourgas, Bulgaria"), "Bulgaria")
        self.assertEqual(V.pais_de("Tbilisi, Georgia"), "")


if __name__ == "__main__":
    unittest.main()
