# Cómo entregar (checklist) — vence vie 11 dic, 9:00 p. m.

## 1. Probar en tu PC (2 min)

```powershell
cd brujula-academica
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python -m brujula demo
python -m unittest -v
```

## 2. Subir a GitHub (repo público)

1. En https://github.com/new crea un repo **público** llamado `brujula-academica`
   (sin README, sin .gitignore: ya vienen incluidos).
2. En la carpeta del proyecto:

```powershell
git init
git add .
git commit -m "Brújula Académica: study-path advisor on Relate"
git branch -M main
git remote add origin https://github.com/TU_USUARIO/brujula-academica.git
git push -u origin main
```

3. **Topic obligatorio:** en la página del repo, engranaje ⚙ junto a "About" →
   *Topics* → escribe `relate` (también puedes añadir `neo4j`, `graph-database`,
   `cypher`, `mcp`, `hackathon`). Guarda.
4. Comprueba que se subió la carpeta `graph/brujula/` completa (incluidos
   `.relate.lock` y `wal/`).
5. En el README cambia `<this-repo-url>` por la URL real de tu repo.

## 3. Video (1–2 min)

Sigue [docs/GUION_VIDEO.md](docs/GUION_VIDEO.md). Súbelo a YouTube (No listado).

## 4. Devpost

En https://relate.devpost.com → *Join / Enter a submission*:
- Nombre: **Brújula Académica**
- Tagline: *A study-path advisor that turns your curriculum into a Relate graph, for students and AI agents.*
- Enlace al repo de GitHub y al video.
- Descripción: puedes copiar las secciones del README ("How we use Relate, and why").
- Tecnologías: Relate, Python, Cypher, MCP.
