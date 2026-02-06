# Open WebUI 自动部署脚本使用说明

## 脚本清单

本目录包含完整的自动化部署脚本套件：

### Linux/Mac 脚本（在NAS上运行）
- **install.sh** - 一键部署脚本，自动配置并启动Open WebUI
- **manage.sh** - 容器管理脚本，提供完整的生命周期管理

### Windows 脚本（在Windows电脑上远程操作NAS）
- **install.bat** - 通过SSH远程部署到NAS
- **manage.bat** - 通过SSH远程管理NAS上的服务

---

## 快速开始

### 方案A：在NAS上直接部署（推荐）

#### 1. 将脚本上传到NAS

```bash
# 方法1：使用SCP上传
scp scripts/claude-deploy/install.sh your_nas_user@NAS_IP:~/
scp scripts/claude-deploy/manage.sh your_nas_user@NAS_IP:~/

# 方法2：直接在NAS上下载
# 在NAS SSH中执行：
wget https://your-repo/scripts/claude-deploy/install.sh
wget https://your-repo/scripts/claude-deploy/manage.sh
```

#### 2. 添加执行权限

```bash
chmod +x install.sh manage.sh
```

#### 3. 运行安装脚本

```bash
./install.sh
```

脚本会自动：
- ✅ 检查Docker环境
- ✅ 询问并配置API Key
- ✅ 下载Open WebUI镜像
- ✅ 创建并启动容器
- ✅ 显示访问地址

#### 4. 访问Web界面

在浏览器中打开：
- 本地访问：`http://localhost:3000`
- 局域网访问：`http://NAS_IP:3000`

---

### 方案B：从Windows电脑远程部署

#### 1. 打开命令提示符或PowerShell

#### 2. 进入脚本目录

```cmd
cd C:\Users\YourUsername\project-name\scripts\claude-deploy
```

#### 3. 运行安装脚本

```cmd
install.bat
```

按提示输入：
- NAS IP地址（如：192.168.1.100）
- SSH用户名（默认：fnas）
- SSH端口（默认：22）
- Anthropic API Key

#### 4. 等待部署完成

脚本会自动通过SSH连接NAS并完成部署。

---

## 管理命令

### Linux/Mac 版本（在NAS上运行）

```bash
# 进入脚本目录
cd ~/claude-webui

# 或者使用manage.sh（放在任何位置）
./manage.sh [命令]
```

**可用命令：**

| 命令 | 说明 | 示例 |
|-----|------|-----|
| `start` | 启动服务 | `./manage.sh start` |
| `stop` | 停止服务 | `./manage.sh stop` |
| `restart` | 重启服务 | `./manage.sh restart` |
| `status` | 查看状态 | `./manage.sh status` |
| `logs` | 查看日志 | `./manage.sh logs` |
| `update` | 更新版本 | `./manage.sh update` |
| `port` | 修改端口 | `./manage.sh port` |
| `apikey` | 修改API Key | `./manage.sh apikey` |
| `access` | 显示访问地址 | `./manage.sh access` |
| `backup` | 备份数据 | `./manage.sh backup` |
| `restore` | 恢复数据 | `./manage.sh restore` |
| `clean` | 清理所有数据 | `./manage.sh clean` |
| `help` | 显示帮助 | `./manage.sh help` |

**示例操作：**

```bash
# 查看运行状态
./manage.sh status

# 查看实时日志
./manage.sh logs

# 备份数据
./manage.sh backup

# 更新到最新版本
./manage.sh update
```

### Windows 版本（远程管理）

```cmd
cd C:\Users\YourUsername\project-name\scripts\claude-deploy
```

**首次使用需要配置：**

```cmd
manage.bat config
```

**可用命令：**

| 命令 | 说明 |
|-----|------|
| `manage.bat status` | 查看NAS上服务状态 |
| `manage.bat start` | 启动服务 |
| `manage.bat stop` | 停止服务 |
| `manage.bat restart` | 重启服务 |
| `manage.bat logs` | 查看日志 |
| `manage.bat update` | 更新服务 |
| `manage.bat access` | 显示访问地址 |
| `manage.bat shell` | 进入NAS SSH |
| `manage.bat config` | 重新配置NAS信息 |

---

## 安装目录结构

部署完成后的目录结构：

```
~/claude-webui/                    # 安装目录
├── docker-compose.yml             # Docker配置文件
├── data/                          # 数据目录
│   ├── db/                        # 数据库
│   └── storage/                   # 文件存储
├── access-info.txt                # 访问信息
├── manage.sh                      # 管理脚本（如复制到此）
└── docker-compose.yml.backup.*    # 配置备份
```

---

## 飞牛OS远程访问配置

### 方法1：使用飞牛官方App（推荐）

1. **手机安装飞牛App**
2. **登录NAS账号**
3. **打开远程访问**
4. **在浏览器中输入**：`http://localhost:3000`
   - 或：`http://NAS_IP:3000`

### 方法2：使用Tailscale（零配置）

#### 在NAS上：

```bash
# 安装Tailscale
curl -fsSL https://tailscale.com/install.sh | sh

# 启动
sudo tailscale up

# 查看Tailscale IP
tailscale ip -4
```

#### 在手机上：

1. 安装 Tailscale App
2. 登录同一账号
3. 浏览器访问：`http://NAS_Tailscale_IP:3000`

### 方法3：使用Cloudflare Tunnel（需要域名）

参考完整指南：`docs/安卓远程访问NAS中的Claude指南.md`

---

## API Key申请指南

### 1. 注册Anthropic账号

访问：https://console.anthropic.com/

### 2. 创建API Key

1. 登录后，点击左侧菜单 **"API Keys"**
2. 点击 **"Create Key"**
3. 复制Key（格式：`sk-ant-xxxxx`）
4. **妥善保管**，只显示一次！

### 3. 设置使用限额（可选但推荐）

1. 进入 **"Billing"** → **"Usage Limits"**
2. 设置每月最大金额（如 $10）
3. 设置单日最大金额（如 $1）

### 4. 费用说明

- Claude Sonnet 3.5: $3/百万输入, $15/百万输出
- Claude Haiku 3.5: $1/百万输入, $5/百万输出
- 新用户通常有免费额度（$5-25不等）

---

## 常见问题

### Q1: 安装脚本提示权限不足？

```bash
chmod +x install.sh manage.sh
./install.sh
```

### Q2: 端口3000被占用怎么办？

```bash
# 使用manage.sh修改端口
./manage.sh port
# 输入新端口，如8080
```

### Q3: 忘记API Key怎么办？

```bash
# 使用manage.sh重新配置
./manage.sh apikey
# 输入新的API Key
./manage.sh restart
```

### Q4: 如何备份数据？

```bash
# 自动备份到 ~/claude-webui-backups/
./manage.sh backup
```

### Q5: 如何更新到最新版本？

```bash
# 自动拉取最新镜像并重启
./manage.sh update
```

### Q6: 手机无法访问？

检查清单：
1. ✅ NAS和手机在同一网络
2. ✅ 容器正在运行：`./manage.sh status`
3. ✅ 防火墙允许端口访问
4. ✅ 使用正确的IP地址

查看容器日志：
```bash
./manage.sh logs
```

### Q7: 飞牛远程App打不开？

尝试以下方法：
1. 检查飞牛远程是否正常登录
2. 尝试使用局域网IP访问
3. 配置Tailscale或Cloudflare Tunnel

---

## 高级配置

### 修改默认模型

编辑 `docker-compose.yml`：

```yaml
environment:
  - DEFAULT_MODELS=claude-sonnet-4-20250514,claude-3-5-sonnet-20241022,claude-3-haiku-20240307
```

重启：
```bash
./manage.sh restart
```

### 启用更多功能

编辑 `docker-compose.yml`，添加：

```yaml
environment:
  - ENABLE_IMAGE_GENERATION=true       # 启用图片生成
  - ENABLE_CODE_INTERPRETER=true       # 启用代码执行
  - WEBUI_NAME=我的Claude              # 自定义名称
```

### 配置HTTPS

使用Nginx反向代理（高级用户）：

```nginx
server {
    listen 443 ssl;
    server_name your-domain.com;

    ssl_certificate /path/to/cert.pem;
    ssl_certificate_key /path/to/key.pem;

    location / {
        proxy_pass http://localhost:3000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
    }
}
```

---

## 卸载指南

### 完全卸载

```bash
# 停止并删除容器
cd ~/claude-webui
docker compose down -v

# 删除数据目录
rm -rf ~/claude-webui
rm -rf ~/claude-webui-backups

# 删除脚本（可选）
rm ~/install.sh
rm ~/manage.sh
```

### 仅删除数据，保留容器

```bash
./manage.sh clean
```

---

## 技术支持

如遇问题，请检查：

1. **Docker日志**
   ```bash
   docker logs claude-webui
   ```

2. **系统日志**
   ```bash
   journalctl -u docker -f
   ```

3. **资源使用**
   ```bash
   docker stats claude-webui
   ```

---

## 更新日志

### v1.0.0 (2025-02-06)
- ✅ 初始版本
- ✅ 支持一键部署
- ✅ 完整的管理功能
- ✅ 跨平台支持（Linux/Mac/Windows）
- ✅ 备份恢复功能
- ✅ API Key管理

---

## 相关文档

- [安卓远程访问NAS中的Claude指南](../安卓远程访问NAS中的Claude指南.md)
- [Open WebUI官方文档](https://docs.openwebui.com/)
- [Anthropic API文档](https://docs.anthropic.com/)
