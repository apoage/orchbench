Judge: z-ai/glm-5.4 · EN · scores in percent · all roles included

| model | n scenarios | plan (1-GED) | structural | component | call/reject acc | rejection F1 | FC decision F1 | FC overall | key F1 | value F1 | name F1 | errors (parse / invalid) | tokens in / out | est. cost | median latency |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| z-ai/glm-5.4 | 16 | 79.92 | 78.47 | 87.05 | 83.37 | 72.00 | 94.74 | 56.34 | 47.67 | 77.19 | 44.17 | 4 / 0 | 685455 / 106991 | $1.078438 | 2.15s |
| mistralai/mistral-large-4-0 | 16 | 83.42 | 82.07 | 87.06 | 92.28 | 86.96 | 97.60 | 78.99 | 81.16 | 74.14 | 81.67 | 2 / 0 | 739935 / 178353 | $0.871927 | 3.47s |

mistralai/mistral-large-4-0: 5 failed calls, 0 unmetered; check raw results.

README reference (published runs, not this sample): EN plan / call-reject / FC; bilingual average.

- claude-opus-4-7 (Bedrock): 83.42 / 80.38 / 88.38; 85.07
- gemini-3-pro-preview: 82.08 / 87.02 / 82.90; 84.12
- gemini-3-flash-preview: 83.59 / 85.77 / 82.88; 83.54
- GLM-4.7: 75.78 / 83.45 / 87.42; 83.17
- gemini-3.1-pro-preview: 84.06 / 87.71 / 75.36; 82.80
- gpt-5.4-2026-03-05: 76.52 / 72.74 / 81.77; 78.15
- gpt-5.2-2025-12-11: 70.10 / 74.60 / 80.34; 76.05
- Qwen3-235B-A22B-Instruct-2507: 70.94 / 57.98 / 82.34; 70.65
- A.X-K1: 40.87 / 79.81 / 83.01; 69.94
- Solar-Open-100B: 47.84 / 78.86 / 80.32; 67.05
- kanana-2-30b-a3b-thinking-2601: 50.13 / 64.56 / 83.24; 66.22
- Qwen3-30B-A3B-Instruct-2507: 73.16 / 44.00 / 80.96; 66.08
- Qwen2.5-32B-Instruct: 71.27 / 43.69 / 81.67; 66.03
- A.X-4.0: 68.84 / 49.93 / 83.04; 65.98
- K-EXAONE-236B-A23B: 36.92 / 54.43 / 79.42; 58.30
- HyperCLOVAX-SEED-Think-32B: 19.75 / 67.07 / 81.81; 54.36
- EXAONE-4.0-32B: 0.03 / 43.41 / 0.05; 14.49
