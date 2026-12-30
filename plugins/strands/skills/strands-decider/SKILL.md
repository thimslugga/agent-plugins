---
name: strands-decider
description: Explain, install, run, benchmark, troubleshoot, and deploy the Strands Decider decision model from strands-labs/strands-decider. Use for its ask and serve CLI, System One HTTP API, same-state question batching, Apple silicon MLX and MPS, CUDA and CPU inference, SageMaker and Lambda deployment, or integration with Strands Agents.
---

# Strands Decider

Strands Decider is a small decision model for routing, classification, rubric scoring, and checks such as whether an agent's proposed tool arguments are grounded in the conversation. It replaces a language model's text-generation head with a pointer head that scores the options supplied with each question. A single question takes one forward pass and returns a typed answer without generating text.

Use the Qwen3.5 2B reference checkpoint, `StrandsAgents/strands-decider-2B-qwen3.5-v1-2610`, for a first run. Use a compatible Hub model ID or a local checkpoint directory when the user specifies weights. The `strands-decider` inference package runs independently of the Strands Agents SDK. [Upstream quickstart](https://github.com/strands-labs/strands-decider#how-to-start-using-strands-decider)

| Question | Result |
| --- | --- |
| `noul` | Probability that the answer is yes, in the `noul` field |
| `choice` | Winning label, per-label probabilities, and confidence |
| `score` | Expected value over ordered, zero-based rubric levels, per-level probabilities, legend, and confidence |

## Workflow

1. Identify the target hardware, checkpoint, and interface. For installation, backend selection, local serving, or AWS hosting, read [Serving and deployment](references/serving.md). Check the installed release and required extras when cited commands come from a different revision.
2. For CLI questions, HTTP requests, confidence handling, vision, or SDK integration, read [Usage](references/usage.md). Use a named question for each independent decision. Send several questions about the same state in one request so inference can reuse the state prefix.
3. For backend comparisons, batching tradeoffs, and benchmark reproduction, read [Performance](references/performance.md). Report the model, device, prompt length, question count, and warm or first-request conditions with latency numbers.
4. When executing a setup, check `strands-decider --help`, run a representative `ask`, then check `/health` and the typed answers from a `/v1/systemone` request if serving. On AWS, use a signed invocation of the deployed resource. Report which checks ran and which were unavailable on the target hardware or account.

For research or custom checkpoints, use the upstream training and evaluation guides along with the checkpoint format and calibration instructions. [Training](https://github.com/strands-labs/strands-decider/tree/main/training) · [Checkpoint format](https://github.com/strands-labs/strands-decider/blob/main/docs/inference.md#model-artifact) · [Evaluation](https://github.com/strands-labs/strands-decider/tree/main/evaluation)
