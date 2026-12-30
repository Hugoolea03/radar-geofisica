# Radar de geofísica

Recolectores automáticos para dos tableros:

- **Papers de geofísica** (`data/papers/latest.json`): OpenAlex (subcampo Geophysics y búsquedas por palabra clave; cubre casi todas las revistas, EarthArXiv y ESS Open Archive) y arXiv `physics.geo-ph`. Últimos 3 días, con abstract.
- **Vacantes de geofísica y geociencias** (`data/vacantes/latest.json`): los portales de empleo de las empresas de `data/empresas.json` (Workday, Greenhouse, Lever, SmartRecruiters, Oracle, SuccessFactors RSS, Eightfold, BambooHR, ADP, UKG, Teamtailor, Personio, Breezy y otros) y [JobSpy](https://github.com/speedyapply/JobSpy) (LinkedIn, Indeed, Glassdoor) en 18 países.
- **Revistas** (`data/revistas.json`): catálogo de 273 revistas de geofísica (SJR Geophysics, Google Scholar Metrics, sociedades y OpenAlex). Todo lo que publican las de enfoque principal entra cada día.
- **Empresas** (`data/empresas.json`): base de empresas del perfil con su portal de empleo verificado. `radar/unir_empresas.py` la regenera.
- **Tareas** (`tareas/*.md`): instrucciones que siguen las tareas de Claude en la nube.

GitHub Actions corre `radar/*.py` a las 01:10 y 13:10 UTC y guarda los JSON aquí. Una tarea de Claude en la nube los lee, filtra, clasifica, resume en español y publica en los tableros.

Opcional: un secreto `OPENALEX_API_KEY` (gratis en openalex.org) da más cuota a OpenAlex.

Los datos vienen de fuentes públicas; los textos de vacantes y abstracts pertenecen a sus autores.
