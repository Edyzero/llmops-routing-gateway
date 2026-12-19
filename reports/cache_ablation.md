# Cache calibration

Encoder: lexical. One seed per namespace. True hit rate among 12 paraphrases, false hits among 12 changed operands. Raw ignores numeric guards. A flat curve cannot establish an optimal threshold.

|Threshold|True hit rate|False hit rate|Raw false hit rate|
|---:|---:|---:|---:|
|0.85|100.00%|0.00%|0.00%|
|0.9|100.00%|0.00%|0.00%|
|0.93|100.00%|0.00%|0.00%|
|0.95|100.00%|0.00%|0.00%|
|0.97|100.00%|0.00%|0.00%|

## Optional MiniLM CPU validation

Run python evaluation/minilm.py to refresh minilm.json separately. These measurements do not enter the default lexical CI gate.
The dense encoder scores changed operands above every threshold tested. Matching numbers before reuse prevented these false hits. Precision on entity changes remains unknown.

|Threshold|True hit rate|False hit rate|Raw false hit rate|
|---:|---:|---:|---:|
|0.85|100.00%|0.00%|100.00%|
|0.9|16.67%|0.00%|100.00%|
|0.93|0.00%|0.00%|100.00%|
|0.94|0.00%|0.00%|100.00%|
|0.95|0.00%|0.00%|100.00%|
|0.97|0.00%|0.00%|100.00%|
