"""torch_ddp 路径上的 deepspeed 占位。

CosyVoice 的 train.py 在导入时就会加载 deepspeed，即使用 torch_ddp。
本机没有 CUDA_HOME，deepspeed 无法编译安装。run_train.sh 仅在
`import deepspeed` 失败时把本目录插到 PYTHONPATH 前面。
"""


def add_config_arguments(parser):
    return parser


def init_distributed(*_args, **_kwargs):
    raise RuntimeError("未安装 deepspeed，当前只支持 --train_engine torch_ddp")


def initialize(*_args, **_kwargs):
    raise RuntimeError("未安装 deepspeed，当前只支持 --train_engine torch_ddp")
