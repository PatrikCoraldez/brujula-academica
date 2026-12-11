# Guion del video (1 min 45 s aprox.)

Grábalo con la Grabadora de pantalla de Windows (`Win + Shift + R`, o la
herramienta Recortes → Grabar) o con OBS. Ten abiertos: una terminal en la
carpeta del proyecto con el venv activado, y `out/graph.html` en el navegador.
Puedes narrar en inglés (texto abajo) o en español.

| Tiempo | En pantalla | Qué decir |
|---|---|---|
| 0:00–0:12 | README en GitHub (título + imagen) | "Every semester students ask: what can I take now, how long until I reach the course I want, what do I need for my dream job? The answers are connections, so I built Brújula Académica on Relate, Neo4j's embedded graph database." |
| 0:12–0:25 | Terminal: `pip install -r requirements.txt` (ya instalado) y `python -m brujula build` | "Relate runs inside the app. One pip install, no server. The graph — courses, prerequisites, skills, job roles and students — is saved right in the repo as readable JSON." |
| 0:25–0:45 | `python -m brujula available Ana` y `python -m brujula plan Ana AI801` | "Ana can take these courses now, ranked by how much each one unlocks. And her fastest route to AI Agents is three terms — one Cypher query using variable-length paths." |
| 0:45–1:05 | `python -m brujula careers Ana` y `python -m brujula gap Ana "AI Agent Engineer"` | "Four hops — student, course, skill, role — tell her how close she is to each job, and the cheapest course to close each gap." |
| 1:05–1:25 | Navegador: `out/graph.html`, cambiar de estudiante, clic en AI801 | "The interactive map: green passed, amber available, and clicking a course traces its whole prerequisite tree." |
| 1:25–1:40 | Terminal: `python -m brujula mcp` (o un agente usando las herramientas) | "And for AI agents, an MCP server exposes the same graph as tools, so an agent plans your semester from real data, not guesses." |
| 1:40–1:45 | README | "Brújula Académica: connected data that tells you where to go next. Thanks!" |

Consejo: sube el video a YouTube como "No listado" y pega el enlace en Devpost.
