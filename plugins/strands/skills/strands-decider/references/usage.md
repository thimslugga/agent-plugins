# Using Strands Decider

## CLI

After [installing](serving.md), try three questions about the same support ticket. This example selects CPU for portability. Change the device to match the installed backend. The `--noul`, `--choice`, and `--score` options are repeatable. Use `--json` for a machine-readable result.

```bash
DECIDER_MODEL=StrandsAgents/strands-decider-2B-qwen3.5-v1-2610
strands-decider ask "$DECIDER_MODEL" --device cpu \
  --state 'Help! My payouts have been failing for 3 days!' \
  --noul 'Does this convey urgency?' \
  --choice 'Which team should handle this?=billing,sales,retail' \
  --score 'How frustrated is the writer?=calm,frustrated,very angry' \
  --json
```

Start a local HTTP server in a terminal with the same environment active.

```bash
DECIDER_MODEL=StrandsAgents/strands-decider-2B-qwen3.5-v1-2610
strands-decider serve "$DECIDER_MODEL" --device cpu --port 8000
```

## HTTP API

From another terminal, check the server's health and send a request. Save the JSON body as `request.json` to reuse it for SageMaker or Lambda.

```bash
curl -fsS http://127.0.0.1:8000/health
curl --fail-with-body -sS http://127.0.0.1:8000/v1/systemone \
  -H 'Content-Type: application/json' --data-binary @- <<'JSON'
{
  "state": "Help! My payouts have been failing for 3 days!",
  "questions": {
    "is_urgent": {
      "type": "noul",
      "instructions": "Does this convey urgency?"
    },
    "team": {
      "type": "choice",
      "instructions": "Which team should handle this?",
      "criteria": {"billing": "payouts and invoices", "sales": "pricing and trials", "retail": "in-store purchases"}
    },
    "frustration": {
      "type": "score",
      "instructions": "How frustrated is the writer?",
      "criteria": ["calm", "frustrated", "very angry"]
    }
  }
}
JSON
```

- `state` and question `instructions` accept text, JSON objects, or arrays. A request needs at least one named question. Use an empty state string when the instructions carry all the information. `choice` takes 2–255 labels mapped to a description, structured data, or `null`. `score` takes 2–10 levels in ascending order. `noul` can take optional `true` and `false` criteria. [Wire schema](https://github.com/strands-labs/strands-decider/blob/main/src/strands_decider/schema.py)
- Read the response's `answers` by the question IDs you sent. A local HTTP response also includes the served `model`, token `usage`, and `latency_ms`. Use `/health` to confirm which checkpoint is loaded. Select a different checkpoint at server startup or use a separate endpoint. [HTTP server](https://github.com/strands-labs/strands-decider/blob/main/docs/inference.md#serve)
- A smoke test passes when health reports `status: ok` for the intended model and device, and the request returns all three IDs with the corresponding answer types. Check that `noul` and the probabilities are in `[0, 1]`, `choice` is a declared label, and `score` is in `[0, number of rubric levels − 1]`. Use representative labeled data to check accuracy and calibration. [Answer schema](https://github.com/strands-labs/strands-decider/blob/main/src/strands_decider/schema.py)
- On HTTP 422, read the response `detail`. Check question types and criteria, whether image input is enabled, and the full rendered state plus question against the checkpoint window. `/health` reports `max_length`. Shorten the offending input if it exceeds the window. [HTTP errors and context limits](https://github.com/strands-labs/strands-decider/blob/main/docs/inference.md#serve)

## Interpret answers and act on them

`noul` is P(yes) regardless of the outcome you want. Set separate thresholds for acting on yes or no and handling uncertainty. Choice confidence rescales the top probability from a uniform baseline to certainty. Score confidence reflects how tightly probability mass clusters on the ordered rubric. Read the distribution when a mean between levels can hide disagreement. [Confidence and routing](https://github.com/strands-labs/strands-decider/blob/main/docs/architecture.md#the-routing-convention)

The upstream routing example uses confidence `>= 0.9` to act, `0.5` to `< 0.9` to confirm, and `< 0.5` for human review. Treat these as example bands for derived confidence. Choose thresholds on labeled traffic for the selected checkpoint, task, and consequences. A workflow can send uncertain cases to a stronger model or a person. [Calibration results](https://github.com/strands-labs/strands-decider/blob/main/evaluation/results.md#summary)

## Vision and Strands Agents

- Qwen3.5 image inference needs `python -m pip install 'strands-decider[vision]' 'transformers>=5.18,<6'` and a PyTorch device (`cuda`, `mps`, or `cpu`). For CLI requests, add `--image FILE` to `ask`. For HTTP, start `serve --vision` and include an `images` array of base64 images in the JSON body. Images count against the window. Gemma 4 Decider variants serve text. [Vision guide](https://github.com/strands-labs/strands-decider/blob/main/docs/vision.md)
- In Python, send the same JSON over HTTP with a client timeout. The Strands Agents example uses a small `urllib` client and an `InterventionHandler.before_tool_call` hook to check one proposed tool call with two `noul` questions. `Proceed` lets the tool run and `Guide` gives the agent feedback for its next turn. The example runs from a clone, needs `strands-agents` and Bedrock credentials for the agent model, and expects the Decider server on port 8099 unless `STRANDS_DECIDER_URL` is set. [Strands integration walkthrough](https://github.com/strands-labs/strands-decider/tree/main/examples/strands) · [Example HTTP client](https://github.com/strands-labs/strands-decider/blob/main/examples/strands/_client.py)
