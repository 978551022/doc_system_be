from datetime import datetime
from typing import Union
import requests
import logging
from fastapi import APIRouter, FastAPI
from pydantic import BaseModel, HttpUrl

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

router = APIRouter()


class Invoice(BaseModel):
    id: str
    title: Union[str, None] = None
    customer: str
    total: float
    name: str
    publish_date: datetime
    readcount: int
    commentcount: int


class InvoiceEvent(BaseModel):
    description: str
    paid: bool



class InvoiceEventReceived(BaseModel):
    ok: bool


invoices_callback_router = APIRouter()


@invoices_callback_router.post(
    "{$callback_url}", response_model=InvoiceEventReceived
)
def invoice_notification(body: InvoiceEvent):
    """处理发票事件通知的回调函数"""
    logger.info(f"收到发票事件通知: {body}")
    return InvoiceEventReceived(ok=True)


@router.post("/invoices/", callbacks=invoices_callback_router.routes)
def create_invoice(invoice: Invoice, callback_url: Union[HttpUrl, None] = None):
    """
    Create an invoice.

    This will (let's imagine) let the API user (some external developer) create an
    invoice.

    And this path operation will:

    * Send the invoice to the client.
    * Collect the money from the client.
    * Send a notification back to the API user (the external developer), as a callback.
        * At this point is that the API will somehow send a POST request to the
            external API with the notification of the invoice event
            (e.g. "payment successful").
    """
    # 模拟创建发票逻辑
    logger.info(f"创建发票: {invoice}")
    
    # 如果提供了回调URL，发送回调通知
    if callback_url:
        try:
            # 构建回调URL，添加发票ID
            callback_endpoint = f"{callback_url}"
            logger.info(f"准备发送回调到: {callback_endpoint}")
            
            # 准备回调数据
            event_data = InvoiceEvent(
                # description=f"Invoice {invoice.id} created successfully",
                # paid=False,  # 模拟初始状态为未支付
                order=invoice.name,
                page_size=invoice.publish_date,
                page=invoice.readcount,
                comment=invoice.commentcount
            )

            # 发送POST请求到回调URL
            response = requests.post(
                callback_endpoint,
                json=event_data.dict(),
                headers={"Content-Type": "application/json"},
                timeout=5  # 设置超时时间
            )
            
            # 检查响应状态
            if response.status_code == 200:
                logger.info(f"回调发送成功: {response.text}")
            else:
                logger.warning(f"回调发送失败，状态码: {response.status_code}, 响应: {response.text}")
                
        except Exception as e:
            # 捕获所有可能的异常，确保主函数正常返回
            logger.error(f"发送回调时发生错误: {str(e)}")
    
    return {"msg": "Invoice received", "invoice_id": invoice.id, "callback_url": str(callback_url) if callback_url else None}
