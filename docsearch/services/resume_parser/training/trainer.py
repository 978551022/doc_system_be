"""
简历解析模型训练器
使用原生PyTorch训练循环，参考bert-classification/trainer.py的风格
"""

import torch
import torch.nn as nn
import torch.optim as optim
from torch.utils.data import DataLoader, Dataset
from torch.nn.utils import clip_grad_norm_
import logging
import os
import json
import time
from datetime import datetime
from typing import Dict, Any, Optional, List
from pathlib import Path

# 导入必要的模块
import sys
import os

# 获取当前文件所在目录
training_dir = os.path.dirname(os.path.abspath(__file__))

# 添加父目录到Python路径
sys.path.insert(0, os.path.dirname(training_dir))

# 直接导入模块
from model import ResumeParserModel, MODEL_CONFIG
from custom_data import CustomDataset

logger = logging.getLogger("app")

# 训练配置
# 使用 CPU 训练以确保稳定性
DEVICE = torch.device('cpu')
EPOCH = 1  # 只运行1个epoch以确保完整执行
BATCH_SIZE = 1  # 批次大小
LEARNING_RATE = 1e-5  # 学习率
ACCUMULATION_STEPS = 1  # 不使用梯度累积
MAX_LENGTH = MODEL_CONFIG["max_length"]

# 模型保存路径
MODEL_SAVE_DIR = Path("/Users/wushibo/some_code/BE/Demo/FastApi/docsearch/training/checkpoints")
MODEL_SAVE_DIR.mkdir(parents=True, exist_ok=True)

# 日志保存路径
LOG_DIR = Path("/Users/wushibo/some_code/BE/Demo/FastApi/docsearch/training/logs")
LOG_DIR.mkdir(parents=True, exist_ok=True)


class ResumeDataset(Dataset):
    """PyTorch数据集"""

    def __init__(self, dataset: CustomDataset, model: ResumeParserModel):
        self.dataset = dataset
        self.model = model
        self._cache = {}

    def __len__(self):
        return len(self.dataset)

    def __getitem__(self, idx: int) -> Dict[str, torch.Tensor]:
        if idx not in self._cache:
            resume_text, target_json = self.dataset[idx]
            batch = self.model.prepare_training_batch([resume_text], [target_json])
            self._cache[idx] = {
                "input_ids": batch["input_ids"].squeeze(0),
                "attention_mask": batch["attention_mask"].squeeze(0),
                "labels": batch["labels"].squeeze(0)
            }
        return self._cache[idx]


def collate_fn(data: List[Dict[str, torch.Tensor]]) -> Dict[str, torch.Tensor]:
    """数据整理函数"""
    input_ids = torch.stack([item["input_ids"] for item in data])
    attention_mask = torch.stack([item["attention_mask"] for item in data])
    labels = torch.stack([item["labels"] for item in data])
    return {
        "input_ids": input_ids,
        "attention_mask": attention_mask,
        "labels": labels
    }


def evaluate_model(model, dataloader, device) -> Dict[str, float]:
    """在验证集上评估模型性能"""
    model.eval()
    total_loss = 0
    total_batches = 0

    with torch.no_grad():
        for batch in dataloader:
            input_ids = batch["input_ids"].to(device)
            attention_mask = batch["attention_mask"].to(device)
            labels = batch["labels"].to(device)

            outputs = model(input_ids, attention_mask, labels)
            loss = outputs.loss

            total_loss += loss.item()
            total_batches += 1

    avg_loss = total_loss / max(total_batches, 1)
    model.train()
    return {"loss": avg_loss}


def validate_format(model, dataloader, device) -> Dict[str, float]:
    """验证生成格式正确性"""
    model.eval()
    valid_count = 0
    total_count = 0

    with torch.no_grad():
        for batch in dataloader:
            for i in range(len(batch["input_ids"])):
                # 解码输入获取原始简历文本
                input_ids = batch["input_ids"][i].to(device)
                attention_mask = batch["attention_mask"][i].to(device)

                # 生成预测
                outputs = model.generate(
                    input_ids.unsqueeze(0),
                    attention_mask=attention_mask.unsqueeze(0),
                    max_new_tokens=512
                )

                # 检查输出是否包含有效的JSON结构
                generated_text = model.tokenizer.decode(
                    outputs[0][input_ids.shape[1]:],
                    skip_special_tokens=True
                )

                # 简单检查：是否包含基本字段
                if any(key in generated_text for key in ["basic_info", "education", "name", "phone"]):
                    valid_count += 1
                total_count += 1

                if total_count >= 10:  # 只检查前10个样本
                    break
            if total_count >= 10:
                break

    model.train()
    return {"accuracy": valid_count / max(total_count, 1)}


if __name__ == "__main__":
    # 设置日志
    log_file = LOG_DIR / f'train_{datetime.now().strftime("%Y%m%d_%H%M%S")}.log'
    print(f"=== 简历解析模型训练脚本 ===")
    print(f"日志文件: {log_file}")
    print(f"模型保存目录: {MODEL_SAVE_DIR}")
    print(f"使用设备: {DEVICE}")
    print(f"训练轮数: {EPOCH}")
    print(f"批次大小: {BATCH_SIZE}")
    print(f"学习率: {LEARNING_RATE}")
    print(f"梯度累积步数: {ACCUMULATION_STEPS}")
    print(f"最大序列长度: {MAX_LENGTH}")
    print(f"模型: {MODEL_CONFIG['base_model']}")
    print("\n=== 开始训练 ===")

    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(levelname)s - %(message)s',
        handlers=[
            logging.FileHandler(log_file),
            logging.StreamHandler()
        ],
        force=True
    )

    logger.info(f"使用设备: {DEVICE}")
    logger.info(f"模型: {MODEL_CONFIG['base_model']}")

    # 创建数据集
    logger.info("生成训练数据...")
    train_dataset = CustomDataset(mode="train", num_samples=5)  # 减少样本数量以加快测试
    val_dataset = CustomDataset(mode="validation", num_samples=2)

    # 创建模型
    logger.info("开始创建模型...")
    model = ResumeParserModel(
        model_name=MODEL_CONFIG["base_model"],
        device=str(DEVICE),
        dtype=torch.float32  # 强制使用float32以确保稳定性
    )
    logger.info("模型创建完成")

    # 创建数据加载器
    train_loader = DataLoader(
        ResumeDataset(train_dataset, model),
        batch_size=BATCH_SIZE,
        shuffle=True,
        collate_fn=collate_fn,
        drop_last=True
    )

    val_loader = DataLoader(
        ResumeDataset(val_dataset, model),
        batch_size=BATCH_SIZE,
        shuffle=False,
        collate_fn=collate_fn
    )

    logger.info(f"训练集: {len(train_dataset)} 样本")
    logger.info(f"验证集: {len(val_dataset)} 样本")
    logger.info(f"训练批次: {len(train_loader)}")

    # 优化器和损失函数
    optimizer = optim.AdamW(model.parameters(), lr=LEARNING_RATE, weight_decay=0.01)
    # 添加学习率调度器
    scheduler = optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=EPOCH * len(train_loader))
    # 损失函数已包含在模型输出中

    # 训练循环
    logger.info("开始训练...")
    model.train()

    best_val_loss = float('inf')
    start_time = time.time()

    for epoch in range(EPOCH):
        epoch_start = time.time()
        total_loss = 0
        grad_norm = 0.0

        for i, batch in enumerate(train_loader):
            input_ids = batch["input_ids"].to(DEVICE)
            attention_mask = batch["attention_mask"].to(DEVICE)
            labels = batch["labels"].to(DEVICE)

            # 前向传播
            outputs = model(input_ids, attention_mask, labels)
            loss = outputs.loss / ACCUMULATION_STEPS

            # 反向传播
            loss.backward()

            # 梯度累积
            if (i + 1) % ACCUMULATION_STEPS == 0:
                # 梯度裁剪
                grad_norm = clip_grad_norm_(model.parameters(), max_norm=1.0)
                optimizer.step()
                scheduler.step()  # 学习率调度
                optimizer.zero_grad()

            # 打印进度（每个batch都打印，便于调试）
            progress = (i + 1) / len(train_loader) * 100
            current_lr = optimizer.param_groups[0]['lr']

            message = (
                f"Epoch {epoch}/{EPOCH-1} | "
                f"Batch {i}/{len(train_loader)} | "
                f"Progress: {progress:.1f}% | "
                f"Loss: {loss.item()*ACCUMULATION_STEPS:.4f} | "
                f"Grad Norm: {grad_norm:.4f} | "
                f"LR: {current_lr:.2e}"
            )
            print(message, flush=True)
            logger.info(message)

        # 验证
        print("开始验证...")
        try:
            val_metrics = evaluate_model(model, val_loader, DEVICE)
            format_metrics = validate_format(model, val_loader, DEVICE)

            message = f"Epoch {epoch} - 验证Loss: {val_metrics['loss']:.4f}, 格式准确率: {format_metrics['accuracy']:.2%}"
            print(message)
            logger.info(message)

            # 保存最佳模型
            if val_metrics['loss'] < best_val_loss:
                best_val_loss = val_metrics['loss']
                timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
                best_model_path = MODEL_SAVE_DIR / f"best_model_{timestamp}.pt"
                torch.save(model.state_dict(), best_model_path)
                message = f"Epoch {epoch} - 新的最佳模型已保存: {best_model_path}"
                print(message)
                logger.info(message)
            else:
                message = f"Epoch {epoch} - 验证Loss {val_metrics['loss']:.4f} 不优于最佳Loss {best_val_loss:.4f}，不保存模型"
                print(message)
                logger.info(message)
        except Exception as e:
            print(f"验证过程中出现错误: {e}")
            import traceback
            traceback.print_exc()
            # 即使验证失败，也保存当前模型
            timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
            best_model_path = MODEL_SAVE_DIR / f"model_{timestamp}.pt"
            torch.save(model.state_dict(), best_model_path)
            message = f"Epoch {epoch} - 模型已保存（验证失败）: {best_model_path}"
            print(message)
            logger.info(message)
        
        # 只保存最佳模型，不保存每个epoch的模型

        epoch_time = (time.time() - epoch_start) / 60
        message = f"Epoch {epoch} 完成，耗时: {epoch_time:.2f}分钟"
        print(message)
        logger.info(message)

    total_time = (time.time() - start_time) / 3600
    message = f"训练完成! 总耗时: {total_time:.2f}小时"
    print(message)
    logger.info(message)
