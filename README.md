# Radar de geofísica

Recolector de **vacantes de geología y geofísica** de todo el mundo, cada 2 días.

- `radar/jobs_fetch.py`: los portales de empleo de las empresas de `data/empresas.json` (Workday, Greenhouse, Lever, SmartRecruiters, Oracle, SuccessFactors RSS, Eightfold, BambooHR, ADP, UKG, Teamtailor, Personio, Breezy y otros) y [JobSpy](https://github.com/speedyapply/JobSpy) (LinkedIn, Indeed, Glassdoor) con términos de geofísica y de geología en 27 lugares.
- `radar/vacantes_tablero.py`: une cada corrida con la anterior y clasifica con reglas (disciplina, tipo de puesto, nivel, país, región y si el anuncio menciona patrocinio de visa). Marca como cerradas las que desaparecen de su portal o que JobSpy deja de ver en 3 corridas, y borra las cerradas a los 45 días. No guarda el texto de los anuncios.
- `data/vacantes/tablero.json`, `empresas_tablero.json` y `corridas.json`: lo que lee el dashboard.
- `.github/workflows/recolectar.yml`: cada 2 días a las 01:10 UTC.

Los papers se movieron a un repo privado. Los datos vienen de fuentes públicas; los anuncios pertenecen a sus autores.
