"""Black-box tests through two separately deployed API processes."""

import json
import os
import sys
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor

ports = [18001, 18002]
keys = {config["name"]: key for key, config in json.loads(os.environ["TENANTS"]).items()}
chat = "/v1/chat/completions"
state = "/api/v1/state"


def call(index, tenant="rpm", url=chat):
    body = None
    if url == chat:
        body = json.dumps(
            {
                "max_tokens": 512,
                "model": "static_fast",
                "messages": [{"role": "user", "content": "What is 15% of 200?"}],
            }
        ).encode()
    req = urllib.request.Request(
        f"http://127.0.0.1:{ports[index]}{url}",
        data=body,
        headers={
            "Content-Type": "application/json",
            "X-API-Key": keys.get(tenant, "strata-local"),
            "X-Cache-Bypass": "true",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, json.load(r), r.headers
    except urllib.error.HTTPError as error:
        return error.code, None, error.headers


def check():
    assert call(0, "invalid")[0] == 401
    status, reply, headers = call(0)
    assert status == 200 and reply["choices"][0]["message"]["content"] == "30"
    trace = "/api/v1/traces/" + headers["X-Gateway-Trace-Id"]
    assert call(1, url=trace)[1]["spans"]
    assert call(1, "budget", trace)[0] == 404
    assert call(1)[0] == 429
    assert call(1, "tokens")[0] == 429
    # A single call fits. After reconciling actual input and output, another
    # full reservation cannot fit in the remaining tenant balance.
    with ThreadPoolExecutor(2) as pool:
        results = list(pool.map(lambda i: call(i, "budget")[0], (0, 1)))
    assert sorted(results) == [200, 402], results
    a = call(0, "budget", state)[1]["quota"]
    b = call(1, "budget", state)[1]["quota"]
    assert a == b and 0 < a["used_tokens"] <= a["daily_tokens"]
    print("PASS: cross-process quota, persisted trace and isolation")


if __name__ == "__main__":
    if "--outage" in sys.argv:
        for i in range(2):
            assert call(i, url="/ready")[0] == 503
            assert call(i, "budget")[0] == 503
        print("PASS: admission and readiness fail closed during Redis outage")
    else:
        check()
