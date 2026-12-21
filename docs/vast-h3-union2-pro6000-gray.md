# Vast.ai — H3 Union 2.0 PRO 6000 96GB / Pruned BF16 Union

状态：2026-12-21 用户选定的方案 2。沿用 `h3-union2-pro6000-gray` Profile，将此前 12-15 档位 A 的 INT8 Union 更新为 Pruned BF16 Union；不覆盖 RTX 5090 / NVFP4 `h3-union2-gray` 轻量分支。历史 INT8 Union 的出片记录不代表本次 BF16 配置已实测。本文件只覆盖公开模型恢复、Vast Template 参数与资源成本，不包含私有 Prompt、参考媒体或 UI 工作流 JSON。

## 当前路线

- GPU：单卡 RTX PRO 6000，96GB VRAM，Blackwell sm_120。
- 宿主系统 RAM：至少 90GB；这是主机 RAM，不是 GPU 显存。租机 Offer 的 RAM 字段必须单独核对。
- 模型：Pruned INT8 DiT + 完整 INT8 Qwen3-VL Text Encoder + FP16 Video VAE + FP32 Audio VAE + Union 2.0 Pruned BF16 Patch。
- Control Video：Studio 无投影立体灰模，纯黑背景，Gray 直接接入 MiniMaxH3FunControlNetApply.control_video。
- 不安装或执行 Canny、HED、Depth 预处理；不需要 comfyui_controlnet_aux 作为 Gray 直喂的前置依赖。
- 不下载 LightX2V、PIKA 或其他未选权重。
- Attention：SageAttention 2.2.0+cu130torch2.10，与本配置所用模板的 Python 3.12 / Torch 2.10.0+cu130 ABI 匹配；ComfyUI 启动参数包含 --use-sage-attention。
- 采样路线：Native20，20 steps、res_multistep / beta、guidance 1.0、Lightning LoRA OFF。具体 Shot 控制区间仍按当前工作流与既有镜头规格，不由模型恢复脚本写入。
- Union 2.0 Patch 必须使用 _2.0_pruned_bf16 文件，不能用旧 Union v1 INT8 文件替代；DiT 保持 Pruned INT8，不混挂 Full INT8 DiT。

## 模型清单

五项模型来自公开仓库 Comfy-Org/MiniMax-H3，由 manifests/h3-union2-pro6000-gray.json 管理。按实际字节折算合计约 **62.31GB**（十进制 GB）；下表为上游页面四舍五入展示值：

| 用途 | 文件 | 页面大小 |
|---|---|---:|
| DiT | [minimax_h3_ref2va_pruned_int8_convrot.safetensors](https://huggingface.co/Comfy-Org/MiniMax-H3/blob/main/diffusion_models/minimax_h3_ref2va_pruned_int8_convrot.safetensors) | 21GB |
| Text Encoder | [qwen3vl_32b_minimax_h3_int8_convrot.safetensors](https://huggingface.co/Comfy-Org/MiniMax-H3/blob/main/text_encoders/qwen3vl_32b_minimax_h3_int8_convrot.safetensors) | 27.1GB |
| Video VAE | [minimax_h3_video_vae_fp16.safetensors](https://huggingface.co/Comfy-Org/MiniMax-H3/blob/main/vae/minimax_h3_video_vae_fp16.safetensors) | 5.21GB |
| Audio VAE | [minimax_h3_audio_vae_fp32.safetensors](https://huggingface.co/Comfy-Org/MiniMax-H3/blob/main/vae/minimax_h3_audio_vae_fp32.safetensors) | 605MB |
| Union 2.0 Patch | [minimax_h3_fun_controlnet_union_2.0_pruned_bf16.safetensors](https://huggingface.co/Comfy-Org/MiniMax-H3/blob/main/model_patches/minimax_h3_fun_controlnet_union_2.0_pruned_bf16.safetensors) | 8.38GB |

模型文件不进入 Git。脚本把文件恢复到 AIW_ASSETS_ROOT，再在 ComfyUI models 对应目录建立软链接。相同实例重启时复用已存在文件；新建临时实例没有外部持久存储时仍需重新下载。

## Vast 实例资源与成本

| 项目 | 建议 |
|---|---|
| GPU | 1× RTX PRO 6000 96GB |
| GPU 架构 | Blackwell sm_120 |
| Host RAM | ≥90GB，单独核对 |
| Container Disk | 建议从 120GB 起；按镜像层、模型缓存和输出的实际占用调整 |
| Local Volume | 默认不购买 |
| Internet Download | 2Gbps 优先；吞吐与流量单价是两个独立字段 |
| Download cost | 约 62.31 ÷ 1000 × Download($/TB)；按实际 Offer 计算 |
| Upload cost | 取回 MP4/PNG 时按实际 Upload($/TB) 计算 |

Container Disk 是临时运行空间，不是长期备份。不要把 Stop 等同于停止存储计费；成果取回后由用户决定 Destroy，以结束实例后续计费。不要为该配置默认购买 Local Volume。

## Vast Template

镜像沿用仓库当前记录的 ComfyUI 模板候选；该镜像尚未在本轮 PRO 6000 实例上实机验证：

- Image Path: vastai/comfy:v0.48.0-cuda-13.2-py312
- Version Tag: v0.48.0-cuda-13.2-py312

Docker Hub 当前 amd64 镜像层声明 Python 3.12、PyTorch 2.10.0、PYTORCH_BACKEND=cu130；实际环境以启动日志为准。镜像标签中的 CUDA 13.2 不等于 Torch cu132。

Environment Variables：

| Name | Value |
|---|---|
| PROVISIONING_SCRIPT | https://raw.githubusercontent.com/Kwaner-ANTI/AIGC-C.W.P/main/scripts/vast_h3_union2_pro6000_gray_provision.sh |
| COMFYUI_ARGS | --disable-auto-launch --disable-xformers --port 18188 --enable-cors-header --use-sage-attention |
| AIW_COMFY_DIR | /workspace/ComfyUI |
| AIW_PYTHON | /venv/main/bin/python |
| AIW_ASSETS_ROOT | /workspace/aiworkbench-assets |
| HF_XET_HIGH_PERFORMANCE | 1 |

保留现有 PORTAL_CONFIG、OPEN_BUTTON_PORT、端口映射、认证与入口配置；不要为了更换 Provisioning Script 删除原有认证或开放裸 API。不要同时保留另一条 H3 自动恢复脚本。

若模板只有 On-start 的 `entrypoint.sh` 而没有 `PROVISIONING_SCRIPT` 环境变量，尚未接入本仓库恢复脚本。保留 `entrypoint.sh`，在 Environment Variables 中添加上表的完整 `PROVISIONING_SCRIPT` URL。

Vast 的 PROVISIONING_SCRIPT 在新实例启动时执行。仅更新 GitHub 不会修改已保存的 Vast Template，也不会改写已经运行的旧实例。Template 修改后，新建实例才会采用新值。

## Provisioning 内容与边界

scripts/vast_h3_union2_pro6000_gray_provision.sh 会：

1. 克隆或 fast-forward 更新本公开仓库。
2. 复用 SageAttention 2.2.0+cu130torch2.10；若未安装，仅在 Python 3.12 + Torch 2.10.0 + CUDA 13.0 时安装匹配的 Comfy-Org wheel，使用 --no-deps，不升级或替换 Torch。
3. 执行 bootstrap.sh h3-union2-pro6000-gray，只恢复上述五项模型。
4. 保留现有 ComfyUI 服务管理方式，不启动第二个 ComfyUI，不覆盖用户工作流 JSON。
5. 不安装 Canny/HED/Depth 预处理，不下载 LightX2V、PIKA 或其他未选权重。

仓库不包含当前用户的 H3-UNION2_Fixed.json。Provisioning 不会复制旧的 LightX2V 或历史 Full INT8 工作流，也不会改写现有画布。用户从自己的存储导入当前 H3 Union 2.0 UI JSON；Studio Gray 视频本身必须符合直喂条件。

## 验证状态

本次 GitHub 更新只代表 Profile、Manifest、Provisioning 脚本与文档已发布；尚未在新租 Vast RTX PRO 6000 实例上执行 Provisioning、加载全部权重或生成 MP4。不得将仓库更新、模型下载或 Sage import 视为 GPU 生成验收。

## 参考

- [Vast Comfy v0.48.0 amd64 镜像层（PyTorch 2.10.0 / cu130）](https://hub.docker.com/layers/vastai/comfy/v0.48.0-cuda-13.2-py312/images/sha256-58e9f5ef9ac0d2ffc2e07b721eff177f155c9cbee92df67f45855748cef33605)

- [Vast Template Provisioning Script](https://docs.vast.ai/guides/templates/advanced-setup)
- [Vast Template Settings](https://docs.vast.ai/guides/templates/template-settings)
- [Vast Billing](https://docs.vast.ai/guides/reference/billing)
- [Vast Search Offers API](https://docs.vast.ai/api-reference/search/search-offers)
- [SageAttention wheel index](https://comfy-org.github.io/wheels/sageattention/)
