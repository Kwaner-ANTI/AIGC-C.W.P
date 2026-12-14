#!/usr/bin/env bash
# Vast.ai H3 Union 2.0: PRO 6000 96GB, Pruned INT8 DiT + full INT8 Text,
# FP16/FP32 VAEs, Union 2.0 Pruned INT8 patch, Studio Gray direct feed.
# Restores only the five selected weights and the matching SageAttention ABI.
# Does not create a second ComfyUI process or overwrite user workflows.
set -Eeuo pipefail

WORKSPACE="${WORKSPACE:-/workspace}"
REPO_DIR="${AIW_REPO_DIR:-$WORKSPACE/AIGC-C.W.P}"
export AIW_COMFY_DIR="${AIW_COMFY_DIR:-$WORKSPACE/ComfyUI}"
export AIW_PYTHON="${AIW_PYTHON:-/venv/main/bin/python}"
export AIW_ASSETS_ROOT="${AIW_ASSETS_ROOT:-$WORKSPACE/aiworkbench-assets}"
export HF_XET_HIGH_PERFORMANCE="${HF_XET_HIGH_PERFORMANCE:-1}"

command -v git >/dev/null 2>&1 || { echo '[provision] git is required by this template but was not found.' >&2; exit 1; }
[[ -d "$AIW_COMFY_DIR/models" ]] || { echo "[provision] ComfyUI models directory not found: $AIW_COMFY_DIR/models; set AIW_COMFY_DIR to the actual template path." >&2; exit 1; }
[[ -x "$AIW_PYTHON" ]] || { echo "[provision] Python executable not found: $AIW_PYTHON; set AIW_PYTHON to the actual template Python." >&2; exit 1; }

if [[ -d "$REPO_DIR/.git" ]]; then
  git -C "$REPO_DIR" pull --ff-only
else
  git clone --depth 1 https://github.com/Kwaner-ANTI/AIGC-C.W.P.git "$REPO_DIR"
fi

# Reuse the exact 2.2.0+cu130torch2.10 build. Otherwise install the wheel matching the
# selected vastai/comfy:v0.44.0-cuda-13.2-py312 image (Torch 2.10.0+cu130, CP312).
if "$AIW_PYTHON" - <<'PY' >/dev/null 2>&1
from importlib.metadata import version
from sageattention import sageattn
assert version("sageattention") == "2.2.0+cu130torch2.10"
PY
then
  echo '[sage] matching SageAttention 2.2.0+cu130torch2.10 import is available; reusing it.'
else
  "$AIW_PYTHON" - <<'PY'
import sys
import torch
if sys.version_info[:2] != (3, 12):
    raise SystemExit(f"Expected Python 3.12 for the configured Sage wheel; found {sys.version.split()[0]}")
if torch.__version__.split("+")[0] != "2.10.0" or torch.version.cuda != "13.0":
    raise SystemExit(
        "The configured Sage wheel requires PyTorch 2.10.0+cu130. "
        f"Found torch={torch.__version__}, torch CUDA={torch.version.cuda}. "
        "Do not install a mismatched wheel; choose a matching template/wheel."
    )
print(f"[sage] matching ABI: Python={sys.version.split()[0]}, Torch={torch.__version__}, CUDA={torch.version.cuda}")
PY
  SAGE_WHEEL_URL='https://github.com/Comfy-Org/wheels/releases/download/sageattention-latest/sageattention-2.2.0%2Bcu130torch2.10-cp312-cp312-manylinux_2_34_x86_64.manylinux_2_35_x86_64.whl'
  "$AIW_PYTHON" -m pip install --no-deps --no-cache-dir --force-reinstall "$SAGE_WHEEL_URL"
  "$AIW_PYTHON" - <<'PY'
from importlib.metadata import version
from sageattention import sageattn
v = version("sageattention")
assert v == "2.2.0+cu130torch2.10", v
print(f"[sage] installed and importable: {v}")
PY
fi

# The template's COMFYUI_ARGS must include --use-sage-attention before the
# Supervisor-managed ComfyUI process starts. This script does not restart it.
if [[ " ${COMFYUI_ARGS:-} " == *" --use-sage-attention "* ]]; then
  echo '[attention] COMFYUI_ARGS contains --use-sage-attention.'
else
  echo '[attention][WARN] Add --use-sage-attention to the Vast template COMFYUI_ARGS before creating the instance.' >&2
fi

# Restore only the selected PRO 6000 Union 2.0 Gray stack.
# No Canny/HED/Depth preprocessing, LightX2V, PIKA, or workflow JSON replacement.
bash "$REPO_DIR/bootstrap.sh" h3-union2-pro6000-gray

# Keep the repository's existing read-only Seed Finder utility available.
SEED_SRC="$REPO_DIR/comfyui_seed_finder"
SEED_DST="$AIW_COMFY_DIR/custom_nodes/comfyui_seed_finder"
if [[ -d "$SEED_SRC" && ! -e "$SEED_DST" && ! -L "$SEED_DST" ]]; then
  mkdir -p "$AIW_COMFY_DIR/custom_nodes"
  ln -s "$SEED_SRC" "$SEED_DST"
  echo '[seed-finder] linked from the public repository.'
else
  echo '[seed-finder] existing extension/link preserved or source unavailable.'
fi

cat <<'MSG'
[provision] H3 Union 2.0 PRO 6000 Gray asset restore completed.
[provision] Stack: Pruned INT8 DiT + full INT8 Text + FP16 Video VAE + FP32 Audio VAE + Union 2.0 Pruned INT8 patch.
[provision] Control video is Studio Gray direct-feed: black background, no shadows, 3D grayscale render.
[provision] No Canny, HED, Depth preprocessing, LightX2V, or PIKA assets were installed.
[provision] Host system RAM requirement for full INT8 Text: at least 90GB; this is separate from GPU VRAM.
[provision] Import the user's current H3-UNION2_Fixed UI workflow; this public repo does not overwrite user workflows.
[provision] Reuse the template-managed ComfyUI service; this script does not start a second process.
MSG
