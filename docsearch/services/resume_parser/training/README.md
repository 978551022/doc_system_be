# 简历解析模型训练指南

## 📋 概述

训练脚本已优化为 `trainer_v2.py`，提供工程化的训练流程和更好的模型性能。

---

## 🚀 快速开始

### 1. 基础训练

```bash
cd /Users/wushibo/some_code/BE/Demo/FastApi/docsearch/services/resume_parser/training

# 激活虚拟环境
source /Users/wushibo/some_code/BE/Demo/FastApi/fastapi_env/bin/activate

# 运行训练（使用默认配置）
python trainer_v2.py
```

### 2. 自定义配置训练

在 `trainer_v2.py` 开头修改 `TrainingConfig` 类：

```python
class TrainingConfig:
    def __init__(self):
        # 设备配置
        self.device = "cuda"  # 自动检测: cuda > mps > cpu
        
        # 训练超参数
        self.num_epochs = 10       # 训练轮数 (默认10)
        self.batch_size = 4          # 批次大小 (默认4)
        self.learning_rate = 5e-5     # 学习率 (默认5e-5)
        self.gradient_accumulation_steps = 2  # 梯度累积步数
        
        # 数据配置
        self.train_samples = 200      # 训练样本数 (默认200)
        self.val_samples = 50        # 验证样本数 (默认50)
```

---

## ✨ 优化改进点

### 1. 工程化配置管理
- **配置类**: `TrainingConfig` 集中管理所有超参数
- **自动设备检测**: 自动选择 CUDA > MPS > CPU
- **混合精度**: 支持 AMP (Automatic Mixed Precision) 训练
- **模块化设计**: 清晰的类和函数划分

### 2. 增加训练样本数量
| 项目 | 旧版 | 优化版 | 说明 |
|------|--------|--------|------|
| 训练样本 | 5 | 200 | **增加40倍** |
| 验证样本 | 2 | 50 | **增加25倍** |
| 训练轮数 | 1 | 10 | **更充分的训练** |
| 批次大小 | 1 | 4 | **提高GPU利用率** |

**效果**: 
- ✅ 模型见过更多样例，泛化能力更强
- ✅ 更稳定的训练曲线
- ✅ 更准确的验证指标

### 3. 优化日志输出
**改进前**: 每个batch都打印大量日志
```python
# 旧版输出
Epoch 0/1 | Batch 0/5 | Progress: 20.0% | Loss: 2.3456 | Grad Norm: 0.9876 | LR: 1.00e-05
Epoch 0/1 | Batch 1/5 | Progress: 40.0% | Loss: 2.1234 | Grad Norm: 0.8765 | LR: 9.95e-05
...
```

**改进后**: 关键节点输出，更简洁
```python
# 新版输出
[4/5] 开始训练...
============================================================

Epoch 1/10 | Batch 10/50 | Loss: 1.8234 | LR: 4.98e-05

Epoch 1/10 - 开始验证...
✓ 新的最佳模型已保存: .../best_model_20260207_174507.pt
  验证Loss: 1.2345 | 格式准确率: 85.00%

Epoch 1 完成，耗时: 45.2秒
------------------------------------------------------------

[5/5] 保存训练曲线到: .../training_curves.png
```

**改进点**:
- ✅ 减少日志噪音
- ✅ 结构化输出（使用 `logger.info`）
- ✅ 分阶段日志（数据创建、模型加载、训练、验证、保存）
- ✅ 只在关键节点输出（每10个batch、每个epoch结束）

### 4. 早停策略
```python
class EarlyStopping:
    """早停策略"""
    def __init__(self, patience=3, min_delta=1e-4):
        self.patience = patience      # 等待3个epoch无改善
        self.min_delta = min_delta  # 最小改善阈值
        self.counter = 0
        self.best_loss = None
```

**效果**:
- ✅ 自动停止训练，避免过拟合
- ✅ 节省训练时间
- ✅ 保存最佳性能模型

### 5. 训练曲线可视化
**自动生成**:
- `training_curves.png` - 训练和验证损失曲线、准确率曲线
- `metrics.json` - 详细的训练指标数据

**可视化示例**:
```
损失曲线: 蓝色(训练损失) + 红色(验证损失)
准确率曲线: 绿色(验证准确率)
```

### 6. 模型性能评估

**评估指标**:
```python
{
    "best_val_loss": 1.2345,      # 最佳验证损失
    "best_val_accuracy": 85.00,   # 最佳验证准确率
    "epochs": [1, 2, ..., 10],     # 所有epoch
    "train_losses": [...],            # 训练损失
    "val_losses": [...],              # 验证损失
    "val_accuracies": [...]          # 验证准确率
}
```

---

## 📊 训练输出

### 保存的文件

```
training/
├── checkpoints/
│   └── resume_parser_20260207_174507/
│       ├── best_model_20260207_175230.pt    # 最佳模型
│       ├── training_curves.png                # 训练曲线
│       └── metrics.json                    # 训练指标
└── logs/
    └── resume_parser_20260207_174507.log   # 训练日志
```

### 模型文件结构

```python
{
    'epoch': 5,                          # 保存时的epoch
    'model_state_dict': {...},            # 模型参数
    'optimizer_state_dict': {...},        # 优化器状态
    'loss': 1.2345,                      # 验证损失
    'accuracy': 85.0,                     # 格式准确率
    'config': {                           # 训练配置
        'learning_rate': 5e-5,
        'batch_size': 4,
        'num_epochs': 10
    }
}
```

---

## 🎯 提高准确率的建议

### 1. 数据层面
**当前**: 生成200个训练样本
**建议**:
```python
# 方式1: 增加样本数量
config.train_samples = 500    # 从200增加到500
config.val_samples = 120      # 从50增加到120

# 方式2: 使用真实简历数据
# 替换 synthetic_data.py 为真实简历数据集
# 优势: 真实场景覆盖更全面
```

### 2. 模型层面
**当前**: Qwen2.5-0.5B (约1GB参数)
**建议**:
```python
# 选项1: 使用更大的基座模型
MODEL_CONFIG = {
    "base_model": "Qwen/Qwen2.5-1.5B-Instruct",  # 约1.5GB
    "max_length": 1024
}

# 选项2: 微调策略
# 只微调最后几层，冻结大部分层
for name, param in model.named_parameters():
    if "transformer.h.0" not in name:
        param.requires_grad = False

# 选项3: 使用 LoRA
# 低秩适应，高效微调
```

### 3. 训练层面
**当前**: 10个epoch, batch_size=4
**建议**:
```python
# 调整训练参数
config.num_epochs = 20        # 增加到20
config.batch_size = 8           # 增加batch size（如果GPU内存允许）
config.learning_rate = 3e-5     # 稍微降低学习率

# 数据增强
# 对简历文本进行轻微增强（同义词替换、句子重排等）
```

### 4. 评估层面
**当前**: 格式准确率验证
**建议**:
```python
# 增强验证指标
def enhanced_validation(model, val_loader, device):
    metrics = {
        # 1. 字段完整性检查
        "basic_info_completeness": check_field(model, "basic_info"),
        "education_completeness": check_field(model, "education"),
        # 2. JSON格式正确性
        "json_validity": check_json_format(model),
        # 3. 内容准确性
        "name_accuracy": check_name_accuracy(model),
        "phone_accuracy": check_phone_format(model),
        # 4. 实体识别准确率
        "entity_extraction_f1": calculate_entity_f1(model)
    }
    return metrics
```

---

## 📝 训练监控

### 实时监控

```bash
# 终端1: 实时查看日志
tail -f docsearch/training/logs/resume_parser_*.log

# 终端2: 查看GPU使用（如果使用CUDA）
watch -n 1 nvidia-smi

# 终端3: 查看训练曲线
ls -lht docsearch/training/checkpoints/*/training_curves.png
```

### TensorBoard（可选）

添加 TensorBoard 支持（代码中未包含，可自行添加）:

```python
from torch.utils.tensorboard import SummaryWriter

# 在训练循环中
writer = SummaryWriter(log_dir=config.log_dir)
writer.add_scalar('Loss/train', loss, global_step)
writer.add_scalar('Loss/val', val_loss, epoch)
writer.close()

# 启动 TensorBoard
tensorboard --logdir docsearch/training/logs
```

---

## 🔧 常见问题

### Q1: 训练太慢
**原因**: batch_size太小或设备配置不当
**解决**:
```python
config.batch_size = 8  # 增加batch size
config.device = "cuda"  # 确保使用GPU
config.use_amp = True   # 启用混合精度
```

### Q2: 验证损失不下降
**原因**: 学习率太高或数据质量差
**解决**:
```python
config.learning_rate = 3e-5  # 降低学习率
config.train_samples = 500   # 增加训练样本
# 检查数据质量，确保标签正确
```

### Q3: 内存溢出 (CUDA out of memory)
**原因**: batch_size太大或max_length太长
**解决**:
```python
config.batch_size = 2        # 减小batch size
config.max_length = 512       # 减小序列长度
config.gradient_accumulation_steps = 4  # 使用梯度累积模拟更大batch
```

### Q4: 模型输出格式错误
**原因**: 系统提示词不够清晰或训练不充分
**解决**:
```python
# 1. 优化系统提示词
SYSTEM_PROMPT = """你是一个专业的简历解析助手..."""

# 2. 增加训练数据样本
config.train_samples = 500

# 3. 增加训练epoch
config.num_epochs = 20

# 4. 检查生成的训练数据质量
python custom_data.py  # 预览生成的数据
```

---

## 📚 项目文件说明

### 文件列表
```
training/
├── trainer.py              # 旧版训练脚本（已废弃）
├── trainer_v2.py          # ✨ 新版优化训练脚本（使用这个）
├── model.py               # 简历解析模型定义
├── custom_data.py         # 训练数据生成
├── __init__.py
└── README.md              # 本文档
```

### 使用 trainer_v2.py 的优势

| 特性 | trainer.py | trainer_v2.py |
|------|------------|--------------|
| 配置管理 | 硬编码 | 配置类 ✅ |
| 日志输出 | 冗余 | 简洁 ✅ |
| 训练样本 | 5 | 200 ✅ |
| 早停策略 | ❌ | ✅ |
| 训练曲线 | ❌ | 自动生成 ✅ |
| 混合精度 | ❌ | 支持 ✅ |
| 设备检测 | 手动 | 自动 ✅ |
| 格式验证 | 简单 | 增强 ✅ |

---

## 🎯 下一步

### 1. 运行训练
```bash
python trainer_v2.py
```

### 2. 检查训练结果
```bash
# 查看最佳模型
ls -lh docsearch/training/checkpoints/*/best_model_*.pt

# 查看训练曲线
open docsearch/training/checkpoints/*/training_curves.png

# 查看训练日志
tail -100 docsearch/training/logs/*.log
```

### 3. 部署模型
将训练好的模型集成到应用中：
```python
# 在应用中加载最佳模型
checkpoint_path = "docsearch/training/checkpoints/.../best_model_*.pt"
checkpoint = torch.load(checkpoint_path)
model = ResumeParserModel()
model.load_state_dict(checkpoint['model_state_dict'])
```

---

## 📊 性能基准

### 目标指标
| 指标 | 当前预期 | 优化目标 |
|------|----------|---------|
| 格式准确率 | 60-70% | **85%+** |
| 字段完整性 | 70-80% | **90%+** |
| 训练时间 | 5-10分钟 | **优化到3-5分钟** |
| 模型大小 | ~1GB | **保持或使用LoRA** |

---

**使用 `trainer_v2.py` 开始训练！** 🚀
