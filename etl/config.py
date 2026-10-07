"""Settings shared by the ETL, the benchmarks and the MCP server.

Each one can be overridden from the environment, so no engine address, tenant or model is fixed
in code. The public data sources' own URLs are not settings: they are the documented sources,
named in etl/download_data.py and etl/public.py.

  SAMYAMA_URL         engine HTTP API                         default http://localhost:8080
  SAMYAMA_GRAPH       tenant                                  default marketstructure
  OLLAMA_URL          Ollama, as seen from this machine       default http://localhost:11434
  ENGINE_OLLAMA_URL   Ollama, as seen from inside the engine  default http://host.docker.internal:11434
  EMBED_MODEL         embedding model                         default all-minilm
  EMBED_DIMS          its vector size                         default 384
"""
import os

ENGINE_URL = os.environ.get("SAMYAMA_URL", "http://localhost:8080")
GRAPH = os.environ.get("SAMYAMA_GRAPH", "marketstructure")
OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://localhost:11434")
ENGINE_OLLAMA_URL = os.environ.get("ENGINE_OLLAMA_URL", "http://host.docker.internal:11434")
EMBED_MODEL = os.environ.get("EMBED_MODEL", "all-minilm")
EMBED_DIMS = int(os.environ.get("EMBED_DIMS", "384"))
