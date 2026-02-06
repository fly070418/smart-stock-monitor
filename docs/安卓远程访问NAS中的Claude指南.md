# 安卓手机远程访问NAS中的Claude完整指南

## 概述

本指南将帮助您在飞牛OS NAS上部署Claude，并通过安卓手机实现远程访问。

---

## 第一步：检查网络环境

### 1.1 检查是否有公网IP

在NAS的SSH终端或终端中执行：

```bash
# 查看WAN IP
curl ip.sb
curl ifconfig.me
curl ipinfo.io/ip

# 查看局域网IP
ip addr show
# 或
ifconfig
```

**判断方法：**
- 如果显示的IP是 `100.x.x.x`、`10.x.x.x`、`192.168.x.x` 或 `172.16-31.x.x` → **无公网IP**
- 如果显示的是其他IP地址 → **可能有公网IP**

### 1.2 路由器设置（如果有公网IP）

登录路由器管理界面，配置端口转发：

| 服务名称 | 外部端口 | 内部IP | 内部端口 | 协议 |
|---------|---------|--------|---------|-----|
| SSH | 2222 | NAS_IP | 22 | TCP |
| HTTP | 8080 | NAS_IP | 8080 | TCP |
| HTTPS | 8443 | NAS_IP | 8443 | TCP |

---

## 第二步：在飞牛OS上部署Claude

### 2.1 安装Docker（如果未安装）

飞牛OS通常已内置Docker，在应用中心搜索"Docker"并安装。

### 2.2 方案A：部署Claude Code CLI（推荐）

创建 `docker-compose.yml`：

```yaml
version: '3.8'
services:
  claude-code:
    image: node:20-slim
    container_name: claude-code
    restart: unless-stopped
    working_dir: /workspace
    volumes:
      - ./workspace:/workspace
      - /home/fnas/.config:/root/.config
    environment:
      - TERM=xterm-256color
    ports:
      - "2222:22"  # SSH端口
    command: tail -f /dev/null
    # 进入容器后安装 npm install -g @anthropic-ai/claude-code
```

启动容器：
```bash
docker-compose up -d
```

进入容器并安装Claude Code：
```bash
docker exec -it claude-code bash
npm install -g @anthropic-ai/claude-code
claude --version
```

配置API Key：
```bash
claude
# 按提示登录或输入API Key
```

### 2.3 方案B：部署Web版Claude界面（Open WebUI）

创建 `docker-compose.yml`：

```yaml
version: '3.8'
services:
  open-webui:
    image: ghcr.io/open-webui/open-webui:main
    container_name: open-webui
    restart: unless-stopped
    ports:
      - "8080:8080"
    environment:
      - ANTHROPIC_API_KEY=your_api_key_here
      - ENABLE_OLLAMA=false
      - ENABLE_OPENAI_API=true
    volumes:
      - ./data:/app/backend/data
```

启动：
```bash
docker-compose up -d
```

访问：`http://NAS_IP:8080`

---

## 第三步：配置远程访问

### 3.1 方案A：有公网IP - 直接端口映射

在路由器配置端口转发后，直接访问：
- SSH: `ssh -p 2222 你的公网IP`
- Web: `http://你的公网IP:8080`

### 3.2 方案B：无公网IP - 内网穿透（推荐）

#### 选项1：使用 Cloudflare Tunnel（免费、稳定）

1. 在NAS上安装 cloudflared：

```bash
# 下载
wget https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-amd64.deb
dpkg -i cloudflared-linux-amd64.deb

# 或使用Docker
docker run -d --name cloudflared --restart=always \
  -v ~/.cloudflared:/home/cloudflared/.cloudflared \
  cloudflare/cloudflared:latest tunnel --no-autoupdate run
```

2. 登录Cloudflare并授权：
```bash
cloudflared tunnel login
```

3. 创建隧道：
```bash
cloudflared tunnel create nas-tunnel
```

4. 配置 `~/.cloudflared/config.yml`：
```yaml
tunnel: YOUR_TUNNEL_ID
credentials-file: /home/cloudflared/.cloudflared/YOUR_TUNNEL_ID.json

ingress:
  - hostname: nas.yourdomain.com
    service: http://localhost:8080
  - hostname: ssh.nas.yourdomain.com
    service: ssh://localhost:22
  - service: http_status:404
```

5. 启动隧道：
```bash
cloudflared tunnel run nas-tunnel
```

#### 选项2：使用 frp（需要有自己的服务器）

在NAS（客户端）配置 `frpc.ini`：
```ini
[common]
server_addr = 你的服务器IP
server_port = 7000
token = your_token

[ssh]
type = tcp
local_ip = 127.0.0.1
local_port = 22
remote_port = 6000

[web]
type = http
local_ip = 127.0.0.1
local_port = 8080
custom_domains = nas.yourdomain.com
```

启动：
```bash
./frpc -c frpc.ini
```

#### 选项3：使用 Tailscale（最简单、零配置）

在NAS上：
```bash
# 安装Tailscale
curl -fsSL https://tailscale.com/install.sh | sh

# 启动
tailscale up

# 查看IP
tailscale ip -4
```

在安卓手机上：
1. 安装 Tailscale App
2. 登录同一账号
3. 直接访问 NAS的Tailscale IP

---

## 第四步：安卓手机访问方式

### 4.1 浏览器访问（推荐Web界面）

**使用Cloudflare Tunnel/Tailscale：**

1. 安卓浏览器访问：
   - Cloudflare: `https://nas.yourdomain.com`
   - Tailscale: `http://NAS_Tailscale_IP:8080`

2. 添加到主屏幕（类似App体验）：
   - Chrome: 菜单 → "添加到主屏幕"
   - Firefox: 菜单 → "页面" → "快捷方式"

### 4.2 SSH终端访问（推荐Claude Code CLI）

**安装Termius（推荐，支持同步）：**

1. Play商店搜索 "Termius" 并安装
2. 添加主机：
   - 别名: NAS Claude
   - 主机: `你的域名` 或 `公网IP` 或 `Tailscale_IP`
   - 端口: 2222（映射后的SSH端口）
   - 用户名: root 或 fnas
   - 密钥/密码: 设置SSH认证
3. 连接后直接使用：
   ```bash
   docker exec -it claude-code claude
   ```

**使用JuiceSSH（免费）：**

1. Play商店安装 "JuiceSSH"
2. 配置连接：
   - 地址: 同上
   - 端口: 2222
   - 身份验证: 密码或密钥
3. 连接后运行相同命令

### 4.3 专用App访问

**方案A：使用Tailscale + Termux（完全命令行）**

1. 安装 Termux
2. 安装 Tailscale
3. SSH连接NAS使用Claude Code

**方案B：使用支持API的第三方App**

1. 安装 "Chatbox" 或 "Enchanted" (支持Anthropic API)
2. 配置API地址和Key
3. 直接使用Claude模型

**方案C：自建Web App（高级）**

在NAS上部署React Native或Flutter Web应用，打包为PWA。

---

## 第五步：安全配置

### 5.1 启用防火墙

```bash
# 仅允许特定IP访问SSH（可选）
ufw allow from YOUR_PHONE_IP to any port 2222
ufw enable
```

### 5.2 配置SSH密钥认证

在NAS上：
```bash
# 生成密钥对（如果没有）
ssh-keygen -t ed25519

# 将公钥添加到authorized_keys
cat ~/.ssh/id_ed25519.pub >> ~/.ssh/authorized_keys

# 禁用密码登录（可选，谨慎）
sed -i 's/PasswordAuthentication yes/PasswordAuthentication no/' /etc/ssh/sshd_config
systemctl restart sshd
```

在安卓手机Termius中：
1. 导入私钥
2. 使用密钥认证

### 5.3 配置HTTPS（使用Cloudflare）

1. 在Cloudflare DNS中添加域名
2. 开启 "Proxied"（橙色云朵）
3. 自动获得HTTPS证书

---

## 常见问题

### Q1: 如何确认NAS IP地址？

```bash
# NAS内执行
ip addr | grep inet
```

### Q2: 端口被占用怎么办？

```bash
# 查看端口占用
netstat -tulpn | grep :8080
# 或
lsof -i :8080

# 修改docker-compose.yml中的端口映射
ports:
  - "9090:8080"  # 改用9090端口
```

### Q3: Cloudflare Tunnel连接不稳定？

```bash
# 查看日志
journalctl -u cloudflared -f

# 重启服务
systemctl restart cloudflared
```

### Q4: 手机上SSH连接超时？

1. 检查路由器端口映射是否正确
2. 检查NAS防火墙规则
3. 确认使用正确的端口（不是默认22）

---

## 推荐方案总结

| 需求场景 | 推荐方案 | 难度 | 成本 |
|---------|---------|-----|-----|
| 简单快速访问 | Tailscale + JuiceSSH | ⭐ | 免费 |
| 稳定长期使用 | Cloudflare Tunnel + Termius | ⭐⭐ | 免费 |
| 有自己的服务器 | frp + Termius | ⭐⭐⭐ | 需VPS |
| 仅需Web界面 | Cloudflare Tunnel + Open WebUI | ⭐⭐ | 免费 |

**最简单方案（推荐新手）：**
1. NAS上安装Tailscale
2. 手机安装Tailscale + JuiceSSH
3. 通过Tailscale IP连接

**最稳定方案（推荐长期使用）：**
1. 注册Cloudflare域名
2. 配置Cloudflare Tunnel
3. 手机通过域名访问

---

## 附录：快速部署脚本

### 选项1：Tailscale快速部署

```bash
#!/bin/bash
# quick-tailscale-setup.sh

echo "安装Tailscale..."
curl -fsSL https://tailscale.com/install.sh | sh

echo "启动Tailscale..."
tailscale up

echo "获取Tailscale IP..."
tailscale ip -4

echo "安装完成！请在手机上安装Tailscale App并登录。"
```

### 选项2：Cloudflare Tunnel快速部署

```bash
#!/bin/bash
# quick-cloudflare-setup.sh

echo "安装cloudflared..."
wget https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-amd64.deb
dpkg -i cloudflared-linux-amd64.deb

echo "请登录Cloudflare..."
cloudflared tunnel login

echo "创建隧道..."
cloudflared tunnel create nas-tunnel

echo "请配置config.yml文件后，运行: cloudflared tunnel run nas-tunnel"
```

---

## 联系与支持

如遇到问题，请检查：
1. NAS和手机是否在同一网络（或隧道已连接）
2. 防火墙规则是否正确
3. 端口映射是否生效
4. Docker容器是否正常运行

```bash
# 检查Docker容器状态
docker ps -a

# 检查容器日志
docker logs claude-code
docker logs open-webui
```
