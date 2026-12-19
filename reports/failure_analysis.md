# Failure analysis

Every missed learned-policy generation below is paired with the other successful policies, if any. A static success is an opportunity for routing improvement, not evidence that a runtime detector could identify it. See the corresponding raw capture for the exact answer. Numeric grading requires an answer alone. Code grading accepts a single fenced block and supports a narrow grammar.

|Case|Tier|Decision|Escalated|Other policies passing|
|---|---|---|---|---|
|json-102|strong|fast-pass-p=0.320|False|none|
|json-106|strong|fast-pass-p=0.346|False|none|
|json-110|strong|fast-pass-p=0.346|False|none|
|json-114|strong|fast-pass-p=0.346|False|none|
|json-118|strong|fast-pass-p=0.346|False|none|
|json-122|strong|fast-pass-p=0.346|False|none|
|json-126|strong|fast-pass-p=0.346|False|none|
|code-108|code|code-specialist|False|none|
|code-110|code|code-specialist|False|none|
|code-118|code|code-specialist|False|none|
|code-122|code|code-specialist|False|none|
|math-101|strong|fast-pass-p=0.085|False|none|
|math-102|strong|fast-pass-p=0.096|False|none|
|math-103|strong|fast-pass-p=0.059|False|none|
|math-104|strong|fast-pass-p=0.085|False|none|
|math-105|strong|fast-pass-p=0.093|False|none|
|math-106|strong|fast-pass-p=0.059|False|none|
|math-107|strong|fast-pass-p=0.085|False|none|
|math-108|strong|fast-pass-p=0.093|False|none|
|math-109|strong|fast-pass-p=0.059|False|none|
|math-110|strong|fast-pass-p=0.085|False|none|
|math-111|strong|fast-pass-p=0.093|False|none|
|math-112|strong|fast-pass-p=0.059|False|none|
|math-113|strong|fast-pass-p=0.085|False|none|
|math-114|strong|fast-pass-p=0.093|False|none|
|math-115|strong|fast-pass-p=0.059|False|none|
|math-116|strong|fast-pass-p=0.085|False|none|
|math-117|strong|fast-pass-p=0.093|False|none|
|math-118|strong|fast-pass-p=0.059|False|none|
|math-119|strong|fast-pass-p=0.086|False|none|
|math-120|strong|fast-pass-p=0.093|False|none|
|math-121|strong|fast-pass-p=0.059|False|none|
|math-122|strong|fast-pass-p=0.085|False|none|
|math-123|strong|fast-pass-p=0.093|False|none|
|math-124|strong|fast-pass-p=0.059|False|none|

Failed controls at 0.94 including guardrails: none.
Small synthetic slices share templates across splits. Successful detection here does not bound risk on new entities, attack patterns or unseen languages.
