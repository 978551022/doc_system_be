# 使用官方Python镜像作为基础镜像
FROM python:3.9-slim

WORKDIR /app

# 安装必要的系统依赖
RUN apt-get update && apt-get install -y \
    openssl \
    && rm -rf /var/lib/apt/lists/*

# 复制项目文件
COPY . .

# 升级pip并安装Python依赖
RUN pip install --upgrade pip && pip install --use-deprecated=legacy-resolver --resume-retries 10 -r requirements.txt

# 确保requests库被正确安装
RUN pip install requests

# 创建SSL证书目录并生成自签名证书
RUN mkdir -p /etc/ssl/fastapi_ssl_certs
RUN openssl req -x509 -newkey rsa:4096 -keyout /etc/ssl/fastapi_ssl_certs/key.pem -out /etc/ssl/fastapi_ssl_certs/cert.pem -days 365 -nodes -subj "/CN=localhost"
RUN touch /etc/ssl/fastapi_ssl_certs/csr.pem

# 创建日志目录
RUN mkdir -p logs/app

# 赋予启动脚本执行权限
RUN chmod +x start_server.sh
RUN chmod +x fix_pypika_import.py
RUN python fix_pypika_import.py

# 暴露端口
EXPOSE 8443
EXPOSE 8000

# 启动应用
CMD ["./start_server.sh"]
