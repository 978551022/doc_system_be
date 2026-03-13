"""
简历解析模型训练脚本 (优化版 v2)
改进点:
1. 工程化配置管理
2. 增加训练样本数量
3. 优化日志输出
4. 添加早停策略
5. 支持混合精度训练
6. 保存训练曲线
7. 模型性能评估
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
import matplotlib
matplotlib.use('Agg')  # 使用非交互式后端
import matplotlib.pyplot as plt

# 添加父目录到Python路径
training_dir = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(training_dir))

from model import ResumeParserModel, MODEL_CONFIG
from custom_data import CustomDataset

logger = logging.getLogger("app")

# 训练配置类
class TrainingConfig:
    """训练配置"""
    def __init__(self):
        # 设备配置
        self.device = "cpu"
        
        # 训练超参数
        self.num_epochs = 10  # 增加到10个epoch
        self.batch_size = 4  # 增加batch size到4
        self.learning_rate = 1e-5  # 降低学习率，避免震荡
        self.weight_decay = 0.01
        self.warmup_epochs = 1
        self.patience = 3  # 早停耐心值
        self.min_delta = 1e-4
        
        # 数据配置
        self.train_samples = 200  # 增加训练样本
        self.val_samples = 50    # 增加验证样本
        self.max_length = MODEL_CONFIG["max_length"]
        
        # 训练配置
        self.gradient_accumulation_steps = 2  # 梯度累积
        self.max_grad_norm = 1.0
        self.use_amp = True  # 混合精度训练
        
        # 保存配置
        self.save_dir = Path("/Users/wushibo/some_code/BE/Demo/FastApi/docsearch/training/checkpoints")
        self.log_dir = Path("/Users/wushibo/some_code/BE/Demo/FastApi/docsearch/training/logs")
        self.save_dir.mkdir(parents=True, exist_ok=True)
        self.log_dir.mkdir(parents=True, exist_ok=True)
        
        # 创建模型保存目录
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.run_name = f"resume_parser_{timestamp}"
        self.checkpoint_dir = self.save_dir / self.run_name
        self.checkpoint_dir.mkdir(parents=True, exist_ok=True)
        
        self.best_model_path = None
        self.global_step = 0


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


class EarlyStopping:
    """早停策略"""
    def __init__(self, patience: int = 3, min_delta: float = 0.0):
        self.patience = patience
        self.min_delta = min_delta
        self.counter = 0
        self.best_loss = None
        self.early_stop = False
    
    def __call__(self, val_loss: float) -> bool:
        if self.best_loss is None:
            self.best_loss = val_loss
            return False
        
        if val_loss < self.best_loss - self.min_delta:
            self.best_loss = val_loss
            self.counter = 0
        else:
            self.counter += 1
        
        if self.counter >= self.patience:
            self.early_stop = True
            return True
        return False


class TrainingMetrics:
    """训练指标跟踪"""
    def __init__(self):
        self.train_losses = []
        self.val_losses = []
        self.val_accuracies = []
        self.epochs = []
    
    def update(self, epoch: int, train_loss: float, val_loss: float, val_accuracy: float):
        self.epochs.append(epoch)
        self.train_losses.append(train_loss)
        self.val_losses.append(val_loss)
        self.val_accuracies.append(val_accuracy * 100)
    
    def save_plot(self, save_path: Path):
        """保存训练曲线"""
        fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 5))
        
        # 损失曲线
        ax1.plot(self.epochs, self.train_losses, 'b-', label='训练损失')
        ax1.plot(self.epochs, self.val_losses, 'r-', label='验证损失')
        ax1.set_xlabel('Epoch')
        ax1.set_ylabel('Loss')
        ax1.set_title('训练和验证损失曲线')
        ax1.legend()
        ax1.grid(True, alpha=0.3)
        
        # 准确率曲线
        ax2.plot(self.epochs, self.val_accuracies, 'g-', label='验证准确率')
        ax2.set_xlabel('Epoch')
        ax2.set_ylabel('Accuracy (%)')
        ax2.set_title('验证准确率曲线')
        ax2.legend()
        ax2.grid(True, alpha=0.3)
        
        plt.tight_layout()
        plt.savefig(save_path / "training_curves.png", dpi=150, bbox_inches='tight')
        plt.close()
        
        # 保存数据到文件
        metrics_file = save_path / "metrics.json"
        with open(metrics_file, 'w', encoding='utf-8') as f:
            json.dump({
                "epochs": self.epochs,
                "train_losses": self.train_losses,
                "val_losses": self.val_losses,
                "val_accuracies": self.val_accuracies,
                "best_val_loss": min(self.val_losses),
                "best_val_accuracy": max(self.val_accuracies)
            }, f, ensure_ascii=False, indent=2)


def evaluate_model(model, dataloader, device) -> Dict[str, float]:
    """在验证集上评估模型性能"""
    model.eval()
    total_loss = 0
    total_batches = 0
    all_predictions = []
    all_targets = []
    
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


def validate_format(model, dataloader, device, num_samples: int = 20) -> Dict[str, Any]:
    """验证生成格式正确性"""
    model.eval()
    valid_count = 0
    total_count = 0
    sample_count = 0
    
    with torch.no_grad():
        for batch in dataloader:
            batch_size = batch["input_ids"].shape[0]
            if sample_count >= num_samples:
                break
            
            for i in range(batch_size):
                if sample_count >= num_samples:
                    break
                
                # 解码输入获取原始简历文本
                input_ids = batch["input_ids"][i].to(device)
                attention_mask = batch["attention_mask"][i].to(device)
                
                # 生成预测
                outputs = model.generate(
                    input_ids.unsqueeze(0),
                    attention_mask=attention_mask.unsqueeze(0),
                    max_new_tokens=512,
                    do_sample=False
                )
                
                # 解码生成结果
                generated_text = model.tokenizer.decode(
                    outputs[0][input_ids.shape[1]:],
                    skip_special_tokens=True
                )
                
                # 检查输出是否包含有效的JSON结构
                required_keys = ["basic_info", "education", "work_experiences"]
                if all(key in generated_text for key in required_keys):
                    valid_count += 1
                total_count += 1
                sample_count += 1
    
    model.train()
    return {
        "accuracy": valid_count / max(total_count, 1),
        "valid_count": valid_count,
        "total_count": total_count
    }


def train_model(config: TrainingConfig):
    """训练模型主函数"""
    
    # 设置日志
    log_file = config.log_dir / f"{config.run_name}.log"
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[
            logging.FileHandler(log_file, encoding='utf-8'),
            logging.StreamHandler()
        ],
        force=True
    )
    
    logger.info("=" * 60)
    logger.info("简历解析模型训练开始")
    logger.info("=" * 60)
    logger.info(f"运行名称: {config.run_name}")
    logger.info(f"使用设备: {config.device}")
    logger.info(f"训练轮数: {config.num_epochs}")
    logger.info(f"批次大小: {config.batch_size}")
    logger.info(f"学习率: {config.learning_rate}")
    logger.info(f"梯度累积步数: {config.gradient_accumulation_steps}")
    logger.info(f"训练样本: {config.train_samples}")
    logger.info(f"验证样本: {config.val_samples}")
    logger.info(f"使用混合精度: {config.use_amp}")
    
    # 创建数据集
    logger.info("\n[1/5] 创建数据集...")
    train_dataset = CustomDataset(mode="train", num_samples=config.train_samples)
    val_dataset = CustomDataset(mode="validation", num_samples=config.val_samples)
    
    logger.info(f"训练集: {len(train_dataset)} 样本")
    logger.info(f"验证集: {len(val_dataset)} 样本")
    
    # 创建模型
    logger.info("\n[2/5] 加载模型...")
    model = ResumeParserModel(
        model_name=MODEL_CONFIG["base_model"],
        device=config.device,
        dtype=torch.float16 if config.use_amp and config.device != "cpu" else torch.float32
    )
    logger.info(f"模型参数量: {sum(p.numel() for p in model.parameters()) / 1e6:.2f}M")
    
    # 创建数据加载器
    logger.info("\n[3/5] 创建数据加载器...")
    train_loader = DataLoader(
        ResumeDataset(train_dataset, model),
        batch_size=config.batch_size,
        shuffle=True,
        collate_fn=collate_fn,
        drop_last=True,
        num_workers=0  # MPS设备不支持多线程，设为0
    )
    
    val_loader = DataLoader(
        ResumeDataset(val_dataset, model),
        batch_size=config.batch_size,
        shuffle=False,
        collate_fn=collate_fn,
        num_workers=0  # MPS设备不支持多线程，设为0
    )
    
    logger.info(f"训练批次: {len(train_loader)}")
    logger.info(f"验证批次: {len(val_loader)}")
    
    # 优化器
    logger.info("\n[4/5] 配置优化器...")
    optimizer = optim.AdamW(
        model.parameters(),
        lr=config.learning_rate,
        weight_decay=config.weight_decay
    )
    
    # 学习率调度器
    scheduler = optim.lr_scheduler.CosineAnnealingLR(
        optimizer,
        T_max=config.num_epochs * len(train_loader),
        eta_min=1e-7
    )
    
    # 早停策略
    early_stopping = EarlyStopping(patience=config.patience, min_delta=config.min_delta)
    
    # 训练指标跟踪
    metrics = TrainingMetrics()
    
    # 混合精度训练
    scaler = torch.cuda.amp.GradScaler() if config.use_amp and config.device == "cuda" else None
    
    # 开始训练
    logger.info("\n[5/5] 开始训练...")
    logger.info("=" * 60)
    
    best_val_loss = float('inf')
    global_step = 0
    start_time = time.time()
    
    for epoch in range(config.num_epochs):
        epoch_start = time.time()
        model.train()
        epoch_loss = 0
        epoch_batches = 0
        
        # 训练循环
        optimizer.zero_grad()
        
        for batch_idx, batch in enumerate(train_loader):
            input_ids = batch["input_ids"].to(config.device)
            attention_mask = batch["attention_mask"].to(config.device)
            labels = batch["labels"].to(config.device)
            
            # 混合精度训练
            if scaler:
                with torch.cuda.amp.autocast():
                    outputs = model(input_ids, attention_mask, labels)
                    loss = outputs.loss / config.gradient_accumulation_steps
                    scaler.scale(loss).backward()
            else:
                outputs = model(input_ids, attention_mask, labels)
                loss = outputs.loss / config.gradient_accumulation_steps
                loss.backward()
            
            # 梯度累积
            if (batch_idx + 1) % config.gradient_accumulation_steps == 0:
                if scaler:
                    scaler.unscale_(optimizer)
                    clip_grad_norm_(model.parameters(), max_norm=config.max_grad_norm)
                    scaler.step(optimizer)
                    scaler.update()
                else:
                    clip_grad_norm_(model.parameters(), max_norm=config.max_grad_norm)
                    optimizer.step()
                
                scheduler.step()
                optimizer.zero_grad()
                global_step += 1
            
            epoch_loss += loss.item() * config.gradient_accumulation_steps
            epoch_batches += 1
            
            # 每10个batch记录一次
            if (batch_idx + 1) % 10 == 0:
                current_lr = optimizer.param_groups[0]['lr']
                logger.info(
                    f"Epoch {epoch+1}/{config.num_epochs} | "
                    f"Batch {batch_idx+1}/{len(train_loader)} | "
                    f"Loss: {loss.item():.4f} | "
                    f"LR: {current_lr:.2e}"
                )
        
        # 验证
        logger.info(f"\nEpoch {epoch+1}/{config.num_epochs} - 开始验证...")
        model.eval()
        
        val_metrics = evaluate_model(model, val_loader, config.device)
        format_metrics = validate_format(model, val_loader, config.device, num_samples=20)
        
        # 更新指标
        metrics.update(
            epoch=epoch + 1,
            train_loss=epoch_loss / epoch_batches,
            val_loss=val_metrics['loss'],
            val_accuracy=format_metrics['accuracy']
        )
        
        # 保存最佳模型
        if val_metrics['loss'] < best_val_loss:
            best_val_loss = val_metrics['loss']
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            best_model_path = config.checkpoint_dir / f"best_model_{timestamp}.pt"
            
            torch.save({
                'epoch': epoch + 1,
                'model_state_dict': model.state_dict(),
                'optimizer_state_dict': optimizer.state_dict(),
                'loss': val_metrics['loss'],
                'accuracy': format_metrics['accuracy'],
                'config': {
                    'learning_rate': config.learning_rate,
                    'batch_size': config.batch_size,
                    'num_epochs': config.num_epochs
                }
            }, best_model_path)
            
            logger.info(f"✓ 新的最佳模型已保存: {best_model_path}")
            logger.info(f"  验证Loss: {val_metrics['loss']:.4f} | 格式准确率: {format_metrics['accuracy']:.2%}")
        else:
            logger.info(f"  验证Loss {val_metrics['loss']:.4f} (最佳: {best_val_loss:.4f})")
        
        model.train()
        
        # 早停检查
        if early_stopping(val_metrics['loss']):
            logger.info(f"\n早停触发：{config.patience}个epoch未改善")
            logger.info(f"最佳验证Loss: {best_val_loss:.4f}")
            break
        
        epoch_time = time.time() - epoch_start
        logger.info(f"Epoch {epoch+1} 完成，耗时: {epoch_time:.1f}秒")
        logger.info("-" * 60)
    
    # 保存训练曲线
    logger.info(f"\n保存训练曲线到: {config.checkpoint_dir}/training_curves.png")
    metrics.save_plot(config.checkpoint_dir)
    
    # 加载最佳模型进行最终评估
    logger.info("\n加载最佳模型进行最终评估...")
    if config.best_model_path and config.best_model_path.exists():
        checkpoint = torch.load(config.best_model_path, map_location=config.device)
        model.load_state_dict(checkpoint['model_state_dict'])
        logger.info(f"使用模型: {config.best_model_path}")
        logger.info(f"  Epoch: {checkpoint['epoch']} | Loss: {checkpoint['loss']:.4f} | Accuracy: {checkpoint['accuracy']:.2%}")
    
    # 最终验证
    logger.info("\n执行最终格式验证...")
    final_format_metrics = validate_format(model, val_loader, config.device, num_samples=50)
    logger.info(f"最终格式准确率: {final_format_metrics['accuracy']:.2%} ({final_format_metrics['valid_count']}/{final_format_metrics['total_count']})")
    
    total_time = (time.time() - start_time) / 60
    logger.info("=" * 60)
    logger.info("训练完成!")
    logger.info(f"总耗时: {total_time:.2f}分钟")
    logger.info(f"最佳模型: {config.checkpoint_dir}")
    logger.info(f"训练日志: {log_file}")
    logger.info("=" * 60)
    
    # 返回最佳模型路径
    return config.best_model_path


if __name__ == "__main__":
    # 创建配置
    config = TrainingConfig()
    
    # 训练模型
    best_model_path = train_model(config)
    
    if best_model_path:
        print(f"\n{'='*60}")
        print("训练完成!")
        print(f"{'='*60}")
        print(f"\n✓ 最佳模型已保存到:")
        print(f"  {best_model_path}")
        print(f"\n✓ 训练曲线已保存到:")
        print(f"  {best_model_path.parent}/training_curves.png")
        print(f"\n✓ 指标数据已保存到:")
        print(f"  {best_model_path.parent}/metrics.json")
        print(f"\n✓ 下一步: 将模型路径配置到应用中")
        print(f"{'='*60}")
