# Brújula Académica 🧭 (español)

Asesor de matrícula que usa **Relate**, la base de datos de grafos embebida de
Neo4j. Responde a las preguntas de todo estudiante:

- ¿En qué cursos me puedo matricular ahora?
- ¿Cuántos ciclos me faltan para llevar *AI Agents and Knowledge Graphs*?
- ¿Qué me falta para ser Data Scientist y qué curso me conviene más?
- ¿Qué cursos son "cuello de botella"? ¿Qué compañero me puede ayudar?

Las respuestas están en las **relaciones**: curso → prerrequisito → habilidad →
puesto de trabajo. Cada pregunta es una consulta Cypher sobre el grafo.

## Cómo ejecutarlo

```bash
git clone <url-del-repo>
cd brujula-academica
python -m venv .venv
.venv\Scripts\activate            # en Mac/Linux: source .venv/bin/activate
pip install -r requirements.txt
python -m brujula demo            # recorrido completo
python -m unittest -v             # 7 pruebas sobre un grafo Relate real
```

Otros comandos: `available Ana`, `plan Ana AI801`, `why Ana AI801`,
`careers Ana`, `gap Ana "AI Agent Engineer"`, `bottlenecks`, `tutors Ana PRG401`,
`cypher "MATCH ..."`, `viz` (genera `out/graph.html`) y `mcp` (servidor para agentes de IA).

## Cómo y por qué usamos Relate

- **Embebido:** el grafo vive dentro de la app (`pip install relate-db`), sin
  servidor, sin cuenta, sin Docker. Quien clona el repo lo corre al instante.
- **El grafo está guardado en el repo:** `graph/brujula/graph.json` (formato
  JSON legible) para que los jueces lo inspeccionen.
- **Cypher completo:** rutas de longitud variable, subconsultas `EXISTS {}` y
  `CALL {}`, predicados de patrones.
- **Para agentes:** servidor MCP con herramientas como `plan_route` y
  `skill_gap`; las consultas libres se validan con `classify()` de Relate y
  solo se ejecutan si son de lectura.

La decisión de arquitectura (grafo embebido vs. base de datos en un servidor)
está en [docs/ADR-001-embedded-graph.md](docs/ADR-001-embedded-graph.md) y el
proceso en [docs/DEVLOG.md](docs/DEVLOG.md). Detalles completos en el
[README.md](README.md).
