# Batching and performance

## Several questions about one state

Put independent questions about one document, ticket, or conversation into one `ask` command or `POST /v1/systemone` request. The shared-prefix path encodes the common state once per multi-question batch and reuses its KV cache across question suffixes. On hybrid Qwen3.5 torsos it also forks the recurrent state. Each question sees only the shared state and its own instructions and choices. If a question needs a preceding answer, send a later request with that answer in the state. A single question uses the whole-prompt path. [Shared-prefix inference](https://github.com/strands-labs/strands-decider/blob/main/docs/inference.md#asking-many-questions-is-nearly-free)

For a single batch, the prefix path processes roughly `state tokens + sum(question tokens)` versus repeating the state for each question. Extra questions still add suffix compute and memory. Benefits depend on state length, suffix lengths, device, and batch size. Upstream recorded about 219 ms for one question and 217 ms for six on a roughly 640-token state with v7. On v14 and an RTX 3090, eight questions over a roughly 2,000-token state took 369 ms with the shared prefix and 1,964 ms with ordinary batched encoding. Treat both as measurements of their specific setups. Use `--no-prefix-cache` on `serve` for a controlled comparison. [Batching measurements](https://github.com/strands-labs/strands-decider/blob/main/docs/inference.md#asking-many-questions-is-nearly-free)

## Apple silicon measurements

**MPS on M3 Pro (36 GB).** With v19 in bf16 and a 4,096-token window, the official JevBench harness scored 168/231, with Brier 0.3419 and ECE 0.0491. For inputs under 300 tokens, median latency was 310 ms on the first request and 153 ms on repeat. Across JevBench, repeated p50/p95 was 234/2,628 ms. MPS compilation can recur for a new input shape, so measure first requests at representative lengths. [MPS accuracy and latency](https://github.com/strands-labs/strands-decider/blob/main/evaluation/results.md#serving-on-a-mac-accuracy-and-latency)

**MLX versus MPS on M4 Pro (48 GB).** With v19 in bf16, MLX took 113 ms versus 162 ms for one question at 222 input tokens, 486 ms versus 682 ms at 1,118 tokens, and 1,060 ms versus 1,622 ms for 16 questions over a 1,024-token state. These are warm medians. The 54-answer device parity probe reported no changed decisions relative to CPU fp32 and a maximum probability difference of 0.0138 on MLX. The upstream MLX measurements used the parity probe and latency benchmarks. The JevBench figures above come from the MPS run. [MLX accuracy and latency](https://github.com/strands-labs/strands-decider/blob/main/evaluation/results.md#serving-on-a-mac-through-mlx-accuracy-and-latency)

## Reproduce on your host

Run these from the upstream checkout with a working [Apple silicon MLX environment](serving.md). The commands use v19 to match the benchmark checkpoint. For deployment measurements, use the intended package and checkpoint revisions, representative state lengths and question counts, and record first-request and warm latency separately. Inspect p50, p95, and memory under the actual concurrency level when benchmarking the HTTP service. [Upstream reproduction commands](https://github.com/strands-labs/strands-decider/blob/main/evaluation/results.md#serving-on-a-mac-through-mlx-accuracy-and-latency)

```bash
DECIDER_BENCH_MODEL=StrandsAgents/strands-decider-2B-hobson-v19
python evaluation/bench_local.py "$DECIDER_BENCH_MODEL" --device mps --device mlx \
  --lengths 128,1024,4000 --questions 1 --reps 7 --out single.csv
python evaluation/bench_local.py "$DECIDER_BENCH_MODEL" --device mps --device mlx \
  --lengths 256,1024 --questions 4,16 --reps 5 --out multi.csv
python evaluation/device_parity.py "$DECIDER_BENCH_MODEL" \
  --device cpu --device mps --device mlx --out parity.json
```
