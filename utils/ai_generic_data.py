from utils.llm_utils import chatmodel
from langchain_experimental.synthetic_data import create_data_generation_chain, DatasetGenerator
from pydantic import BaseModel, Field
from langchain.prompts import PromptTemplate
from langchain.prompts.few_shot import FewShotPromptTemplate
from langchain_core.prompts import ChatPromptTemplate

# 生成颜色数据示例
chain = create_data_generation_chain(chatmodel)

# 生成数据
result = chain({"fields": {"颜色": ["蓝色", "白色", "黑色"]}, "preferences": {'style': '像诗歌'}})
print(result)



# 生成结构化数据示例

# noinspection PyCompatibility
class MedicalBill(BaseModel):
    """
    医疗账单数据模型
    """
    id: str = Field(description="账单ID")
    patient_name: str = Field(description="患者姓名")
    doctor_name: str = Field(description="医生姓名")
    date: str = Field(description="账单日期")
    total_amount: float = Field(description="账单总金额")
    paid_amount: float = Field(description="已支付金额")
    due_amount: float = Field(description="待支付金额")
    payment_method: str = Field(description="支付方式")
    insurance_provider: str = Field(description="保险提供商")
    diagnosis_code: str = Field(description="诊断码")

# 使用DatasetGenerator生成结构化数据
bill_prompt = ChatPromptTemplate.from_template(
    """
    请生成一条医疗账单数据，包含以下字段：
    - id: 账单ID，格式为数字字符串
    - patient_name: 患者姓名，中文
    - doctor_name: 医生姓名，中文
    - date: 账单日期，格式为YYYY/MM/DD HH:MM:SS
    - total_amount: 账单总金额，浮点数
    - paid_amount: 已支付金额，浮点数
    - due_amount: 待支付金额，浮点数
    - payment_method: 支付方式，如医保、现金等
    - insurance_provider: 保险提供商，字符串
    - diagnosis_code: 诊断码，数字字符串
    
    请直接返回JSON格式数据，不要包含其他解释。
    """
)

# 创建数据生成链
bill_chain = create_data_generation_chain(chatmodel, prompt=bill_prompt)

# 调用链生成数据
bill_result = bill_chain({"fields": {}})
print(bill_result)
