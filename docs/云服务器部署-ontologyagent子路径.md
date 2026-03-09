# 云服务器部署说明（子路径 /ontologyagent）

应用部署在 **子路径 `/ontologyagent`** 下，访问地址为 `http://<服务器IP>/ontologyagent/`，**不影响同机 IP 根路径**的其他服务。

---

## 一、已做的配置（子路径）

1. **前端**
   - `vite.config.ts`：`base: '/ontologyagent/'`，打包后静态资源路径带前缀。
   - `main.tsx`：`BrowserRouter basename="/ontologyagent"`，前端路由均在 `/ontologyagent` 下。
   - `api.ts`：接口请求使用 `BASE_PATH + '/api/v1'`，即 `/ontologyagent/api/v1`。

2. **前端 Docker / Nginx**
   - 构建产物拷贝到容器内 `/usr/share/nginx/html/ontologyagent/`。
   - 容器内 Nginx：只处理 `/ontologyagent/`、`/ontologyagent/api/`、`/ontologyagent/health`，根路径 `/` 返回 404，不占用根。

3. **访问方式**
   - 前端页面：`http://59.110.21.174/ontologyagent/`
   - API：`http://59.110.21.174/ontologyagent/api/v1/...`

---

## 二、云服务器上 Nginx 反向代理（宿主机）— 一键应用

若 Docker 只暴露端口（如前端 3000、后端 8000），需在**宿主机**用 Nginx 把 `/ontologyagent` 转发到容器，且**不要**把子路径重定向到根路径。

**在服务器上进入项目目录后，执行一条命令即可完成（复制配置 + 重载 Nginx + 重建前端容器）：**

“项目目录” = 你在服务器上 clone 或上传本仓库的目录，常见例如：
- `/root/ontology-agent`
- `/home/ubuntu/ontology-agent`

先 SSH 登录，然后进入该目录（若不确定，可先 `find /root /home -name "docker-compose.yml" -path "*ontology*" 2>/dev/null` 找一下），再执行：

```bash
cd /root/ontology-agent   # 改成你机器上的实际路径
chmod +x deploy/apply-on-server.sh && ./deploy/apply-on-server.sh
```

脚本会：把 `deploy/nginx-ontologyagent.conf` 复制到 `/etc/nginx/conf.d/ontologyagent.conf`、执行 `nginx -t` 与 `systemctl reload nginx`、并执行 `docker compose build frontend && docker compose up -d frontend`。

若你已有监听 80 的 `server`（如其他站点），只需把下面这些 `location` 合并进该 `server {}`，不要重复 `listen 80`。也可直接使用仓库里的 `deploy/nginx-ontologyagent.conf` 作为独立站点配置。

```nginx
# 重要：不要对 /ontologyagent 做“重定向到根路径”的配置，否则子路径会跳转到 /

# 无尾斜杠的 /ontologyagent：直接代理到容器的 /ontologyagent/，避免被默认 location / 转到根
location = /ontologyagent {
    proxy_pass http://127.0.0.1:3000/ontologyagent/;
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
}

# 带尾斜杠的 /ontologyagent/：转发到前端容器
location /ontologyagent/ {
    proxy_pass http://127.0.0.1:3000/ontologyagent/;
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
}

location /ontologyagent/api/ {
    proxy_pass http://127.0.0.1:8000/api/;
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Prefix /ontologyagent;
}

location /ontologyagent/health {
    proxy_pass http://127.0.0.1:8000/health;
    proxy_set_header Host $host;
}
```

说明：
- 前端容器已监听 3000，且容器内已处理 `/ontologyagent/`，所以 `proxy_pass` 指向 `http://127.0.0.1:3000/ontologyagent/`。
- 若后端单独跑在 8000，则 `/ontologyagent/api/` 和 `/ontologyagent/health` 转到 8000，且后端收到的路径应为 `/api/`、`/health`（由上面 proxy_pass 去掉前缀即可）。

然后执行：

```bash
sudo nginx -t && sudo systemctl reload nginx
```

---

## 三、Docker Compose 部署（同一台机）

若前后端、数据库等都用 Docker Compose 起在同一台机：

1. 前端服务端口映射为 `3000:3000`，后端为 `8000:8000`。
2. 宿主机 Nginx 的 `proxy_pass` 中，前端用 `http://127.0.0.1:3000/ontologyagent/`，后端用 `http://127.0.0.1:8000`（并保证 `/ontologyagent/api/` 转成 `/api/`、`/ontologyagent/health` 转成 `/health`）。

这样用户只通过 `http://59.110.21.174/ontologyagent/` 访问，根路径 `http://59.110.21.174/` 不受影响。

---

## 四、Docker 拉取超时（国内服务器）

若执行 `docker compose build frontend` 时出现 `dial tcp ... i/o timeout` 或 `failed to resolve source metadata`，说明无法直连 Docker Hub，需配置**镜像加速**。

在服务器上执行（需 root）：

```bash
cd /root/ontologyagent   # 或你的项目路径
sudo bash deploy/docker-mirror.sh
```

脚本会向 `/etc/docker/daemon.json` 添加国内镜像（如 DaoCloud），并重启 Docker。完成后重新执行：

```bash
docker compose build frontend
docker compose up -d frontend
```

也可手动配置：新建或编辑 `/etc/docker/daemon.json`，加入：

```json
{
  "registry-mirrors": ["https://docker.m.daocloud.io"]
}
```

然后执行 `sudo systemctl restart docker`。

---

## 五、本地构建与验证

```bash
# 前端（带子路径构建）
cd frontend
npm run build

# 本地预览（会带 /ontologyagent/ 前缀）
npm run preview
```

浏览器访问提示的地址 + `/ontologyagent/` 即可确认子路径是否正常。
