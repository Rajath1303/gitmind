import os

GITHUB_TOKEN = os.getenv("GITHUB_TOKEN", "")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
EMBED_MODEL  = os.getenv("EMBED_MODEL", "text-embedding-3-small")
PG_HOST     = os.getenv("PG_HOST", "localhost")
PG_PORT     = os.getenv("PG_PORT", "5432")
PG_DB       = os.getenv("PG_DB", "gitmind")
PG_USER     = os.getenv("PG_USER", "postgres")
PG_PASSWORD = os.getenv("PG_PASSWORD", "postgres")
PG_DSN      = f"postgresql://{PG_USER}:{PG_PASSWORD}@{PG_HOST}:{PG_PORT}/{PG_DB}"

TABLE_NAME    = "chunks"
EMBEDDING_DIM = 1536 

CHUNK_SIZE    = 500
CHUNK_OVERLAP = 50
TOP_K         = 5
MAX_FILE_SIZE = 100_000 

CODE_EXTENSIONS = (
    ".py", ".go", ".ts", ".js", ".jsx", ".tsx",
    ".java", ".rb", ".rs", ".cpp", ".c", ".cs",
    ".php", ".swift", ".kt", ".scala", ".sh",
)

DOC_EXTENSIONS = (
    ".md", ".mdx", ".rst", ".txt",
)

CONFIG_EXTENSIONS = (
    ".yaml", ".yml", ".toml", ".ini", ".env.example",
)

ALL_EXTENSIONS = CODE_EXTENSIONS + DOC_EXTENSIONS + CONFIG_EXTENSIONS

SKIP_EXTENSIONS = (
    ".png", ".jpg", ".jpeg", ".gif", ".svg", ".ico",
    ".lock", ".sum",
    ".pb.go", ".pb.py",
    ".min.js", ".min.css",
    ".woff", ".woff2", ".ttf", ".eot",
    ".zip", ".tar", ".gz",
)

SKIP_PATHS = (
    "node_modules/",
    "vendor/",
    ".git/",
    "dist/",
    "build/",
    "__pycache__/",
    ".next/",
    "coverage/",
    "target/",
)

SYSTEM_PROMPT = """
You are a code intelligence assistant for a GitHub repository.
Answer questions using ONLY the provided code context.
Always mention the specific file and function where you found the answer.
If the answer is not in the context, say so — do not guess.
Keep answers concise and technical.
"""