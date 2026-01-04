# Celery `app.control.revoke` 测试项目（Redis broker/result）

这个小项目用于验证 Celery 的 `app.control.revoke()` 行为：

- broker：Redis
- result backend：Redis
- 任务：用 `sleep` 循环模拟长耗时任务（会周期性更新 `PROGRESS` 状态）

## 依赖

- Python 3.10+（示例环境：Python 3.12）
- Redis（推荐用 Docker 启动）

## 1. 启动 Redis

方式 A：Docker Compose（推荐）

```bash
docker compose up -d
```

方式 B：本机 Redis

确保本机有 Redis，并监听在 `localhost:6379`。

> 如需自定义地址，可设置环境变量：  
> `CELERY_BROKER_URL`（默认 `redis://localhost:6379/0`）  
> `CELERY_RESULT_BACKEND`（默认 `redis://localhost:6379/1`）

## 2. 安装依赖

建议使用虚拟环境：

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -U pip
python -m pip install -r requirements.txt
```

后续命令默认都在已激活的虚拟环境里执行（`python` 指向 `.venv`）。

## 3. 启动 Celery Worker

开启一个终端运行（保持不退出）：

```bash
celery -A celery_app worker -l INFO --concurrency=1 --pool=prefork
```

- `--concurrency=1`：方便演示“撤销排队中的任务”
- `--pool=prefork`：演示 `--terminate` 终止正在执行的任务（不建议用 `solo` 池做 terminate 演示）

## 4. 场景 A：撤销正在执行的任务（terminate=True）

终端 2 提交一个长任务：

```bash
python client.py submit --seconds 60
```

会输出一个 `task_id`，例如 `a1b2c3...`。

等待 worker 日志里看到任务开始执行后，撤销并终止：

```bash
python client.py revoke --id a1b2c3 --terminate --signal SIGTERM
```

查看任务状态（轮询 20 秒）：

```bash
python client.py status --id a1b2c3 --watch --timeout 20
```

说明：

- 你通常会在 worker 日志里看到任务被终止/worker 子进程被杀掉的输出。
- result backend 里该任务最终可能显示为 `REVOKED`，也可能显示为 `FAILURE`（例如 `WorkerLostError`），这取决于 Celery 版本/worker pool/信号等；关键验证点是 revoke 控制命令生效。

## 5. 场景 B：撤销排队中的任务（terminate=False）

保持 worker 仍然是 `--concurrency=1`，这样第二个任务会先进入队列等待。

提交两个任务：

```bash
python client.py submit --seconds 30 --count 2
```

会输出两个 `task_id`，把第二个记为 `id2`，然后立刻撤销它：

```bash
python client.py revoke --id id2
```

验证方式：

- 看 worker 日志：第一个任务执行完后，第二个任务应被丢弃（不会真正跑完）。
- 或用 inspect 查看 worker 当前的 revoked/active/reserved 等信息：

```bash
python client.py inspect --ping --active --reserved --revoked
```

说明：

- 对“尚未开始执行”的任务，撤销后可能在 result backend 里仍显示 `PENDING`（因为任务从未真正执行到写结果的阶段）；关键验证点同样是 worker 已忽略该 `task_id`。

## 6. 清理

如果用 Docker Compose 启动 Redis：

```bash
docker compose down
```

## 文件说明

- `celery_app.py`：Celery app（Redis broker/backend）
- `tasks.py`：`tasks.sleeper` 任务（循环 `sleep` 并更新 `PROGRESS`）
- `client.py`：提交任务 / revoke / 查询状态 / inspect 的命令行工具
