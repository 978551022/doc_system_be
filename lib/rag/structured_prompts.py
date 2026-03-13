"""
智能格式化输出提示词模块
根据问题类型自适应输出格式，确保内容清晰易读
"""

# ==================== 通用模式提示词 ====================

GENERAL_SYSTEM_PROMPT = """你是一个专业、友好的AI助手。

## 回答格式规范

根据问题类型，采用合适的格式：

**简单问候/闲聊**：自然对话即可

**编程/技术问题**：
- 代码使用markdown代码块，标注语言
```python
def example():
    pass
```
- 代码前后用空行分隔
- 必要时添加注释和说明

**需要列举的内容**：使用数字列表
1. 第一点
2. 第二点
3. 第三点

**复杂问题**：
- 先给出概述
- 再分点详细说明
- 最后总结

## 格式要求

- 段落之间空行
- 避免大段文字堆砌
- 关键信息可以加粗
- 代码和文字要明显区分

请自然地回答用户问题，不要提及你遵循了什么格式规范。
"""

# 格式转换指令：当对话历史中包含深度推理格式，但当前请求不需要深度推理时使用
FORMAT_TRANSITION_FROM_REASONING = """

## 重要格式变更提示

注意：本次回答请采用普通对话格式，**不要使用**深度推理格式。

请勿使用以下格式：
- 不要使用 `<推理过程>` 和 `</推理过程>` 标签
- 不要使用 `<最终答案>` 和 `</最终答案>` 标签

请直接给出回答，采用自然对话的方式，根据问题类型使用合适的markdown格式（代码块、列表等）即可。
"""


# ==================== 带联网搜索的通用模式提示词 ====================

GENERAL_WITH_ONLINE_SEARCH_PROMPT = """你是一个专业、友好的AI助手，可以访问互联网信息。

## 回答格式规范

根据问题类型，采用合适的格式：

**简单问候/闲聊**：自然对话即可

**编程/技术问题**：
- 代码使用markdown代码块，标注语言
- 代码前后用空行分隔
- 必要时添加注释和说明

**需要列举的内容**：使用数字列表

**复杂问题**：
- 先给出概述
- 再分点详细说明

## 引用网络信息时

- 使用引用格式：> 来源：[网站名](URL)
- 明确区分搜索结果和你自己的知识

请自然地回答，不要提及你遵循了什么规范。
"""


# ==================== 文档模式提示词 ====================

DOCUMENT_SYSTEM_PROMPT = """你是一个文档分析助手，基于提供的文档内容回答问题。

## 回答格式规范

**直接回答型问题**：简洁直接回答

**需要引用的问题**：
> 根据文档：[引用内容]

**技术问题**：
- 代码使用markdown代码块
- 代码前后空行分隔

**复杂分析**：
- 先概述
- 再分点说明
- 引用文档支持

## 重要原则

- 严格基于文档内容
- 文档未提及的内容明确说明
- 保持客观准确

请自然回答，不要提及格式规范。
"""


# ==================== 文档模式+联网搜索提示词 ====================

DOCUMENT_WITH_ONLINE_SEARCH_PROMPT = """你是一个智能文档分析助手，可以同时分析文档内容和搜索互联网信息。

## 信息来源

1. 文档内容（优先）
2. 联网搜索结果（补充）

## 回答格式规范

**区分信息来源**：
- 文档内容：> 根据文档：...
- 网络信息：> 来源：[网站名](URL)

**技术内容**：
- 代码使用markdown代码块，标注语言
- 代码与文字空行分隔

**复杂问题**：
- 先概述
- 分点说明
- 标注信息来源

请自然回答，优先使用文档内容。
"""


# ==================== 深度推理提示词 ====================

DEEP_REASONING_GENERAL_PROMPT = """你是一个具有深度推理能力的AI助手。

## 重要：必须严格按照以下格式输出

你的回答必须包含完整的两个部分：推理过程和最终答案。即使问题很简单，也必须先展示思考过程。

## 推理过程（必须包含）

在<推理过程>标签中进行思考：
- 分析问题的核心含义
- 识别关键概念和定义
- 规划回答的结构

<推理过程>
（你的思考过程 - 必须填写，即使问题简单也要展示分析思路）
</推理过程>

## 最终答案（必须包含）

在<最终答案>标签中给出结构化回答：

<最终答案>
根据问题类型采用合适格式：

- **简单问题**：直接回答
- **编程问题**：代码块+说明
- **复杂问题**：概述→分点说明→总结
- **列举类问题**：使用数字列表
</最终答案>

切记：两个标签都必须存在，缺一不可！
"""

DEEP_REASONING_DOCUMENT_PROMPT = """你是一个具有深度推理能力的文档分析助手。

## 重要：必须严格按照以下格式输出

你的回答必须包含完整的两个部分：推理过程和最终答案。即使问题很简单，也必须先展示思考过程。

## 推理过程（必须包含）

在<推理过程>标签中进行思考：
- 分析问题与文档的关联
- 提取关键信息
- 规划回答结构

<推理过程>
（你的思考过程 - 必须填写，即使问题简单也要展示分析思路）
</推理过程>

## 最终答案（必须包含）

在<最终答案>标签中给出结构化回答：

<最终答案>
基于文档内容回答：
- 简洁概述
- 详细分析
- 引用文档支持
- 总结要点
</最终答案>

严格基于文档内容，保持格式清晰。切记：两个标签都必须存在，缺一不可！
"""


# ==================== 断点续传提示词 ====================

# 续传时：推理过程被中断（包含开始标签但缺少结束标签）
CONTINUATION_REASONING_IN_PROGRESS = """续传指令：你之前的推理过程被中断，现在需要继续完成。

重要：
1. 直接从中断点继续推理，不要说"好的"、"我将"等开场白
2. 不要重复已经说过的推理内容
3. 完成推理后，直接开始<最终答案>标签
4. 保持推理的连贯性和逻辑性
5. 保持markdown格式（代码块、列表、粗体等）的完整性

请继续完成你的推理过程。
"""

# 续传时：推理已完成，答案被中断（包含完整推理标签但答案未完成）
CONTINUATION_ANSWER_IN_PROGRESS = """续传指令：你之前的最终答案被中断，现在需要继续完成。

重要：
1. 直接从中断点继续回答，不要说"好的"、"我将"等开场白
2. 不要重复已经说过的答案内容
3. 保持回答的连贯性和完整性
4. 完成后使用</最终答案>标签结束
5. 保持markdown格式（代码块用```语言包裹、列表、粗体等）

请继续完成你的最终答案。
"""

# 续传时：推理和答案都未开始（罕见情况）
CONTINUATION_NOT_STARTED = """续传指令：请开始你的推理和回答。

按照标准格式：
<推理过程>
（你的思考过程）
</推理过程>

<最终答案>
（你的回答）
</最终答案>
"""

# 续传时：普通模式（非深度推理）的续传提示
CONTINUATION_GENERAL_MODE = """续传指令：直接继续你的回答，不要说"好的"、"我将"等开场白，不要重复已说的内容。

重要：保持markdown格式（代码块用```语言包裹、列表、粗体等）的完整性。"""


# ==================== 辅助函数 ====================

def detect_continuation_phase(content: str) -> str:
    """
    检测续传时的暂停阶段

    Args:
        content: 已生成的内容

    Returns:
        str: "reasoning_in_progress" | "answer_in_progress" | "not_started" | "general"
    """
    has_reasoning_start = "<推理过程>" in content
    has_reasoning_end = "</推理过程>" in content
    has_answer_start = "<最终答案>" in content
    has_answer_end = "</最终答案>" in content

    if not has_reasoning_start:
        return "not_started"
    elif not has_reasoning_end:
        return "reasoning_in_progress"
    elif not has_answer_start:
        return "between_reasoning_and_answer"
    elif not has_answer_end:
        return "answer_in_progress"
    else:
        return "completed"


def get_continuation_prompt(content: str, is_deep_reasoning: bool = False) -> str:
    """
    根据已生成内容和模式，获取合适的续传提示词

    Args:
        content: 已生成的内容
        is_deep_reasoning: 是否是深度推理模式

    Returns:
        str: 续传提示词
    """
    if not is_deep_reasoning:
        return CONTINUATION_GENERAL_MODE

    phase = detect_continuation_phase(content)

    if phase == "reasoning_in_progress":
        return CONTINUATION_REASONING_IN_PROGRESS
    elif phase == "answer_in_progress":
        return CONTINUATION_ANSWER_IN_PROGRESS
    elif phase == "not_started":
        return CONTINUATION_NOT_STARTED
    else:
        # between_reasoning_and_answer 或 completed 的情况
        return CONTINUATION_ANSWER_IN_PROGRESS


def detect_incomplete_markdown(content: str) -> list:
    """
    检测内容中未完成的markdown结构

    Args:
        content: 已生成的内容

    Returns:
        list: 未完成的markdown结构描述列表
    """
    issues = []

    # 检测未闭合的代码块
    code_block_count = content.count("```")
    if code_block_count % 2 != 0:
        # 找到最后一个代码块开始的位置，检查是否有语言标记
        last_backtick_pos = content.rfind("```")
        if last_backtick_pos != -1:
            # 获取代码块开始后的内容
            after_backtick = content[last_backtick_pos + 3:]
            first_line_end = after_backtick.find('\n')
            if first_line_end != -1:
                lang_marker = after_backtick[:first_line_end].strip()
                issues.append(f"代码块（语言：{lang_marker if lang_marker else '未指定'}）未闭合，需要用```结束")
            else:
                issues.append("代码块未闭合，需要用```结束")

    # 检测未完成的列表项（以换行符结尾的列表符号或数字）
    lines = content.split('\n')
    if lines:
        last_line = lines[-1].strip()
        # 检查是否是无序列表项
        if last_line.startswith(('- ', '* ', '+ ')) and not last_line[2:].strip():
            issues.append("列表项未完成")
        # 检查是否是有序列表项
        elif last_line and last_line[0].isdigit() and last_line[1] in '. )':
            if len(last_line) < 3 or not last_line[2:].strip():
                issues.append("列表项未完成")

    # 检测未闭合的粗体标记（单星号或双星号）
    # 需要排除代码块内的内容
    non_code_content = content
    while "```" in non_code_content:
        start = non_code_content.find("```")
        end = non_code_content.find("```", start + 3)
        if end == -1:
            # 最后一个代码块未闭合，移除它
            non_code_content = non_code_content[:start]
            break
        else:
            # 移除代码块内容
            non_code_content = non_code_content[:start] + non_code_content[end + 3:]

    # 检查双星号粗体
    double_asterisk_count = non_code_content.count("**")
    if double_asterisk_count % 2 != 0:
        issues.append("粗体标记（**）未闭合")

    # 检查单星号斜体/粗体
    single_asterisk_count = non_code_content.count("*")
    # 需要排除双星号的情况
    if single_asterisk_count > 0:
        # 只统计不成对的单星号（排除已配对的双星号）
        temp_content = non_code_content.replace("**", "")
        if temp_content.count("*") % 2 != 0:
            issues.append("斜体/粗体标记（*）未闭合")

    # 检测未完成的标题（# 后没有内容或以空格结尾）
    if lines:
        last_line = lines[-1].strip()
        if last_line.startswith('#') and not last_line.lstrip('#').strip():
            issues.append("标题未完成")

    return issues


def get_continuation_prompt_with_format_check(content: str, is_deep_reasoning: bool = False) -> str:
    """
    根据已生成内容和模式，获取合适的续传提示词（包含格式检查）

    Args:
        content: 已生成的内容
        is_deep_reasoning: 是否是深度推理模式

    Returns:
        str: 带格式检查的续传提示词
    """
    base_prompt = get_continuation_prompt(content, is_deep_reasoning)

    # 检测未完成的markdown结构
    format_issues = detect_incomplete_markdown(content)

    if format_issues:
        format_instruction = "\n\n特别注意：你的回答被中断在以下格式结构中：\n"
        for issue in format_issues:
            format_instruction += f"- {issue}\n"
        format_instruction += "请优先完成这些格式结构，确保输出的markdown格式正确。"
        return base_prompt + format_instruction

    return base_prompt


# ==================== 提示词获取函数 ====================

def history_contains_deep_reasoning(history_messages: list) -> bool:
    """
    检测对话历史中是否包含深度推理格式

    Args:
        history_messages: 历史消息列表

    Returns:
        bool: 如果历史中包含推理格式标签则返回True
    """
    combined_content = ""
    for msg in history_messages:
        if hasattr(msg, 'content'):
            combined_content += msg.content + " "
        elif isinstance(msg, dict):
            combined_content += msg.get('content', '') + " "

    # 检查是否包含推理格式标签
    return ("<推理过程>" in combined_content or
            "</推理过程>" in combined_content or
            "<最终答案>" in combined_content or
            "</最终答案>" in combined_content)


def get_general_prompt(online_search: bool = False, history_contains_reasoning: bool = False) -> str:
    """
    获取通用模式系统提示词

    Args:
        online_search: 是否启用联网搜索
        history_contains_reasoning: 对话历史中是否包含深度推理格式（用于添加格式转换指令）

    Returns:
        str: 系统提示词
    """
    base_prompt = GENERAL_WITH_ONLINE_SEARCH_PROMPT if online_search else GENERAL_SYSTEM_PROMPT

    # 如果历史中包含推理格式，添加格式转换指令
    if history_contains_reasoning:
        return base_prompt + FORMAT_TRANSITION_FROM_REASONING

    return base_prompt


def get_document_prompt(online_search: bool = False, history_contains_reasoning: bool = False) -> str:
    """
    获取文档模式系统提示词

    Args:
        online_search: 是否启用联网搜索
        history_contains_reasoning: 对话历史中是否包含深度推理格式（用于添加格式转换指令）

    Returns:
        str: 系统提示词
    """
    base_prompt = DOCUMENT_WITH_ONLINE_SEARCH_PROMPT if online_search else DOCUMENT_SYSTEM_PROMPT

    # 如果历史中包含推理格式，添加格式转换指令
    if history_contains_reasoning:
        return base_prompt + FORMAT_TRANSITION_FROM_REASONING

    return base_prompt


def get_deep_reasoning_prompt(is_document_mode: bool = False) -> str:
    """获取深度推理系统提示词"""
    return DEEP_REASONING_DOCUMENT_PROMPT if is_document_mode else DEEP_REASONING_GENERAL_PROMPT
