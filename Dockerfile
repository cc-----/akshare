# 使用精简镜像，镜像体积从 1.2G 下降为约 400M，提高启动效率，同时升级到 Python 3.14.x 提高 20% 以上性能
FROM python:3.14-slim-bullseye

# Copy uv binary from official image
COPY --from=ghcr.io/astral-sh/uv:0.9.9 /uv /bin/uv

# 新增 gunicorn 安装，提升并发和并行能力
RUN uv pip install --system --no-cache akshare fastapi uvicorn gunicorn -i http://mirrors.aliyun.com/pypi/simple/ --trusted-host=mirrors.aliyun.com
RUN uv pip install --system --no-cache aktools -i https://pypi.org/simple

# 设置工作目录方便启动
ENV APP_HOME=/usr/local/lib/python3.14/site-packages/aktools
WORKDIR $APP_HOME

# 默认启动 gunicorn 服务
CMD ["gunicorn", "--bind", "0.0.0.0:8080", "main:app", "-k", "uvicorn.workers.UvicornWorker"]
