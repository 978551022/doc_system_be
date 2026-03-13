from fastapi import APIRouter
from node.dependencies_18 import router as dependencies_router
from node.yield依赖项19 import router as yield_router
from node.oauth2 import router as oauth2_router
from node.jwt21 import router as jwt_router
from node.background_tasks22 import router as background_task_router
from node.httpbasic23 import router as httpbasic_router
from node.dataclass24 import router as dataclass_router
from node.templates25 import router as template_router
from node.websocket26 import router as websocket_router
from node.callback28 import router as callback_router
from node.base_request_grammar import router as base_request_grammar_router
from node.form_check import router as form_check_router
from node.upload_file import router as upload_file_router
from node.k_v_params_formt import router as k_v_params_formt_router
from node.query_params import router as query_params_router
from node.subscrip_return_model import router as subscrip_return_model_router
from node.user_profile import router as user_profile_router
from node.register import router as register_router
from subapi.document_router import router as document_router
from router.admin_router import router as admin_router


total_router = APIRouter()

total_router.include_router(dependencies_router)
total_router.include_router(yield_router)
total_router.include_router(oauth2_router)
total_router.include_router(jwt_router)
total_router.include_router(background_task_router)
total_router.include_router(httpbasic_router)
total_router.include_router(dataclass_router)
total_router.include_router(template_router)
total_router.include_router(websocket_router)
total_router.include_router(callback_router)
total_router.include_router(base_request_grammar_router)
total_router.include_router(form_check_router)
total_router.include_router(upload_file_router)
total_router.include_router(k_v_params_formt_router)
total_router.include_router(query_params_router)
total_router.include_router(subscrip_return_model_router)
total_router.include_router(user_profile_router, prefix="/users")
total_router.include_router(register_router, prefix="/users")
total_router.include_router(document_router)
total_router.include_router(admin_router, prefix="/admin", tags=["admin"])

