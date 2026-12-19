# Deploy and recover the gateway

## Disposable integration environment

Run `bash deploy/drill.sh` from a Linux checkout with Docker Compose, OpenSSL, curl and Python 3. The workflow runs this on every push and pull request. It creates random credentials, an isolated Compose project, PostgreSQL 16, Redis 7 and two instances of the same API image. Only the loopback API ports 18001 and 18002 are published. No paid model or managed cloud resource is contacted.

The first instance initializes the database before the second starts. The probe authenticates to one, reads its trace through the other, rejects cross-tenant access, exercises shared RPM and TPM and races two requests for one daily reservation. It then stops Redis, requires both instances to return 503 for admission and readiness, and waits for recovery. Cleanup removes the temporary project and volumes. The portal's single-process SQLite demo remains separate.

## Operational boundaries

* /health checks the process. /ready checks SQL and Redis. A provider outage may still produce 503 while both are healthy. Probe a tagged synthetic request independently.
* REDIS_URL activates server-clock sliding windows. Lua performs the limit check and token reservation together. Each request has a random ID. Adjustments use the same ID and key expiry bounds stale entries. Redis data loss resets the window. Use a dedicated no-eviction instance with appropriate persistence.
* PostgreSQL uses a unique tenant/day row, an insert on conflict and a row lock for each change. A SQL rejection releases the Redis reservation. There is no distributed transaction. A crash can leave an over-reservation. Reconcile before relaxing a budget.
* API keys map to distinct tenant names. STRATA_STAGE=staging rejects the demo key, short keys, missing stores and enabled fault injection. Generate at least 32 random bytes per credential. Inject the key map as a secret. Rotate the whole map by rolling out a task revision.
* Breakers, shadow tasks, cache entries and live configuration are process-local. Policy changes persist to SQL and load at startup. Restart all replicas after a policy change. Disable shadowing when comparing outcomes or setting latency objectives. Redis and SQL operations are synchronous and require latency testing for the chosen network.
* The fixture verifies the service path, never GPU capacity. For hosted models restrict request sizes, authentication, TLS, ingress and egress at the service boundary. No customer traffic was used.

## Optional AWS deployment

[CloudFormation](../deploy/aws.yml) defines a private ECS Fargate API service, two tasks, CloudWatch logs, a five-server-error alarm over five minutes, and automatic deployment rollback. It deliberately reuses existing private networking and managed dependencies. Running it incurs AWS charges. CI validates the template without creating a stack.

1. Use a staging AWS account with a cluster, private subnets, an internal HTTPS load balancer and an IP target group on port 8000 with /ready as the health check. Allow only that load balancer into the service. Give the task execution role access to the image, log group and three secret ARNs. Configure private service endpoints or appropriate egress.
2. Provision PostgreSQL and Redis separately. Use TLS, private DNS and least-privilege credentials. Store the full `postgresql+psycopg://` URL, `rediss://` URL and TENANTS JSON as separate Secrets Manager values. Run `alembic -c backend/alembic.ini upgrade head` against the fresh database once before deploying. Supply a private HTTPS Ollama endpoint with the configured model tags.
3. Build `docker build -f backend/Dockerfile -t strata-api .` and publish to your approved registry. Pass an immutable digest and the remaining template parameters via a reviewed CloudFormation change set. A confirmed SNS subscription is required for notifications.
4. On the first deployment check /ready, a tenant-authenticated chat, a trace read and CloudWatch logs. Exercise the alarm with synthetic staging failures. Treat latency budgets and backend capacity as release-specific acceptance criteria.
5. ECS rolls back failed rolling deployments to the previous completed revision. For a semantic regression, redeploy the last known-good image digest using the previous stack parameters. Check readiness, tenant isolation and the smoke prompt again. Do not reverse a database migration without a compatible recovery plan. First deployments have no prior revision.

[AWS rolling deployment configuration](https://docs.aws.amazon.com/AWSCloudFormation/latest/TemplateReference/aws-properties-ecs-service-deploymentcircuitbreaker.html) · [Task secrets](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/secrets-envvar-secrets-manager.html)

