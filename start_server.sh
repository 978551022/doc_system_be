#!/bin/bash

# start_app.sh - 启动 FastAPI 应用

# 虚拟环境配置
# 使用项目的虚拟环境
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV_PYTHON="$SCRIPT_DIR/fastapi_env/bin/python"
echo "使用虚拟环境Python: $VENV_PYTHON"

# 设置配置参数
APP="main:app"
HOST="0.0.0.0"
HTTPS_PORT=${HTTPS_PORT:-8002}
HTTP_PORT=${HTTP_PORT:-8000}
LOG_LEVEL="info"
RELOAD="--reload"
SSL_KEYFILE="/etc/ssl/fastapi_ssl_certs/key.pem"
SSL_CERTFILE="/etc/ssl/fastapi_ssl_certs/cert.pem"
SSL_KEYFILE_PASSWORD="/etc/ssl/fastapi_ssl_certs/csr.pem"

# 检查 SSL 文件是否存在
check_ssl_files() {
    if [ ! -f "$SSL_KEYFILE" ]; then
        echo "错误: SSL key.pem密钥文件不存在: $SSL_KEYFILE"
        exit 1
    fi
    if [ ! -f "$SSL_CERTFILE" ]; then
        echo "错误: SSL cert.pem证书文件不存在: $SSL_CERTFILE"
        exit 1
    fi
    echo "✓ SSL 文件检查通过"
}

# 主启动函数
start_server() {
    echo "启动 FastAPI 服务器..."
    echo "应用: $APP"
    echo "HTTP地址: $HOST:$HTTP_PORT"
    echo "HTTPS地址: $HOST:$HTTPS_PORT"
    echo "日志级别: $LOG_LEVEL"

    # 启动HTTP服务器
    $VENV_PYTHON -m uvicorn $APP \
        --host $HOST \
        --port $HTTP_PORT \
        --log-level $LOG_LEVEL \
        $RELOAD &
    HTTP_PID=$!
    echo "HTTP服务器启动，PID: $HTTP_PID"

    # 启动HTTPS服务器
    $VENV_PYTHON -m uvicorn $APP \
        --host $HOST \
        --port $HTTPS_PORT \
        --log-level $LOG_LEVEL \
        $RELOAD \
        --ssl-keyfile $SSL_KEYFILE \
        --ssl-certfile $SSL_CERTFILE &
    HTTPS_PID=$!
    echo "HTTPS服务器启动，PID: $HTTPS_PID"

    # 等待任何一个进程退出
    wait $HTTP_PID $HTTPS_PID
    exit $?
}

# 执行检查并启动
check_ssl_files
start_server