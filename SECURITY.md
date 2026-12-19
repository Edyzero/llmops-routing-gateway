# Operating boundaries

For multi-process staging, see the [deployment controls and remaining gaps](docs/deployment.md).

Use synthetic prompts on loopback. Before granting access, replace the public demo key via TENANTS and restrict the listener. The demo admin can change tenant policy and, if enabled, inject faults into shared upstreams. Do not publish the Vite server. Provide TLS, request-size limits and authentication at a trusted edge. Keep the model server private.

```json
{"replace-with-a-random-secret":{"name":"support","admin":false,"injection":"BLOCK","quota":{"rpm":60,"tpm":50000,"daily_tokens":1000000,"daily_usd":5}}}
```

Each key must map to a unique name. Use a secret manager and restart to rotate. LOG_ONLY allows flagged input through. Never rely on pattern scans as a complete prompt-injection defense. PII coverage is limited to supported patterns and Luhn-valid cards. Redaction maps stay local to the request and are never restored into model output. Prompts may still contain confidential text. Protect trace files and shadow outputs, and set retention outside this demo. Do not send customer information to an optional cloud candidate without approval.

Only use trusted response schemas. Validation excludes remote references and pattern keywords but has no general CPU isolation. Generated Python and SQL are interpreted using limited grammars, without running arbitrary programs. Credentials, local DBs, dependency caches and runtime logs are excluded from version control. Key-like examples and payment numbers in the benchmark are synthetic.

Report problems privately to the maintainer through GitHub's private vulnerability reporting feature when available. Include a minimal synthetic reproduction and affected commit. Avoid public issues containing keys, raw traces or personal data.
