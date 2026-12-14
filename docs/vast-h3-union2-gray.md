# Vast.ai · H3 Union 2.0 Gray Direct Feed

状态：当前选定路线的 Vast 恢复配置。此文档只覆盖公开模型恢复、实例成本选择和 Vast Template 连接，不包含私有 Prompt、参考媒体或用户工作流 JSON。

## 当前路线

- GPU：单卡 RTX 5090 / 5090 D，32GB，Blackwell sm_120。
- 模型：Pruned INT8 DiT + NVFP4 AWQ Text + INT8 Video VAE + FP32 Audio VAE + Union 2.0 Pruned INT8。
- Control Video：Studio 无投影立体灰模，纯黑背景，Gray 直接接入 Apply.control_video。
- 不安装或执行 Canny、HED、Depth 预处理；不下载 LightX2V、PIKA 或额外 Motion LoRA。
- Attention：SageAttention 2.2.0（属于 2.2.x），ComfyUI 进程启动参数必须包含 --use-sage-attention。
- 采样：20 steps、res_multistep、beta、guidance_scale 1.0；Lightning LoRA OFF。
- 常规输出：1344×768、24fps、107f / 124f，帧数仍按项目既有 17k+5 规则。
- 常规 ControlNet：strength 1.0、start_percent 0.0、end_percent 0.60。

## Vast 实例筛选

| 项目 | 选择 |
|---|---|
| GPU | 1× RTX 5090 32GB；5090 D 32GB 可接受 |
| 架构 | Blackwell sm_120，必须 |
| RAM | 64GB 起；同价优先 96GB |
| CPU | 8 vCPU 起，优先 8–16 vCPU |
| Container Disk | 100GB，先不额外扩盘 |
| Local Volume | 不购买 |
| Internet Download | 2Gbps 优先；1Gbps 仅在计划批量生成时接受 |
| Download cost | 单条短片目标按盈亏公式计算；不能只看 GPU $/hr |
| Upload cost | 优先不高于 $10/TB |
| Host reliability | 0.95 以上优先，避免为低价选明显不稳定 Host |

Container Disk 放镜像运行层、五项模型、下载缓存和临时输出；不作为长期备份。脚本将模型放在 AIW_ASSETS_ROOT，并从 ComfyUI models 目录建立软链接，避免重复存放模型副本。新建实例仍会重新下载；同一个实例重启时会复用已有文件。若需跨实例长期复用，必须另行评估付费 Volume 的总成本，本配置默认不购买。

## 下载成本与生成成本

五项模型的项目库存估算约为 42.6GB：

| 模型 | 约大小 |
|---|---:|
| Pruned INT8 DiT | 20GB |
| NVFP4 AWQ Text | 15GB |
| INT8 Video VAE | 2.7GB |
| FP32 Audio VAE | 0.578GB |
| Union 2.0 Pruned INT8 | 4.3GB |
| 合计 | 42.6GB |

Vast 按 Host 单独设置的下载流量单价和吞吐计费。按十进制 TB 估算：

- 下载费 = 42.6 ÷ 1000 × Download($/TB)。
- 例如 $5/TB，五项权重约 $0.213；$28.7/TB，约 $1.22。
- 单条生成费 = GPU($/hour) × 生成秒数 ÷ 3600。
- 按项目 FEA 124f 约 198s 作为时间参照（不是 Vast 实测），若 Vast GPU 报价为 $0.30/hour，单条 GPU 计算费约 $0.0165。
- 在上述假设下，要让一次完整模型下载费不高于一条 124f 生成费，Download 单价需约不高于 $0.39/TB。若 Download 为 $5/TB，则约需 13 条 124f 生成才能摊平下载费。
- 2.0MP 约 409s 的项目时间参照下，$0.30/hour 的单条 GPU 计算费约 $0.034；$5/TB 的下载费仍相当于约 6 条生成。

因此，项目原有的“Download ≤$5/TB”只能作为一般筛选偏好，不足以保证单条生成的下载费更低。最终按实际 GPU $/hour、Download $/TB、Container Storage 费和预计批量条数计算；如果只生成一两条且找不到低流量费 Host，应优先继续使用已有 FEA 资产环境，不应仅因 5090 GPU 单价低就租 Vast。

网络吞吐只决定下载耗时，不等于下载流量单价。42.6GB 在理论 1Gbps 下约 5.7 分钟，在 2Gbps 下约 2.8 分钟；实际 Hugging Face 速度、Host 路由和重试会更慢。Provisioning 期间 GPU 仍处于租用状态，因此优先选高吞吐、低 Download 单价的 Host，并在同一实例内完成一批生成，避免新实例重复下载。

## Vast Template

镜像沿用当前已选模板：

- Image Path: vastai/comfy:v0.44.0-cuda-13.2-py312
- Version Tag: v0.44.0-cuda-13.2-py312

该镜像的 Docker Hub layer 信息标注 PyTorch 2.10.0、CUDA wheel backend cu130、Python 3.12。SageAttention wheel 使用与其匹配的 2.2.0+cu130torch2.10 CP312 Linux x86_64 构建。不要把 CUDA 13.2 镜像标签误读为 Torch cu132。

Environment Variables：

| Name | Value |
|---|---|
| PROVISIONING_SCRIPT | https://raw.githubusercontent.com/Kwaner-ANTI/AIGC-C.W.P/main/scripts/vast_h3_union2_gray_provision.sh |
| COMFYUI_ARGS | --disable-auto-launch --disable-xformers --port 18188 --enable-cors-header --use-sage-attention |
| AIW_COMFY_DIR | /workspace/ComfyUI |
| AIW_PYTHON | /venv/main/bin/python |
| AIW_ASSETS_ROOT | /workspace/aiworkbench-assets |
| HF_XET_HIGH_PERFORMANCE | 1 |

保留现有 PORTAL_CONFIG、OPEN_BUTTON_PORT、端口映射、认证与入口配置，不要为了更换 Provisioning Script 删除原有认证或开放裸 API。将原来的 LightX2V H3 Provisioning Script 替换为上述新地址，不要同时保留两条 H3 自动恢复脚本。

Vast 的 PROVISIONING_SCRIPT 是启动时下载并执行的远程 Shell 脚本。新建实例会运行该脚本；仅更新 GitHub 不会改写已经运行的旧实例，也不会自动修改已保存的 Template。Template 修改后要用该 Template 创建新实例才会采用新值。

## Provisioning 内容与边界

scripts/vast_h3_union2_gray_provision.sh 会：

1. 克隆或 fast-forward 更新本公开仓库。
2. 复用 SageAttention 2.2.x；若未安装，则只在 Python 3.12 + Torch 2.10.0 + CUDA 13.0 时安装匹配的官方 Comfy-Org wheel，使用 --no-deps，不升级/替换 Torch。
3. 执行 bootstrap.sh h3-union2-gray，仅恢复下列五项模型。
4. 保留现有 ComfyUI 服务管理方式，不启动第二个 ComfyUI，不覆盖用户工作流 JSON。
5. 不安装 Canny/HED/Depth 预处理，不下载 LightX2V、PIKA 或其他未选权重。

五项模型来自公开仓库 Comfy-Org/MiniMax-H3，路径由 manifests/h3-union2-gray.json 管理。脚本将模型保存在 AIW_ASSETS_ROOT，并在 ComfyUI models 对应目录建立软链接。相同实例重启时复用已下载文件；全新临时实例没有外部持久存储时仍需重新下载。

此仓库没有当前用户的 H3-UNION2 工作流 JSON。Provisioning 不会复制旧 LightX2V JSON，也不会改写现有画布。用户应导入自己的 H3 Union 2.0 JSON，并确保 Studio Gray 视频本身已经符合直喂要求。

## 参考

- Vast Template Provisioning Script: https://docs.vast.ai/guides/templates/advanced-setup
- Vast Template Settings: https://docs.vast.ai/guides/templates/template-settings
- Vast Billing: https://docs.vast.ai/guides/reference/billing
- Vast Search Offers API: https://docs.vast.ai/api-reference/search/search-offers
- SageAttention wheel index: https://comfy-org.github.io/wheels/sageattention/
