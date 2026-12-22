# Observed API traffic

PARTIALLY VERIFIED. Counts across local acceptance servers exclude preflight. HTTP success alone does not establish payload correctness.

|Method|Route|HTTP|Count|
|---|---|---|---:|
|GET|/api/v1/agents/status|200|12|
|GET|/api/v1/articles|200|17|
|GET|/api/v1/articles/{id}|200|12|
|GET|/api/v1/articles/{id}/export/docx|200|1|
|GET|/api/v1/articles/{id}/export/html|200|1|
|GET|/api/v1/articles/{id}/export/markdown|200|1|
|GET|/api/v1/articles/{id}/export/pdf|200|1|
|GET|/api/v1/articles/{id}/export/zip|200|1|
|GET|/api/v1/cloud/metrics|200|6|
|GET|/api/v1/dashboard|200|1|
|GET|/api/v1/images|200|3|
|GET|/api/v1/jobs/{id}|200|46|
|GET|/api/v1/jobs/{id}/events|200|3|
|GET|/api/v1/quality/{id}|200|2|
|GET|/api/v1/research/{id}|200|2|
|GET|/api/v1/system/health|200|3|
|PATCH|/api/v1/articles/{id}|200|1|
|POST|/api/v1/articles/generate|202|1|
|POST|/api/v1/auth/login|200|4|
|POST|/api/v1/auth/register|201|1|
|POST|/api/v1/benchmarks/run|200|5|
|POST|/api/v1/jobs/{id}/retry|200|1|
