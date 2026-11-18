# Serving and deployment

## Install and choose a backend

Use an isolated Python environment. Python 3.12 works for both the published package and the current source requirements. Choose one install command for the target backend. The `ask` and `serve` examples in [Usage](usage.md) accept any of these `--device` values.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install strands-decider
strands-decider --help
```

| Target | Install in the environment | CLI flag |
| --- | --- | --- |
| Apple silicon, MLX | `python -m pip install 'strands-decider[mlx]'` | `--device mlx` |
| Apple silicon, PyTorch Metal | `python -m pip install strands-decider` | `--device mps` |
| Linux or WSL2 with NVIDIA GPU | `python -m pip install 'strands-decider[cuda]'` | `--device cuda` |
| CPU | `python -m pip install strands-decider` | `--device cpu` |

- The CLI auto-selects CUDA, then MPS, then CPU. MLX requires the extra, a native arm64 Python 3.11+ on macOS, and an explicit `--device mlx`. Use MLX for documented Qwen3.5 text inference. Use a PyTorch backend for vision and the evaluation or calibration commands. [Serving environments](https://github.com/strands-labs/strands-decider/blob/main/docs/inference.md#environments-for-serving)
- On Linux CUDA, install CUDA-compatible PyTorch and use the `cuda` extra for `flash-linear-attention`. For the separate `causal-conv1d` acceleration, use `python -m pip install causal-conv1d --no-build-isolation` on a host with `nvcc` and a matching CUDA toolkit. On Linux CPU-only hosts, you can install PyTorch from `https://download.pytorch.org/whl/cpu` before installing Decider to avoid CUDA wheels. [Upstream environment setup](https://github.com/strands-labs/strands-decider/blob/main/docs/inference.md#environments-for-serving)
- PyPI 0.3.0 already contains the backend extras and Gemma 4 loader. Check the package metadata if an older guide says these features require `main`. For unreleased changes, clone the repository, select the desired tag or commit, then use `python -m pip install -e .` or `python -m pip install -e '.[mlx]'` from the clone. [PyPI release](https://pypi.org/project/strands-decider/0.3.0/) · [Source dependencies](https://github.com/strands-labs/strands-decider/blob/main/pyproject.toml)

## Choose and pin weights

- The Qwen3.5 2B checkpoint is the reference model. Older v19 and v21 Hobson checkpoints remain published and reproduce older measurements. Gemma 4 Decider variants are `E2B`, `E4B`, `12B`, and `26B-A4B`. They serve text and need approximately 9, 15, 23, and 51 GB respectively for bf16 GPU weights, plus memory for activations. Select hardware on peak memory and latency for the actual window and question count. [Model artifacts](https://github.com/strands-labs/strands-decider/blob/main/docs/inference.md#model-artifact) · [Gemma 4 serving](https://github.com/strands-labs/strands-decider/blob/main/docs/inference.md#gemma-4-models)
- A Hub ID resolves to that repository's `main` and downloads into the Hub cache. The checkpoint and its base weights are separate downloads. For the reference Qwen3.5 checkpoint, budget about 4.5 GB for the base download alone. For repeatable deployment, pin the package or image and the checkpoint revision. Download the latter with `hf download StrandsAgents/strands-decider-2B-qwen3.5-v1-2610 --revision "$DECIDER_MODEL_REVISION" --local-dir ./decider-model` after setting `DECIDER_MODEL_REVISION` to an existing Hub tag or commit. Then pass `./decider-model` to the CLI. The loader resolves the base model at the revision recorded by the checkpoint when available. [Checkpoint revisions](https://github.com/strands-labs/strands-decider/blob/main/docs/inference.md#model-artifact)

## Self-hosted server

Run the `serve` command from [Usage](usage.md) on the target host. The default bind is `127.0.0.1:8000` and the server has no built-in authentication. Keep local experiments on loopback. For remote callers, put the server behind authenticated ingress with TLS and restrict direct access to its listener. SageMaker-compatible aliases are `GET /ping` and `POST /invocations`. [Server behavior](https://github.com/strands-labs/strands-decider/blob/main/docs/inference.md#serve)

Readiness begins after the model loads and warms up. Allow for both when setting startup timeouts. A successful `/health` response identifies the model, device, and `max_length`. For memory pressure, lower `--max-batch` (default `32`) or cap the padded tokens per forward with `--max-batch-tokens`. `--max-concurrency` caps simultaneous requests, independently of the number of questions per batch. Start with `--max-concurrency 1` when sizing a GPU service, then measure memory and latency at the intended load. `--device-map auto` splits text model layers across visible CUDA devices for capacity. [Server flags and warmup](https://github.com/strands-labs/strands-decider/blob/main/docs/inference.md#serve)

## AWS deployment

Use SageMaker for an always-on real-time GPU or CPU endpoint. Use Lambda for intermittent requests that can wait seconds, with the arm64, quantized Qwen3.5 model. The upstream CDK stacks require Node.js 22+, AWS credentials able to deploy the stack and create IAM roles, and an account and region bootstrapped for CDK. Check SageMaker endpoint quota for the selected instance type. These commands create billable AWS resources. [Upstream deployment options](https://github.com/strands-labs/strands-decider/tree/main/deploy)

Run the selected path from the upstream checkout. Set `DECIDER_AWS_ACCOUNT` and `DECIDER_AWS_REGION` to the intended account and region. Use `aws sts get-caller-identity --region "$DECIDER_AWS_REGION"` to check that the current credentials resolve to the intended account. Skip bootstrap when the target environment is already bootstrapped.

### SageMaker real-time endpoint

```bash
cd deploy/sagemaker
npm install
npx cdk bootstrap "aws://${DECIDER_AWS_ACCOUNT}/${DECIDER_AWS_REGION}"
AWS_DEFAULT_REGION="$DECIDER_AWS_REGION" npx cdk deploy
```

The default `ml.g6.xlarge` endpoint uses the upstream Deep Learning Container. CPU and other instance families can use the stack's CodeBuild image. The stack stages both checkpoint and base weights in private S3 so the container can load them offline. CDK context includes `model`, `model_revision`, `instance_type`, `image`, and `max_concurrency`. [SageMaker guide](https://github.com/strands-labs/strands-decider/blob/main/deploy/sagemaker/README.md)

Check that `aws sagemaker describe-endpoint` reports `InService`, then invoke the endpoint with the JSON request from [Usage](usage.md). Save that JSON as `request.json` in the current directory and use the endpoint name printed by CDK. The caller needs `sagemaker:InvokeEndpoint`. Inspect CloudWatch endpoint logs when loading or invocation fails. [SageMaker invocation and debugging](https://github.com/strands-labs/strands-decider/blob/main/deploy/sagemaker/README.md#2-test-it)

```bash
aws sagemaker-runtime invoke-endpoint \
  --region "$DECIDER_AWS_REGION" --endpoint-name "$DECIDER_ENDPOINT" \
  --content-type application/json --body fileb://request.json answer.json
```

### AWS Lambda

```bash
cd deploy/lambda
npm install
npx cdk bootstrap "aws://${DECIDER_AWS_ACCOUNT}/${DECIDER_AWS_REGION}"
AWS_DEFAULT_REGION="$DECIDER_AWS_REGION" npx cdk deploy
```

The stack builds a llama.cpp image with the Qwen3.5 model quantized to Q8_0 by default. It exposes an IAM-authenticated Function URL with `/v1/systemone` and `/health`, and also supports direct Lambda invocation. Use the `FunctionArn` from the stack outputs and the same `request.json`. Check the command metadata for `FunctionError` and verify the typed answers in `answer.json`. For the Function URL, use a SigV4 client such as `awscurl --service lambda`. Use `-c vision=true` for image requests. Measure cold and warm latency separately before enabling the billed SnapStart option. [Lambda guide](https://github.com/strands-labs/strands-decider/blob/main/deploy/lambda/README.md)

```bash
aws lambda invoke --region "$DECIDER_AWS_REGION" \
  --function-name "$DECIDER_FUNCTION_ARN" --payload fileb://request.json answer.json
```

When removing a deployment, run `AWS_DEFAULT_REGION="$DECIDER_AWS_REGION" npx cdk destroy` from its CDK app with the same account, region, and model selection used for deployment. Confirm the stack name first. This deletes the stack's endpoint or function and its managed resources. SageMaker endpoints incur instance charges while provisioned. See the provider guides for retained logs and billing details. [SageMaker removal](https://github.com/strands-labs/strands-decider/blob/main/deploy/sagemaker/README.md#deleting-it) · [Lambda removal](https://github.com/strands-labs/strands-decider/blob/main/deploy/lambda/README.md#deleting-it)
