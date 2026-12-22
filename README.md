# Blog Writing Agent

A Streamlit application that turns a topic into a structured technical blog post. It uses LangGraph to route the request, optionally research current information, create an outline, write sections in parallel, and decide whether the article needs technical diagrams or other images.

> **Security notice:** Never commit `.env` or API keys. The local `.env` currently contains provider credentials; rotate those credentials before publishing this repository, then store replacement values only in your local environment or GitHub Actions secrets.

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-app-FF4B4B?logo=streamlit&logoColor=white)
![LangGraph](https://img.shields.io/badge/LangGraph-workflow-1C3C3C)
![License](https://img.shields.io/badge/license-not%20specified-lightgrey)

## What It Does

- Accepts a topic and an as-of date in the Streamlit sidebar.
- Classifies the topic as `closed_book`, `hybrid`, or `open_book`.
- Uses Tavily search for topics that need current information.
- Creates a typed article plan with audience, tone, constraints, sections, bullets, word targets, citations, code, and tags.
- Fans out section-writing tasks through LangGraph and merges them deterministically.
- Decides whether up to three useful technical images or diagrams are needed.
- Generates images with Gemini when configured and stores them under `images/`.
- Saves generated Markdown files in the project directory.
- Previews existing Markdown files and supports Markdown, image, and ZIP downloads.
- Displays plan, evidence, image, and execution-log tabs while the graph runs.

## Workflow

```mermaid
flowchart LR
    A[Topic + as-of date] --> B[Router]
    B -->|closed_book| D[Orchestrator]
    B -->|hybrid or open_book| C[Tavily research]
    C --> D
    D --> E{Fan out sections}
    E --> F1[Worker 1]
    E --> F2[Worker 2]
    E --> F3[Worker ...]
    F1 --> G[Merge in task order]
    F2 --> G
    F3 --> G
    G --> H[Image planning]
    H --> I[Gemini image generation]
    I --> J[Markdown + images + ZIP]
```

### LangGraph state flow

```mermaid
sequenceDiagram
    participant UI as Streamlit UI
    participant G as LangGraph
    participant L as Groq LLM
    participant T as Tavily
    participant IM as Gemini
    UI->>G: topic, mode defaults, as_of
    G->>L: route and classify
    opt research required
        G->>T: scoped search queries
        T-->>G: evidence URLs and snippets
    end
    G->>L: create structured Plan
    par one worker per planned task
        G->>L: write section
    end
    G->>L: choose image placeholders and prompts
    opt images planned
        G->>IM: generate image bytes
    end
    G-->>UI: final Markdown, evidence, plan, logs
```

## Project Files

| File | Purpose |
| --- | --- |
| `blog_agent_frontend.py` | Streamlit interface, progress tracker, Markdown preview, downloads, and past-blog library. |
| `blog_agent_backend.py` | LangGraph workflow, Pydantic schemas, Groq generation, Tavily research, and Gemini image generation. |
| `2_blog_agent_tavily.ipynb` | Notebook version of the research-enabled agent. |
| `blog_agent.ipynb` | Earlier notebook prototype for planning and section generation. |
| `understanding-self-attention-in-deep-learning.md` | Example generated/edited Markdown article. |
| `keys_test_code.py` | Small interactive Groq connectivity test. |
| `.env.example` | Safe environment-variable template for local setup. |

Generated files are written beside the application:

```text
<project root>/
├── <generated-blog-slug>.md
└── images/
    └── <generated-image>.png
```

## Requirements

- Python 3.10 or newer
- A Groq API key
- A Tavily API key for research-enabled topics
- A Google Gemini API key for generated images
- Internet access for provider APIs and Google Fonts used by the UI

## Installation

Create and activate a virtual environment:

### Windows PowerShell

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

### macOS/Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
```

Install the dependencies:

```bash
python -m pip install --upgrade pip
python -m pip install streamlit python-dotenv pydantic pandas \
  langgraph langchain-core langchain-groq langchain-community tavily-python google-genai
```

On Windows PowerShell, the multiline command can be entered as one line if the backslash continuation syntax is inconvenient.

## Configuration

Copy the template and fill it with your own keys:

```powershell
Copy-Item .env.example .env
```

`.env` must use these names:

```dotenv
GROQ_API_KEY=your_groq_key
TAVILY_API_KEY=your_tavily_key
GOOGLE_API_KEY=your_google_gemini_key
```

`GROQ_API_KEY` is required. `TAVILY_API_KEY` is needed when the router selects research. `GOOGLE_API_KEY` is needed when the image planner requests generated images. If image generation fails, the application keeps the article usable and inserts an explanatory fallback block.

The backend currently configures Groq model `qwen/qwen3.6-27b` and Gemini model `gemini-2.5-flash-image`. Provider access and model availability can change independently of this repository.

## Run The App

From the project root:

```bash
streamlit run blog_agent_frontend.py
```

Open the local URL printed by Streamlit, enter a topic, choose an as-of date, and select **Generate Blog**. The UI reports the active mode, evidence count, section progress, and planned image count.

## Using The Generated Output

- **Plan:** inspect the structured outline and section requirements.
- **Evidence:** review sources returned by Tavily.
- **Markdown Preview:** read the article and download Markdown or a Markdown-plus-images ZIP bundle.
- **Images:** inspect generated files and download the image ZIP.
- **Logs:** inspect streamed graph events and errors.

Generated Markdown files are automatically discoverable in the sidebar's **Past blogs** section on the next app refresh.

## Research Modes

| Mode | Behavior | Typical use |
| --- | --- | --- |
| `closed_book` | No web search; uses evergreen model knowledge. | Fundamentals and stable concepts. |
| `hybrid` | Searches for current examples and cites supplied evidence. | Tools, models, releases, and current implementation guidance. |
| `open_book` | Searches and applies a recency filter, defaulting to seven days. | News roundups and volatile topics. |

For `open_book` topics, the backend keeps only evidence with a parseable date inside the configured recency window. Missing dates are excluded from the final evidence set.

## Image Behavior

The image planner can request a maximum of three images. It inserts placeholders such as `[[IMAGE_1]]`, generates files under `images/`, and replaces each placeholder with Markdown image syntax and a caption. Existing image files are reused. If no images are requested, the article is still saved normally.

For reproducible GitHub documentation, commit only images you intentionally want to publish. Generated images may contain provider-specific output and should be reviewed before distribution.

## Running The Notebooks

Open either notebook in VS Code or Jupyter after installing the dependencies and selecting the project virtual environment. The Tavily notebook contains the newer research, recency, and image-generation flow; `blog_agent.ipynb` is the earlier prototype.

## Troubleshooting

- **Missing API key:** verify `.env` is in the project root and the variable is named exactly as shown above.
- **No evidence:** the topic may have been classified as `closed_book`, Tavily may have returned no results, or `TAVILY_API_KEY` may be unavailable.
- **Image generation error:** verify `GOOGLE_API_KEY`, Google model access, quota, and the installed `google-genai` version. The final Markdown remains usable when image generation fails.
- **Import error:** activate the same virtual environment where the dependencies were installed, then rerun the installation command.
- **Slow generation or rate limits:** section workers make multiple LLM calls, so provider latency and quotas affect total runtime.

## Security And Publishing Checklist

- Rotate the credentials that have been used in the local `.env` before pushing.
- Confirm `.env` is ignored by Git.
- Search the staged files for `GROQ_API_KEY`, `TAVILY_API_KEY`, `GOOGLE_API_KEY`, `gsk_`, `tvly-`, and `AIza`.
- Commit `.env.example`, never `.env`.
- Review generated articles and images for private, copyrighted, or unsupported material.
- Add a license before publishing if you want others to reuse the code.

## Publish To GitHub

After rotating the exposed local credentials and confirming the secret scan is clean:

```bash
git init
git add README.md .gitignore .env.example *.py *.ipynb understanding-self-attention-in-deep-learning.md
git status
git commit -m "Add blog writing agent"
git branch -M main
git remote add origin https://github.com/<your-username>/<your-repository>.git
git push -u origin main
```

Review the output of `git status` before the first commit. `.env` and generated `images/` output are intentionally ignored.

## License

No license has been specified yet. Add a license file before presenting this project as open source.
