# GitHub Pages 纯演示部署说明（无后端 / 纯 Mock）

本说明用于将**纯前端 + 浏览器内 Mock** 的演示版本部署到 GitHub Pages，用户可在线上传文档、走完「数据接入 → 分析审核 → 导入 → 本体管理 → 开发者」全流程，**无需自建后端或 Docker**。

---

## 针对仓库 opslilyhuang/ontologyagent2 的步骤

**演示地址（推送并开启 Pages 后）**：  
**https://opslilyhuang.github.io/ontologyagent2/**

### 1. 推送代码到 ontologyagent2

在**本项目根目录**执行：

```bash
git remote add demo https://github.com/opslilyhuang/ontologyagent2.git
git push -u demo main
```

若当前分支是 `master`：

```bash
git push -u demo master
```

**若推送时提示要密码或鉴权失败**：GitHub 已不再支持用账号密码推送，需要用 **Personal Access Token（PAT）** 或 **SSH 密钥**。

- **方式 A：用 Token（HTTPS）**  
  1. 打开 [GitHub → Settings → Developer settings → Personal access tokens](https://github.com/settings/tokens)  
  2. **Generate new token (classic)**，勾选权限 **repo**（完整仓库权限）  
  3. 生成后复制 token（只显示一次，务必保存）  
  4. 推送时在「密码」处粘贴该 token，或配置凭据：  
     `git remote set-url demo https://你的token@github.com/opslilyhuang/ontologyagent2.git` 后再 `git push -u demo main`

- **方式 B：用 SSH（推荐，不用记 token）**  
  1. 若本机已有 SSH 公钥并已添加到 GitHub，可改用：  
     `git remote set-url demo git@github.com:opslilyhuang/ontologyagent2.git`  
  2. 再执行：`git push -u demo main`

### 2. 打开 Pages 权限（让页面能发布）

**不需要单独“打开 page 权限”的 token**，在仓库里设置一次即可：

1. 打开仓库：**https://github.com/opslilyhuang/ontologyagent2**
2. 顶部菜单点 **Settings**
3. 左侧点 **Pages**
4. 在 **Build and deployment** 里：
   - **Source** 选 **GitHub Actions**（不要选 “Deploy from a branch”）
5. 保存后，每次推送到 `main`/`master` 会触发 workflow，自动构建并发布到 Pages

### 3. 允许 workflow 部署到 Pages（首次可能要做一次）

若第一次推送后 Actions 里 workflow 报错“没有权限部署”：

1. 同一仓库 **Settings → Actions → General**
2. 拉到 **Workflow permissions**
3. 选 **Read and write permissions**
4. 点 **Save**
5. 回到 **Actions** 页，对失败的那次 run 点 **Re-run all jobs**，或再执行一次 `git push` 触发

### 4. 查看在线演示

- 部署成功后，访问：**https://opslilyhuang.github.io/ontologyagent2/**
- 首次部署约 1～2 分钟，可在 **Actions** 里看 workflow 是否跑绿

---

## 一、推送至新 Git 仓库（通用）

1. **在 GitHub 上新建仓库**（例如 `ontology-agent-demo`），不要勾选 “Add a README”（若已勾选可保留）。

2. **在本项目根目录添加新远程并推送**（将下面的 `YOUR_USERNAME`、`YOUR_REPO` 换成你的用户名和仓库名）：

   ```bash
   git remote add demo https://github.com/YOUR_USERNAME/YOUR_REPO.git
   git push -u demo main
   ```

   若当前分支是 `master`，则：

   ```bash
   git push -u demo master
   ```

3. **开启 GitHub Pages**

   - 进入仓库 **Settings → Pages**。
   - **Source** 选 **GitHub Actions**（不要选 “Deploy from a branch”）。
   - 保存后，每次推送到 `main`/`master` 会触发 `.github/workflows/deploy-pages.yml`，自动构建并发布到 Pages。

4. **查看在线地址**

   - 部署完成后，在仓库 **Settings → Pages** 中会显示页面地址，形如：  
     `https://YOUR_USERNAME.github.io/YOUR_REPO/`
   - 首次部署可能需要 1～2 分钟。

---

## 二、本地构建“演示版”（可选）

在本地构建与 Pages 一致的纯前端演示包（不连后端、用浏览器内 Mock）：

```bash
cd frontend
npm ci
npx msw init ./public --save
VITE_DEMO_MODE=true VITE_BASE_PATH=/你的仓库名/ npm run build
```

构建产物在 `frontend/dist`，用任意静态服务器打开即可（例如 `npx serve dist`）。若需与 Pages 一致，`VITE_BASE_PATH` 填 `/你的仓库名/`。

---

## 三、演示模式说明

- **构建时**：`VITE_DEMO_MODE=true` 时，前端会打包“演示模式”；页面加载后通过 **MSW（Mock Service Worker）** 拦截所有 `/api/v1/*` 请求，在浏览器内返回模拟数据，**不访问任何后端**。
- **效果**：上传文件、批量分析、分析审核、导入、本体管理、智能问答、开发者等页面均可操作，用于对外演示完整流程。
- **与真实后端并存**：同一套前端代码，不设 `VITE_DEMO_MODE` 时照常连真实后端或 Mock 后端（如 `python mock_backend.py`）；仅在使用 `build:pages` 或上述 `VITE_DEMO_MODE=true` 构建时启用“纯静态演示”。

---

## 四、若推送后 Actions 报错

- **未找到 `frontend/package-lock.json`**：在 `frontend` 目录执行一次 `npm install`，生成并提交 `package-lock.json`。
- **MSW 相关错误**：确认已执行 `npx msw init ./public --save` 并将 `public/mockServiceWorker.js` 纳入版本库（或由 CI 在构建前执行该命令，当前 workflow 已包含此步）。
- **Pages 打开空白**：检查仓库 **Settings → Pages** 中 “Source” 是否为 **GitHub Actions**，且 workflow 是否成功；再确认访问地址是否带仓库名路径，例如 `https://xxx.github.io/ontology-agent-demo/`（末尾斜杠可加可不加）。

---

## 五、总结

| 步骤           | 操作 |
|----------------|------|
| 新仓库         | GitHub 新建仓库，记下 `YOUR_USERNAME/YOUR_REPO` |
| 推送           | `git remote add demo <新仓库 URL>`，再 `git push -u demo main`（或 master） |
| 开启 Pages     | Settings → Pages → Source 选 **GitHub Actions** |
| 在线演示地址   | `https://YOUR_USERNAME.github.io/YOUR_REPO/` |

用户打开该地址即可在浏览器中完成上传、分析、导入、本体管理、开发者等全流程演示，无需自建后端或 Docker。
