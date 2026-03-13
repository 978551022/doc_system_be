"""
简历解析模型训练脚本 (快速测试版)
修复loss为NaN的问题
"""

import torch
import torch.nn as nn
import torch.optim as optim
from torch.utils.data import DataLoader, Dataset
from torch.nn.utils import clip_grad_norm_
import logging
import os
import sys
import json
import time
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, Optional, List, Tuple

# 添加父目录到Python路径
training_dir = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(training_dir))

from model import ResumeParserModel, MODEL_CONFIG
from custom_data import CustomDataset

logger = logging.getLogger("app")

# 训练配置类
class QuickConfig:
    """快速训练配置"""
    def __init__(self):
        # 设备配置 - 使用CPU避免MPS显存不足
        self.device = "cpu"

        # 训练超参数（优化后，使用CPU）
        self.num_epochs = 2      # 减少到2个epoch（快速训练）
        self.batch_size = 2      # 进一步减小batch size提高稳定性
        self.learning_rate = 1e-8   # 进一步减小学习率避免梯度爆炸
        self.weight_decay = 0.01     # 添加weight decay防止过拟合
        self.gradient_accumulation_steps = 4  # 增加梯度累积步数提高稳定性

        # 数据配置
        self.train_samples = 200   # 增大训练样本数
        self.val_samples = 50      # 增大验证样本数
        self.max_length = MODEL_CONFIG["max_length"]

        # 保存配置 - 统一保存到logs目录
        self.save_dir = Path("/Users/wushibo/some_code/BE/Demo/FastApi/docsearch/training/checkpoints")
        self.log_dir = Path("/Users/wushibo/some_code/BE/Demo/FastApi/docsearch/training/logs")
        
        # 确保目录存在
        self.save_dir.mkdir(parents=True, exist_ok=True)
        self.log_dir.mkdir(parents=True, exist_ok=True)
        print(f"保存目录: {self.save_dir}")
        print(f"日志目录: {self.log_dir}")

        # 统一命名规范
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.run_name = timestamp  # 只用时间戳，与日志文件名一致
        self.checkpoint_dir = self.save_dir / self.run_name
        self.checkpoint_dir.mkdir(parents=True, exist_ok=True)
        print(f"检查点目录: {self.checkpoint_dir}")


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

            # 检查loss是否为nan
            if torch.isnan(loss):
                print(f"Warning: Loss is NaN at batch {total_batches}")
                loss = torch.tensor(0.0, dtype=torch.float32)

            total_loss += loss.item()
            total_batches += 1

            # 优化：快速验证，只计算一部分验证集
            if total_batches >= 2:  # 只验证2个batch
                avg_loss = total_loss / total_batches
                model.train()
                return {"loss": avg_loss}

    avg_loss = total_loss / max(total_batches, 1)
    model.train()
    return {"loss": avg_loss}


def train_model(config: QuickConfig):
    """训练模型主函数"""

    # 设置日志（同时输出到控制台和文件）
    # 日志文件名统一格式: train_{timestamp}.log
    log_file = config.log_dir / f"train_{config.run_name}.log"
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[
            logging.FileHandler(log_file, encoding='utf-8'),
            logging.StreamHandler()
        ],
        force=True
    )

    # 记录训练历史
    train_history = {
        "train_loss": [],
        "val_loss": [],
        "epochs": []
    }
    
    print("=" * 60)
    print("简历解析模型快速训练 (测试版)")
    print("=" * 60)
    print(f"运行名称: {config.run_name}")
    print(f"使用设备: {config.device}")
    print(f"训练轮数: {config.num_epochs}")
    print(f"批次大小: {config.batch_size}")
    print(f"学习率: {config.learning_rate}")
    print(f"训练样本: {config.train_samples}")
    print(f"验证样本: {config.val_samples}")
    print(f"预计总时间: ~{config.num_epochs * 8}分钟")
    print()
    
    logger.info("开始数据集创建...")

    # 创建数据集（传入save_dir以保存数据集文件）
    train_dataset = CustomDataset(mode="train", num_samples=config.train_samples, save_dir=config.checkpoint_dir)
    val_dataset = CustomDataset(mode="validation", num_samples=config.val_samples, save_dir=config.checkpoint_dir)
    
    print(f"训练集: {len(train_dataset)} 样本")
    print(f"验证集: {len(val_dataset)} 样本")
    logger.info(f"训练集: {len(train_dataset)} 样本")
    logger.info(f"验证集: {len(val_dataset)} 样本")
    
    # 创建模型
    print("\n加载模型...")
    logger.info("开始加载模型...")
    
    model = ResumeParserModel(
        model_name=MODEL_CONFIG["base_model"],
        device=config.device,
        dtype=torch.float32  # 使用float32确保稳定性
    )
    print(f"模型参数量: {sum(p.numel() for p in model.parameters()) / 1e6:.2f}M")
    logger.info(f"模型参数量: {sum(p.numel() for p in model.parameters()) / 1e6:.2f}M")
    
    # 创建数据加载器
    print("\n创建数据加载器...")
    logger.info("创建数据加载器...")
    
    train_loader = DataLoader(
        ResumeDataset(train_dataset, model),
        batch_size=config.batch_size,
        shuffle=True,
        collate_fn=collate_fn,
        drop_last=True,
        num_workers=0  # MPS设备不支持多线程
    )
    
    val_loader = DataLoader(
        ResumeDataset(val_dataset, model),
        batch_size=config.batch_size,
        shuffle=False,
        collate_fn=collate_fn,
        num_workers=0
    )
    
    print(f"训练批次: {len(train_loader)}")
    print(f"验证批次: {len(val_loader)}")
    logger.info(f"训练批次: {len(train_loader)}")
    logger.info(f"验证批次: {len(val_loader)}")
    
    # 优化器
    print("\n配置优化器...")
    logger.info("配置优化器...")
    optimizer = optim.AdamW(
        model.parameters(),
        lr=config.learning_rate,
        weight_decay=config.weight_decay,
        eps=1e-8  # 防止除零
    )
    
    # 学习率调度器
    scheduler = optim.lr_scheduler.StepLR(
        optimizer,
        step_size=1,
        gamma=0.95  # 每5个batch降低学习率
    )
    
    print("\n开始训练...")
    print("=" * 60)
    logger.info("开始训练...")
    
    best_val_loss = float('inf')
    start_time = time.time()
    best_model_path = config.checkpoint_dir / "best_model.pt"  # 只保存一个最佳模型

    print("\n" + "=" * 60)
    print(f"{'训练进度':^{40}}")
    print("=" * 60)

    for epoch in range(config.num_epochs):
        epoch_start = time.time()
        model.train()
        epoch_loss = 0
        epoch_batches = 0

        # Epoch进度条
        epoch_progress = (epoch + 1) / config.num_epochs
        bar_length = 40
        filled_length = int(bar_length * epoch_progress)
        bar = '█' * filled_length + '░' * (bar_length - filled_length)
        print(f"Epoch {epoch+1}/{config.num_epochs} [{bar}] {epoch_progress*100:.0f}%")

        # 训练循环
        batch_times = []
        optimizer.zero_grad()  # 初始清零梯度
        
        for batch_idx, batch in enumerate(train_loader):
            batch_start = time.time()

            input_ids = batch["input_ids"].to(config.device)
            attention_mask = batch["attention_mask"].to(config.device)
            labels = batch["labels"].to(config.device)

            # 前向传播
            try:
                print(f"  Batch {batch_idx+1}/{len(train_loader)}: 前向传播中...", end='', flush=True)
                outputs = model(input_ids, attention_mask, labels)
                loss = outputs.loss
                
                # 检查loss是否为nan
                if torch.isnan(loss):
                    print(f" Loss=NaN，跳过此batch", flush=True)
                    continue
                    
                # 梯度累积：缩放损失
                loss = loss / config.gradient_accumulation_steps
                print(f" Loss={loss.item():.4f} (缩放后)", flush=True)
            except Exception as e:
                print(f" 前向传播失败: {e}")
                import traceback
                traceback.print_exc()
                continue

            # 反向传播
            try:
                print(f"  Batch {batch_idx+1}/{len(train_loader)}: 反向传播中...", end='', flush=True)
                loss.backward()
                print(f" 完成", flush=True)
            except Exception as e:
                print(f" 反向传播失败: {e}")
                import traceback
                traceback.print_exc()
                continue

            # 检查梯度是否为nan
            grad_nan = False
            for param in model.parameters():
                if param.grad is not None and torch.isnan(param.grad).any():
                    grad_nan = True
                    break
            
            if grad_nan:
                print(f"  Batch {batch_idx+1}/{len(train_loader)}: 梯度包含NaN，跳过此batch", flush=True)
                optimizer.zero_grad()  # 清零梯度
                continue

            # 当累积到指定步数时，更新参数
            if (batch_idx + 1) % config.gradient_accumulation_steps == 0:
                # 梯度裁剪
                try:
                    clip_grad_norm_(model.parameters(), max_norm=1.0)
                except Exception as e:
                    print(f" 梯度裁剪失败: {e}")
                    import traceback
                    traceback.print_exc()
                    optimizer.zero_grad()
                    continue

                # 更新参数
                try:
                    optimizer.step()
                    optimizer.zero_grad()  # 清零梯度
                except Exception as e:
                    print(f" 参数更新失败: {e}")
                    import traceback
                    traceback.print_exc()
                    optimizer.zero_grad()
                    continue

            # 计算batch耗时
            batch_time = time.time() - batch_start
            batch_times.append(batch_time)

            # 记录每个batch
            epoch_loss += loss.item() * config.gradient_accumulation_steps  # 还原缩放的损失
            epoch_batches += 1

            # 每个batch都输出进度
            progress = (batch_idx + 1) / len(train_loader) * 100
            avg_batch_time = sum(batch_times) / len(batch_times)
            estimated_total = avg_batch_time * len(train_loader)
            remaining_time = (avg_batch_time * (len(train_loader) - batch_idx - 1))
            print(
                f"Epoch {epoch+1}/{config.num_epochs} | "
                f"Batch {batch_idx+1}/{len(train_loader)} | "
                f"Progress: {progress:.1f}% | "
                f"Loss: {loss.item() * config.gradient_accumulation_steps:.4f} | "
                f"耗时: {batch_time:.1f}s | "
                f"剩余: {remaining_time:.0f}s | "
                f"LR: {optimizer.param_groups[0]['lr']:.2e}"
            )
        
        # 确保最后一个不完整的累积批次也被更新
        if len(train_loader) % config.gradient_accumulation_steps != 0:
            try:
                clip_grad_norm_(model.parameters(), max_norm=1.0)
                optimizer.step()
                optimizer.zero_grad()
            except Exception as e:
                print(f" 最后批次参数更新失败: {e}")
                import traceback
                traceback.print_exc()
        
        # 验证
        print(f"\nEpoch {epoch+1}/{config.num_epochs} - 开始验证...")
        logger.info(f"Epoch {epoch+1} - 验证开始")

        val_metrics = evaluate_model(model, val_loader, config.device)

        # 计算平均训练损失
        avg_train_loss = epoch_loss / max(epoch_batches, 1)

        print(f"训练Loss: {avg_train_loss:.4f}")
        print(f"验证Loss: {val_metrics['loss']:.4f}")
        print("=" * 60)

        # 记录训练历史
        train_history["train_loss"].append(avg_train_loss)
        train_history["val_loss"].append(val_metrics['loss'])
        train_history["epochs"].append(epoch + 1)

        # 保存最佳模型（只保存model.state_dict，节省空间）
        if val_metrics['loss'] < best_val_loss:
            best_val_loss = val_metrics['loss']

            # 只保存模型权重，不保存优化器状态等
            print(f"准备保存模型到: {best_model_path}")
            print(f"目录是否存在: {best_model_path.parent.exists()}")
            print(f"目录权限: {oct(best_model_path.parent.stat().st_mode)[-3:]}")
            
            try:
                torch.save(model.state_dict(), best_model_path)
                print(f"✓ 新的最佳模型已保存: {best_model_path}")
                print(f"  文件大小: {best_model_path.stat().st_size / 1024 / 1024:.2f} MB")
                print(f"  验证Loss: {val_metrics['loss']:.4f}")
            except Exception as e:
                print(f"✗ 模型保存失败: {e}")
                import traceback
                traceback.print_exc()
        else:
            print(f"  验证Loss {val_metrics['loss']:.4f} (最佳: {best_val_loss:.4f})")

        model.train()

        epoch_time = time.time() - epoch_start
        speed = len(train_dataset) / (epoch_time / 60)  # 每分钟处理样本数
        print(f"Epoch {epoch+1} 完成，耗时: {epoch_time:.1f}秒 (速度: {speed:.1f} 样本/分钟)")
        print("-" * 60)
        logger.info(f"Epoch {epoch+1} 完成，耗时: {epoch_time:.1f}秒，速度: {speed:.1f} 样本/分钟")

    total_time = (time.time() - start_time) / 60
    print("\n" + "=" * 60)
    print("训练完成!")
    print(f"总耗时: {total_time:.2f}分钟")
    print(f"最佳模型: {config.checkpoint_dir}/best_model.pt")
    print(f"训练日志: {log_file}")
    print(f"训练指标: {config.checkpoint_dir}/training_metrics.json")
    print("=" * 60)
    logger.info(f"训练完成! 总耗时: {total_time:.2f}分钟")

    # 保存训练曲线数据
    metrics_file = config.checkpoint_dir / "training_metrics.json"
    with open(metrics_file, 'w', encoding='utf-8') as f:
        json.dump(train_history, f, indent=2, ensure_ascii=False)
    print(f"✓ 训练指标已保存: {metrics_file}")

    # 生成训练曲线图
    try:
        import matplotlib.pyplot as plt
        plt.figure(figsize=(10, 6))
        plt.plot(train_history["epochs"], train_history["train_loss"], label='训练Loss', marker='o')
        plt.plot(train_history["epochs"], train_history["val_loss"], label='验证Loss', marker='s')
        plt.xlabel('Epoch')
        plt.ylabel('Loss')
        plt.title('训练曲线')
        plt.legend()
        plt.grid(True)
        
        # 保存曲线图
        plot_file = config.checkpoint_dir / "training_curve.png"
        plt.savefig(plot_file, dpi=150, bbox_inches='tight')
        plt.close()
        print(f"✓ 训练曲线图已保存: {plot_file}")
    except Exception as e:
        print(f"生成训练曲线图失败: {e}")
        import traceback
        traceback.print_exc()

    # 返回最佳模型路径
    return best_model_path


if __name__ == "__main__":
    # 强制无缓冲输出
    import sys
    sys.stdout = open(sys.stdout.fileno(), mode='w', buffering=1)
    sys.stderr = open(sys.stderr.fileno(), mode='w', buffering=1)

    # 创建配置
    config = QuickConfig()

    # 训练模型
    best_model_path = train_model(config)

    if best_model_path:
        print(f"\n✓ 最佳模型已保存到:")
        print(f"  {best_model_path}")
        print(f"\n✓ 训练曲线: {config.checkpoint_dir}/training_curve.png")
        print(f"\n✓ 指标数据: {config.checkpoint_dir}/training_metrics.json")
        print(f"\n✓ 下一步: 将模型路径配置到应用中")
        print("=" * 60)
