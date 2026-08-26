# infra/probe — hardware probe

Answers, on the real machine, what cannot be answered on the development laptop:
**does this GPU run the stack LumaSense Detect needs?**

Run it before building or installing anything large. It costs minutes and a few
hundred megabytes; finding the same answer by building the GPU worker costs
several gigabytes and an afternoon.

## Without Docker (Windows, or anywhere)

The probe is a plain Python script. Docker is convenient, not required.

```bash
py -3.12 -m venv .venv-probe
```

```bash
.venv-probe\Scripts\pip.exe install -U pip
```

CUDA 12.8 wheels — the first CUDA release with Blackwell (sm_120) support, and
the reason the currently pinned `torch==2.5.1` (CUDA 12.4) cannot drive an
RTX 50-series card:

```bash
.venv-probe\Scripts\pip.exe install --index-url https://download.pytorch.org/whl/cu128 torch torchvision
```

```bash
.venv-probe\Scripts\pip.exe install -r infra/probe/requirements-probe.txt
```

```bash
.venv-probe\Scripts\python.exe infra/probe/gpu_probe.py
```

On Linux or WSL the same commands work with `python3.12 -m venv` and
`.venv-probe/bin/...`.

## With Docker

```bash
docker build -f infra/probe.Dockerfile -t lumasense-probe infra/ && docker run --rm --gpus all lumasense-probe
```

## What it reports

| Check                                                        | Why it is asked                                                                                                                               |
| ------------------------------------------------------------ | --------------------------------------------------------------------------------------------------------------------------------------------- |
| Compute capability and the architectures in this torch build | A card newer than the build has no kernels, and the failure is at runtime, not install.                                                       |
| A real convolution on the GPU                                | `torch.cuda.is_available()` returns True on a card whose kernels are missing, which makes it useless as a check.                              |
| Ultralytics loads and detects                                | It replaces `mmdet`, the single `mmcv`-dependent piece in the pipeline.                                                                       |
| What ByteTrack returns                                       | The array shape differs between versions, and tracking code that unpacks it wrongly produces tracks that are subtly wrong rather than absent. |
| Whether the kept packages import                             | The two gaze models are old, and surviving a newer torch is not obvious.                                                                      |

Exits non-zero if anything essential failed, and prints what did work either
way — a probe that dies on the first problem tells an operator less than one
that reports all four.

Nothing here touches participant data. It runs on a synthetic frame.

## Nothing here is pinned

Deliberately. A probe's job is to discover what the current wheels do on this
hardware; pinning would assert the guess being tested. The versions it reports
are what get pinned afterwards, in `pipeline/requirements.txt`.
