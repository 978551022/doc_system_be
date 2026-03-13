"""
简历解析模型
使用Qwen2.5作为基座模型进行因果语言建模训练
"""

import torch
import torch.nn as nn
from typing import Dict, Any, Optional, List, Tuple
import logging
from transformers import AutoTokenizer, AutoModelForCausalLM, PreTrainedModel

logger = logging.getLogger("app")


# 模型配置 - 使用更小的模型
MODEL_CONFIG = {
    "base_model": "Qwen/Qwen2.5-0.5B-Instruct",  # ~1GB，更小的模型
    "max_length": 512,  # 降低序列长度以减少内存
    "device": "cpu",  # 使用CPU以确保稳定性
    "dtype": torch.float32
}

# 系统提示词
SYSTEM_PROMPT = """你是一个专业的简历解析助手。你的任务是从简历文本中准确提取结构化信息，包括：
1. 基本信息：姓名、电话、邮箱、所在城市、年龄、工作年限、职位
2. 教育背景：学校、学位、专业、毕业年份
3. 工作经历：公司名称、职位、持续时间、工作描述、使用技能
4. 专业技能：技术栈列表
5. 项目经验：项目名称、角色、持续时间、技术栈、项目描述
6. 其他信息：期望薪资、证书、语言能力

请严格按以下JSON格式返回：
{
  "basic_info": {"name": "", "phone": "", "email": "", "city": "", "age": 0, "work_years": 0, "position": ""},
  "education": {"school": "", "degree": "", "major": "", "graduation_year": 0},
  "work_experiences": [],
  "skills": [],
  "projects": [],
  "other": {"salary_expectation": "", "certificates": [], "languages": []}
}

只返回JSON，不要其他文字。"""


class ResumeParserModel(nn.Module):
    """简历解析模型 - 包装Qwen2.5"""

    def __init__(
        self,
        model_name: str = MODEL_CONFIG["base_model"],
        max_length: int = MODEL_CONFIG["max_length"],
        device: str = MODEL_CONFIG["device"],
        dtype = MODEL_CONFIG["dtype"]
    ):
        super().__init__()
        self.model_name = model_name
        self.max_length = max_length
        self.device = device
        self.dtype = dtype

        logger.info(f"加载模型: {model_name}")

        # 加载tokenizer
        self.tokenizer = AutoTokenizer.from_pretrained(
            model_name,
            trust_remote_code=True
        )
        if self.tokenizer.pad_token is None:
            self.tokenizer.pad_token = self.tokenizer.eos_token
            self.tokenizer.pad_token_id = self.tokenizer.eos_token_id

        # 加载模型
        self.llm = AutoModelForCausalLM.from_pretrained(
            model_name,
            trust_remote_code=True,
            dtype=dtype,
            device_map=device if device != "cpu" else None,
            low_cpu_mem_usage=True
        )

        if device == "cpu":
            self.llm = self.llm.to(device)

        logger.info(f"模型加载完成，设备: {device}")

    def forward(self, input_ids, attention_mask=None, labels=None):
        """前向传播"""
        outputs = self.llm(
            input_ids=input_ids,
            attention_mask=attention_mask,
            labels=labels
        )
        return outputs

    def generate(self, input_ids, attention_mask=None, max_new_tokens=1024, temperature=0.1, do_sample=False):
        """生成推理"""
        outputs = self.llm.generate(
            input_ids=input_ids,
            attention_mask=attention_mask,
            max_new_tokens=max_new_tokens,
            temperature=temperature,
            do_sample=do_sample,
            pad_token_id=self.tokenizer.pad_token_id,
            eos_token_id=self.tokenizer.eos_token_id,
            repetition_penalty=1.1
        )
        return outputs

    @torch.no_grad()
    def parse_resume(self, resume_text: str) -> Dict[str, Any]:
        """
        解析简历文本

        Args:
            resume_text: 简历文本

        Returns:
            解析结果字典
        """
        # 构建提示
        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": f"请从以下简历文本中提取结构化信息：\n\n{resume_text}"}
        ]

        # 应用聊天模板
        prompt = self.tokenizer.apply_chat_template(
            messages,
            tokenize=False,
            add_generation_prompt=True
        )

        # 编码
        inputs = self.tokenizer(
            prompt,
            return_tensors="pt",
            truncation=True,
            max_length=self.max_length
        ).to(self.device)

        # 生成
        self.eval()
        outputs = self.generate(
            inputs["input_ids"],
            attention_mask=inputs["attention_mask"],
            max_new_tokens=512,
            temperature=0.1,
            do_sample=False
        )

        # 解码
        generated = self.tokenizer.decode(
            outputs[0][inputs["input_ids"].shape[1]:],
            skip_special_tokens=True
        )

        # 解析JSON
        import json
        try:
            # 提取JSON部分
            start = generated.find("{")
            end = generated.rfind("}")
            if start != -1 and end != -1 and end > start:
                json_str = generated[start:end+1]
                result = json.loads(json_str)
            else:
                result = {"raw_output": generated}
        except json.JSONDecodeError:
            result = {"raw_output": generated, "error": "JSON解析失败"}

        return result

    def prepare_training_batch(self, resume_texts: List[str], target_jsons: List[str]) -> Dict[str, torch.Tensor]:
        """
        准备训练批次

        Args:
            resume_texts: 简历文本列表
            target_jsons: 目标JSON列表

        Returns:
            批次数据字典
        """
        batch_encodings = {
            "input_ids": [],
            "attention_mask": [],
            "labels": []
        }

        for resume_text, target_json in zip(resume_texts, target_jsons):
            # 构建训练样本
            messages = [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": f"请从以下简历文本中提取结构化信息：\n\n{resume_text}"},
                {"role": "assistant", "content": target_json}
            ]

            # 应用聊天模板
            text = self.tokenizer.apply_chat_template(
                messages,
                tokenize=False,
                add_generation_prompt=False
            )

            # 编码
            encoded = self.tokenizer(
                text,
                truncation=True,
                max_length=self.max_length,
                padding="max_length",
                return_tensors=None
            )

            batch_encodings["input_ids"].append(encoded["input_ids"])
            batch_encodings["attention_mask"].append(encoded["attention_mask"])

            # labels：只计算assistant部分的损失
            # 找到assistant回复的开始位置
            prompt_template = self.tokenizer.apply_chat_template(
                [messages[0], messages[1]],
                tokenize=False,
                add_generation_prompt=True
            )
            prompt_length = len(self.tokenizer.encode(prompt_template))

            labels = encoded["input_ids"].copy()
            # 将prompt部分的label设为-100（忽略）
            for i in range(min(prompt_length, len(labels))):
                labels[i] = -100

            batch_encodings["labels"].append(labels)

        # 转换为tensor
        return {
            "input_ids": torch.tensor(batch_encodings["input_ids"], dtype=torch.long),
            "attention_mask": torch.tensor(batch_encodings["attention_mask"], dtype=torch.long),
            "labels": torch.tensor(batch_encodings["labels"], dtype=torch.long)
        }


def create_model(device: str = "mps") -> ResumeParserModel:
    """创建模型实例"""
    return ResumeParserModel(
        model_name=MODEL_CONFIG["base_model"],
        device=device,
        dtype=torch.float16 if device in ["mps", "cuda"] else torch.float32
    )


if __name__ == "__main__":
    # 测试模型
    model = create_model()
    print(f"模型参数量: {sum(p.numel() for p in model.parameters())/1e6:.1f}M")

    # 测试解析
    test_resume = """
姓名: 张三
电话: 13812345678
邮箱: zhangsan@qq.com
所在城市: 北京
年龄: 28

教育背景
清华大学 | 本科 | 计算机科学与技术 | 2018年毕业

工作经历
阿里巴巴 | Python后端工程师 | 3年
负责高并发系统开发

专业技能
后端: Python, Django, FastAPI, MySQL, Redis
    """
    result = model.parse_resume(test_resume)
    import json
    print(json.dumps(result, ensure_ascii=False, indent=2))
