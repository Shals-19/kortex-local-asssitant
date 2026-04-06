"""
Project Template Engine for KORTEX.

Provides built-in templates for common project types (website, fastapi, react, etc.)
and an LLM-powered custom scaffolding fallback.
"""

import os
import json
import logging
from pathlib import Path
from datetime import datetime
from typing import Optional, Dict, List

logger = logging.getLogger(__name__)

# ════════════════════════════════════════════════════════════════════════════════
# TEMPLATE DEFINITIONS
# ════════════════════════════════════════════════════════════════════════════════

TEMPLATES: Dict[str, Dict[str, str]] = {}

# ── HTML / Website ──────────────────────────────────────────────────────────────

TEMPLATES["html"] = {
    "index.html": """\
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{name}</title>
    <link rel="stylesheet" href="style.css">
</head>
<body>
    <header>
        <nav>
            <div class="logo">{name}</div>
            <ul>
                <li><a href="#home">Home</a></li>
                <li><a href="#about">About</a></li>
                <li><a href="#contact">Contact</a></li>
            </ul>
        </nav>
    </header>

    <main>
        <section id="home" class="hero">
            <h1>Welcome to {name}</h1>
            <p>Your awesome project starts here.</p>
            <button id="cta-button">Get Started</button>
        </section>

        <section id="about" class="about">
            <h2>About</h2>
            <p>This project was created with Kortex.</p>
        </section>

        <section id="contact" class="contact">
            <h2>Contact</h2>
            <form id="contact-form">
                <input type="text" placeholder="Name" required>
                <input type="email" placeholder="Email" required>
                <textarea placeholder="Message" required></textarea>
                <button type="submit">Send</button>
            </form>
        </section>
    </main>

    <footer>
        <p>&copy; {year} {name}. All rights reserved.</p>
    </footer>

    <script src="script.js"></script>
</body>
</html>
""",
    "style.css": """\
/* ── Reset & Base ─────────────────────────────────────────────────────── */
*, *::before, *::after {{
    margin: 0;
    padding: 0;
    box-sizing: border-box;
}}

:root {{
    --primary: #6c5ce7;
    --primary-light: #a29bfe;
    --bg: #0f0f1a;
    --surface: #1a1a2e;
    --text: #e1e1e6;
    --text-muted: #888;
    --accent: #00cec9;
    --radius: 12px;
}}

body {{
    font-family: 'Segoe UI', system-ui, -apple-system, sans-serif;
    background: var(--bg);
    color: var(--text);
    line-height: 1.6;
    min-height: 100vh;
}}

/* ── Navigation ───────────────────────────────────────────────────────── */
nav {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding: 1rem 2rem;
    background: var(--surface);
    backdrop-filter: blur(10px);
    position: sticky;
    top: 0;
    z-index: 100;
    border-bottom: 1px solid rgba(255, 255, 255, 0.05);
}}

.logo {{
    font-size: 1.5rem;
    font-weight: 700;
    background: linear-gradient(135deg, var(--primary), var(--accent));
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
}}

nav ul {{
    list-style: none;
    display: flex;
    gap: 2rem;
}}

nav a {{
    text-decoration: none;
    color: var(--text-muted);
    transition: color 0.3s ease;
}}

nav a:hover {{
    color: var(--accent);
}}

/* ── Hero ─────────────────────────────────────────────────────────────── */
.hero {{
    text-align: center;
    padding: 6rem 2rem;
    background: linear-gradient(180deg, var(--surface) 0%, var(--bg) 100%);
}}

.hero h1 {{
    font-size: 3rem;
    margin-bottom: 1rem;
    background: linear-gradient(135deg, var(--primary-light), var(--accent));
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
}}

.hero p {{
    font-size: 1.2rem;
    color: var(--text-muted);
    margin-bottom: 2rem;
}}

button, input[type="submit"] {{
    background: linear-gradient(135deg, var(--primary), var(--accent));
    color: white;
    border: none;
    padding: 0.8rem 2rem;
    border-radius: var(--radius);
    font-size: 1rem;
    cursor: pointer;
    transition: transform 0.2s ease, box-shadow 0.2s ease;
}}

button:hover {{
    transform: translateY(-2px);
    box-shadow: 0 8px 25px rgba(108, 92, 231, 0.3);
}}

/* ── Sections ─────────────────────────────────────────────────────────── */
.about, .contact {{
    padding: 4rem 2rem;
    max-width: 800px;
    margin: 0 auto;
}}

.about h2, .contact h2 {{
    font-size: 2rem;
    margin-bottom: 1rem;
    color: var(--primary-light);
}}

/* ── Form ─────────────────────────────────────────────────────────────── */
form {{
    display: flex;
    flex-direction: column;
    gap: 1rem;
}}

input, textarea {{
    background: var(--surface);
    border: 1px solid rgba(255, 255, 255, 0.1);
    padding: 0.8rem 1rem;
    border-radius: var(--radius);
    color: var(--text);
    font-size: 1rem;
    transition: border-color 0.3s ease;
}}

input:focus, textarea:focus {{
    outline: none;
    border-color: var(--primary);
}}

textarea {{
    min-height: 120px;
    resize: vertical;
}}

/* ── Footer ───────────────────────────────────────────────────────────── */
footer {{
    text-align: center;
    padding: 2rem;
    color: var(--text-muted);
    border-top: 1px solid rgba(255, 255, 255, 0.05);
    margin-top: 4rem;
}}

/* ── Responsive ───────────────────────────────────────────────────────── */
@media (max-width: 768px) {{
    .hero h1 {{ font-size: 2rem; }}
    nav {{ flex-direction: column; gap: 1rem; }}
    nav ul {{ gap: 1rem; }}
}}
""",
    "script.js": """\
// {name} - JavaScript
// Created with Kortex

document.addEventListener('DOMContentLoaded', () => {{
    // ── Smooth scrolling ─────────────────────────────────────────────────
    document.querySelectorAll('a[href^="#"]').forEach(anchor => {{
        anchor.addEventListener('click', function (e) {{
            e.preventDefault();
            const target = document.querySelector(this.getAttribute('href'));
            if (target) {{
                target.scrollIntoView({{ behavior: 'smooth' }});
            }}
        }});
    }});

    // ── CTA button ───────────────────────────────────────────────────────
    const ctaButton = document.getElementById('cta-button');
    if (ctaButton) {{
        ctaButton.addEventListener('click', () => {{
            document.getElementById('about')?.scrollIntoView({{ behavior: 'smooth' }});
        }});
    }}

    // ── Contact form ─────────────────────────────────────────────────────
    const form = document.getElementById('contact-form');
    if (form) {{
        form.addEventListener('submit', (e) => {{
            e.preventDefault();
            alert('Thank you for your message!');
            form.reset();
        }});
    }}

    // ── Scroll animations ────────────────────────────────────────────────
    const observer = new IntersectionObserver((entries) => {{
        entries.forEach(entry => {{
            if (entry.isIntersecting) {{
                entry.target.style.opacity = '1';
                entry.target.style.transform = 'translateY(0)';
            }}
        }});
    }}, {{ threshold: 0.1 }});

    document.querySelectorAll('section').forEach(section => {{
        section.style.opacity = '0';
        section.style.transform = 'translateY(30px)';
        section.style.transition = 'opacity 0.6s ease, transform 0.6s ease';
        observer.observe(section);
    }});

    console.log('{name} loaded successfully!');
}});
""",
}

# Aliases
TEMPLATES["website"] = TEMPLATES["html"]
TEMPLATES["web"] = TEMPLATES["html"]
TEMPLATES["html-css-js"] = TEMPLATES["html"]
TEMPLATES["static"] = TEMPLATES["html"]


# ── FastAPI ─────────────────────────────────────────────────────────────────────

TEMPLATES["fastapi"] = {
    "main.py": """\
\"\"\"
{name} — FastAPI Application
Created with Kortex.
\"\"\"

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(
    title="{name}",
    description="API created with Kortex",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
async def root():
    return {{"message": "Welcome to {name}", "status": "running"}}


@app.get("/health")
async def health():
    return {{"status": "healthy"}}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=True)
""",
    "requirements.txt": """\
fastapi>=0.109.0
uvicorn[standard]>=0.27.0
pydantic>=2.5.0
python-dotenv>=1.0.0
""",
}

TEMPLATES["python-api"] = TEMPLATES["fastapi"]


# ── React ───────────────────────────────────────────────────────────────────────

TEMPLATES["react"] = {
    "package.json": """\
{{
  "name": "{name_slug}",
  "version": "0.1.0",
  "private": true,
  "scripts": {{
    "dev": "vite",
    "build": "vite build",
    "preview": "vite preview"
  }},
  "dependencies": {{
    "react": "^18.2.0",
    "react-dom": "^18.2.0"
  }},
  "devDependencies": {{
    "@vitejs/plugin-react": "^4.2.0",
    "vite": "^5.0.0"
  }}
}}
""",
    "index.html": """\
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{name}</title>
</head>
<body>
    <div id="root"></div>
    <script type="module" src="/src/main.jsx"></script>
</body>
</html>
""",
    "src/main.jsx": """\
import React from 'react'
import ReactDOM from 'react-dom/client'
import App from './App'
import './index.css'

ReactDOM.createRoot(document.getElementById('root')).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>,
)
""",
    "src/App.jsx": """\
import React from 'react'

function App() {{
  return (
    <div className="app">
      <header>
        <h1>{name}</h1>
        <p>Created with Kortex</p>
      </header>
    </div>
  )
}}

export default App
""",
    "src/index.css": """\
:root {{
  --primary: #6c5ce7;
  --bg: #0f0f1a;
  --text: #e1e1e6;
}}

* {{ margin: 0; padding: 0; box-sizing: border-box; }}

body {{
  font-family: system-ui, -apple-system, sans-serif;
  background: var(--bg);
  color: var(--text);
  min-height: 100vh;
  display: flex;
  justify-content: center;
  align-items: center;
}}

.app {{
  text-align: center;
}}

h1 {{
  font-size: 3rem;
  background: linear-gradient(135deg, #6c5ce7, #00cec9);
  -webkit-background-clip: text;
  -webkit-text-fill-color: transparent;
}}
""",
    "vite.config.js": """\
import {{ defineConfig }} from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({{
  plugins: [react()],
  server: {{ port: 3000 }},
}})
""",
}


# ── Node / Express ──────────────────────────────────────────────────────────────

TEMPLATES["node"] = {
    "index.js": """\
/**
 * {name} — Express Server
 * Created with Kortex.
 */

const express = require('express');
const app = express();
const PORT = process.env.PORT || 3000;

app.use(express.json());
app.use(express.static('public'));

app.get('/', (req, res) => {{
    res.json({{ message: 'Welcome to {name}', status: 'running' }});
}});

app.get('/health', (req, res) => {{
    res.json({{ status: 'healthy' }});
}});

app.listen(PORT, () => {{
    console.log(`{name} running on http://localhost:${{PORT}}`);
}});
""",
    "package.json": """\
{{
  "name": "{name_slug}",
  "version": "0.1.0",
  "description": "{name} - Created with Kortex",
  "main": "index.js",
  "scripts": {{
    "start": "node index.js",
    "dev": "node --watch index.js"
  }},
  "dependencies": {{
    "express": "^4.18.2"
  }}
}}
""",
}

TEMPLATES["express"] = TEMPLATES["node"]


# ── Python (basic) ──────────────────────────────────────────────────────────────

TEMPLATES["python"] = {
    "main.py": """\
\"\"\"
{name} — Python Application
Created with Kortex.
\"\"\"

import sys
import os


def main():
    \"\"\"Entry point for {name}.\"\"\"
    print(f"Hello from {name}!")
    print(f"Python {{sys.version}}")
    print(f"Working directory: {{os.getcwd()}}")


if __name__ == "__main__":
    main()
""",
    "requirements.txt": """\
# {name} dependencies
# Add your project dependencies here
""",
}


# ── Flask ───────────────────────────────────────────────────────────────────────

TEMPLATES["flask"] = {
    "app.py": """\
\"\"\"
{name} — Flask Application
Created with Kortex.
\"\"\"

from flask import Flask, render_template, jsonify

app = Flask(__name__)


@app.route('/')
def index():
    return render_template('index.html', title='{name}')


@app.route('/api/health')
def health():
    return jsonify({{"status": "healthy"}})


if __name__ == '__main__':
    app.run(debug=True, port=5000)
""",
    "requirements.txt": """\
Flask>=3.0.0
python-dotenv>=1.0.0
""",
    "templates/index.html": """\
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{{{{ title }}}}</title>
    <link rel="stylesheet" href="{{{{ url_for('static', filename='style.css') }}}}">
</head>
<body>
    <div class="container">
        <h1>{{{{ title }}}}</h1>
        <p>Welcome to your Flask application!</p>
    </div>
</body>
</html>
""",
    "static/style.css": """\
* {{ margin: 0; padding: 0; box-sizing: border-box; }}

body {{
    font-family: system-ui, -apple-system, sans-serif;
    background: #0f0f1a;
    color: #e1e1e6;
    min-height: 100vh;
    display: flex;
    justify-content: center;
    align-items: center;
}}

.container {{
    text-align: center;
    padding: 2rem;
}}

h1 {{
    font-size: 3rem;
    background: linear-gradient(135deg, #6c5ce7, #00cec9);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    margin-bottom: 1rem;
}}
""",
}


# ── Django ──────────────────────────────────────────────────────────────────────

TEMPLATES["django"] = {
    "manage.py": """\
#!/usr/bin/env python
\"\"\"Django management script for {name}.\"\"\"
import os
import sys

def main():
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', '{name_slug}.settings')
    try:
        from django.core.management import execute_from_command_line
    except ImportError as exc:
        raise ImportError(
            "Couldn't import Django. Are you sure it's installed?"
        ) from exc
    execute_from_command_line(sys.argv)

if __name__ == '__main__':
    main()
""",
    "requirements.txt": """\
Django>=5.0
python-dotenv>=1.0.0
""",
}


# ════════════════════════════════════════════════════════════════════════════════
# STACK DETECTION
# ════════════════════════════════════════════════════════════════════════════════

# Maps keywords in user input to template keys
STACK_KEYWORDS = {
    # HTML/Website
    "html": "html",
    "css": "html",
    "website": "html",
    "web page": "html",
    "webpage": "html",
    "landing page": "html",
    "static site": "html",
    "html css js": "html",
    "html css javascript": "html",
    "html, css, js": "html",
    "frontend": "html",
    # FastAPI
    "fastapi": "fastapi",
    "fast api": "fastapi",
    "python api": "fastapi",
    "python backend": "fastapi",
    # React
    "react": "react",
    "reactjs": "react",
    "react.js": "react",
    "vite react": "react",
    # Node / Express
    "node": "node",
    "nodejs": "node",
    "node.js": "node",
    "express": "node",
    "expressjs": "node",
    "express.js": "node",
    # Flask
    "flask": "flask",
    # Django
    "django": "django",
    # Python
    "python": "python",
    "python project": "python",
    "python script": "python",
    "py": "python",
}


def detect_stack(text: str) -> Optional[str]:
    """Detect project stack/template from natural language text.

    Args:
        text: User's message or command text

    Returns:
        Template key (e.g. 'html', 'fastapi') or None
    """
    text_lower = text.lower()

    # Try multi-word matches first (more specific)
    sorted_keywords = sorted(STACK_KEYWORDS.keys(), key=len, reverse=True)
    for keyword in sorted_keywords:
        if keyword in text_lower:
            return STACK_KEYWORDS[keyword]

    return None


def get_available_templates() -> List[str]:
    """Return list of unique template names (no aliases)."""
    seen = set()
    unique = []
    for key, template in TEMPLATES.items():
        template_id = id(template)
        if template_id not in seen:
            seen.add(template_id)
            unique.append(key)
    return unique


# ════════════════════════════════════════════════════════════════════════════════
# SCAFFOLDING
# ════════════════════════════════════════════════════════════════════════════════

def scaffold_project(
    target_dir: str,
    template_key: str,
    project_name: str,
    extra_vars: Optional[Dict[str, str]] = None,
) -> Dict[str, bool]:
    """Scaffold a project from a template at the target directory.

    Args:
        target_dir: Absolute path to the project directory (created if missing)
        template_key: Key into TEMPLATES dict (e.g. 'html', 'fastapi')
        project_name: Human-readable project name
        extra_vars: Additional template variables

    Returns:
        Dict mapping relative file path → True if created, False if already existed
    """
    template = TEMPLATES.get(template_key)
    if not template:
        logger.warning(f"Unknown template '{template_key}', falling back to 'python'")
        template = TEMPLATES["python"]

    # Prepare template variables
    name_slug = project_name.lower().replace(" ", "-").replace("_", "-")
    variables = {
        "name": project_name,
        "name_slug": name_slug,
        "year": str(datetime.now().year),
    }
    if extra_vars:
        variables.update(extra_vars)

    target_path = Path(target_dir)
    target_path.mkdir(parents=True, exist_ok=True)

    results = {}

    for relative_path, content_template in template.items():
        file_path = target_path / relative_path

        # Create parent directories
        file_path.parent.mkdir(parents=True, exist_ok=True)

        if file_path.exists():
            results[relative_path] = False
            continue

        try:
            rendered = content_template.format(**variables)
            file_path.write_text(rendered, encoding="utf-8")
            results[relative_path] = True
            logger.info(f"Created: {file_path}")
        except KeyError as e:
            # If a template variable is missing, write raw content
            logger.warning(f"Template variable missing for {relative_path}: {e}")
            file_path.write_text(content_template, encoding="utf-8")
            results[relative_path] = True

    # Always create .kortex.json
    kortex_cfg = target_path / ".kortex.json"
    if not kortex_cfg.exists():
        kortex_cfg.write_text(
            json.dumps(
                {
                    "name": project_name,
                    "stack": template_key,
                    "created_at": datetime.now().isoformat(),
                    "version": "0.1.0",
                },
                indent=2,
            ),
            encoding="utf-8",
        )
        results[".kortex.json"] = True

    # Always create README.md
    readme = target_path / "README.md"
    if not readme.exists():
        readme.write_text(
            f"# {project_name}\n\n"
            f"A **{template_key}** project created with [Kortex](https://github.com/kortex).\n\n"
            f"## Getting Started\n\n"
            f"See the project files for details.\n",
            encoding="utf-8",
        )
        results["README.md"] = True

    logger.info(
        f"Scaffolded '{project_name}' ({template_key}) at {target_path} — "
        f"{sum(1 for v in results.values() if v)} files created"
    )

    return results
