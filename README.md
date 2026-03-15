# 直播间监控录制程序

自动监控直播间状态，主播开播时自动录制直播视频。

## 支持平台

| 平台 | 链接格式 | 状态检测 | 录制 |
|------|---------|---------|------|
| B站直播 | live.bilibili.com/房间号 | ✅ | ✅ |
| 斗鱼 | douyu.com/房间号 | ✅ | ✅ |
| 虎牙 | huya.com/房间号 | ✅ | ✅ |
| 抖音 | live.douyin.com/房间号 | ✅ | ✅ |
| 快手 | live.kuaishou.com/u/用户ID | ✅ | ✅ |

## 安装依赖

```bash
# 安装Python依赖
pip install streamlink requests -i https://mirrors.aliyun.com/pypi/simple/ --user --break-system-packages

# 安装ffmpeg（如果还没安装）
# 参考 video-summarizer 的安装说明
```

## 使用方法

### 添加直播间

```bash
# B站直播
python3 live_recorder.py add https://live.bilibili.com/房间号 主播名称

# 斗鱼
python3 live_recorder.py add https://www.douyu.com/房间号 主播名称

# 虎牙
python3 live_recorder.py add https://www.huya.com/房间号 主播名称

# 抖音
python3 live_recorder.py add https://live.douyin.com/房间号 主播名称

# 快手
python3 live_recorder.py add https://live.kuaishou.com/u/用户ID 主播名称
```

### 查看直播间列表

```bash
python3 live_recorder.py list
```

### 查看直播状态

```bash
python3 live_recorder.py status
```

### 启动监控

```bash
python3 live_recorder.py start
```

启动后会持续监控所有已添加的直播间：
- 检测到开播 → 自动开始录制
- 检测到下播 → 自动停止录制

按 `Ctrl+C` 停止监控。

### 立即录制

如果只想录制单个直播间，不需要持续监控：

```bash
python3 live_recorder.py record https://live.bilibili.com/房间号
```

### 移除直播间

```bash
python3 live_recorder.py remove 主播名称
```

## 录制文件

- 保存目录: `recordings/`
- 文件格式: `主播名称_时间戳.ts`
- 格式示例: `测试直播间_20260315_103000.ts`

TS格式可以直接播放，也可以用ffmpeg转换为MP4：

```bash
ffmpeg -i recordings/xxx.ts -c copy output.mp4
```

## 配置文件

直播间配置保存在 `rooms.json`，格式如下：

```json
{
  "bilibili_12345": {
    "platform": "bilibili",
    "room_id": "12345",
    "url": "https://live.bilibili.com/12345",
    "name": "主播A",
    "quality": "best",
    "auto_record": true
  }
}
```

## Cookie 配置（获取高画质）

### 为什么需要 Cookie？

| 平台 | 未登录画质 | 登录后画质 |
|------|-----------|-----------|
| B站 | 360p-480p | 1080p/4K |
| 斗鱼 | 480p | 1080p |
| 虎牙 | 480p | 1080p |
| 抖音 | 可能无法录制 | 1080p |
| 快手 | 可能无法录制 | 1080p |

### Cookie 配置方式

**方式一：修改代码配置（推荐新手）**

编辑 `live_recorder.py` 文件头部的 Cookie 配置：

```python
BILIBILI_COOKIE = "你的B站Cookie"
DOUYU_COOKIE = "你的斗鱼Cookie"
HUYA_COOKIE = "你的虎牙Cookie"
DOUYIN_COOKIE = "你的抖音Cookie"
KUAISHOU_COOKIE = "你的快手Cookie"
```

**方式二：使用配置文件（推荐）**

创建 `cookies.json` 文件：

```json
{
  "bilibili": "你的B站Cookie",
  "douyu": "你的斗鱼Cookie",
  "huya": "你的虎牙Cookie",
  "douyin": "你的抖音Cookie",
  "kuaishou": "你的快手Cookie"
}
```

> 配置文件优先级高于代码中的配置

---

### 各平台 Cookie 获取方法

#### B站（bilibili）

1. 打开浏览器，访问 https://www.bilibili.com 并登录
2. 按 `F12` 打开开发者工具
3. 切换到 `Application`（应用）标签页
4. 左侧菜单找到 `Cookies` → `https://www.bilibili.com`
5. 找到以下关键字段，**完整复制**：

| 字段名 | 说明 | 是否必需 |
|--------|------|---------|
| SESSDATA | 登录凭证 | ✅ 必需 |
| bili_jct | CSRF Token | 推荐添加 |
| DedeUserID | 用户ID | 推荐添加 |
| DedeUserID__ckMd5 | 用户ID校验 | 推荐添加 |

**Cookie 字符串格式**：
```
SESSDATA=xxx; bili_jct=xxx; DedeUserID=xxx; DedeUserID__ckMd5=xxx
```

**获取步骤截图说明**：
```
1. F12 打开开发者工具
2. 点击顶部 "Application" 或 "应用程序"
3. 左侧展开 Cookies → 点击 bilibili.com
4. 双击 SESSDATA 的值 → 右键复制
5. 同样方式复制其他字段
6. 用 "; " 连接所有字段
```

**快速复制方法**：
1. 在 `Network`（网络）标签页
2. 刷新页面，点击任意请求
3. 在右侧 `Headers` 中找到 `Cookie`
4. 直接复制整个 Cookie 值

---

#### 斗鱼（douyu）

1. 访问 https://www.douyu.com 并登录
2. 按 `F12` 打开开发者工具
3. `Application` → `Cookies` → `https://www.douyu.com`
4. 主要字段：

| 字段名 | 说明 |
|--------|------|
| dy_auth | 登录凭证（重要） |
| acf_auth | 另一种认证 |
| uid | 用户ID |

**Cookie 字符串格式**：
```
dy_auth=xxx; uid=xxx
```

---

#### 虎牙（huya）

1. 访问 https://www.huya.com 并登录
2. 按 `F12` 打开开发者工具
3. `Application` → `Cookies` → `https://www.huya.com`
4. 主要字段：

| 字段名 | 说明 |
|--------|------|
| yyuid | 用户ID |
| _userInfor | 用户信息 |

**Cookie 字符串格式**：
```
yyuid=xxx; _userInfor=xxx
```

---

#### 抖音（douyin）

⚠️ **抖音反爬严格，强烈建议配置 Cookie**

1. 访问 https://www.douyin.com 并登录
2. 按 `F12` 打开开发者工具
3. `Application` → `Cookies` → `https://www.douyin.com`
4. 主要字段：

| 字段名 | 说明 |
|--------|------|
| ttwid | 设备ID（重要） |
| __ac_nonce | 安全令牌 |
| passport_csrf_token | CSRF Token |
| sid_guard | 会话凭证 |
| uid_tt | 用户标识 |
| odin_tt | 设备指纹 |

**完整 Cookie 更稳定**，建议用快速复制方法：

**快速复制方法**：
1. 打开一个直播间页面 `https://live.douyin.com/xxx`
2. `F12` → `Network` 标签页
3. 刷新页面
4. 点击任意请求 → 右侧 `Headers` → 找到 `Request Headers`
5. 复制整个 `Cookie:` 后面的值

---

#### 快手（kuaishou）

⚠️ **快手反爬严格，强烈建议配置 Cookie**

1. 访问 https://www.kuaishou.com 并登录
2. 按 `F12` 打开开发者工具
3. `Application` → `Cookies` → `https://www.kuaishou.com`
4. 主要字段：

| 字段名 | 说明 |
|--------|------|
| kuaishou.cp.token | 登录凭证 |
| userId | 用户ID |
| kpn | 客户端标识 |

**快速复制方法**：
同抖音，在直播间页面通过 `Network` 标签页复制完整 Cookie。

---

### Cookie 注意事项

1. **保密**：Cookie 包含登录凭证，不要分享给他人
2. **有效期**：Cookie 会过期，失效后需要重新获取
3. **安全**：定期更换密码会导致 Cookie 失效
4. **格式**：多个字段用 `; `（分号+空格）连接

### 验证 Cookie 是否生效

```bash
# 测试能否获取高画质
streamlink --http-cookie "你的Cookie" https://live.bilibili.com/12345

# 输出示例（成功）：
# Available streams: 4K, 1080p60, 1080p, 720p60, 720p, 480p, 360p (worst)
```

## 后台运行

使用 nohup 或 screen 在后台运行：

```bash
# 使用 nohup
nohup python3 live_recorder.py start > recorder.log 2>&1 &

# 使用 screen
screen -S recorder
python3 live_recorder.py start
# 按 Ctrl+A+D 分离会话

# 重新连接
screen -r recorder
```

## 平台特殊说明

### 抖音直播

- 抖音直播链接格式: `https://live.douyin.com/房间号`
- 部分直播间可能需要登录才能获取直播流
- 如遇问题，尝试在浏览器登录后获取cookies

### 快手直播

- 快手直播链接格式: `https://live.kuaishou.com/u/用户ID`
- 用户ID可在直播间URL中找到
- 部分直播间可能需要特殊的请求头

## 常见问题

### Q: 提示"streamlink not found"

确保 streamlink 已安装：
```bash
pip install streamlink --user --break-system-packages
```

### Q: 录制画质

默认录制最高画质。可在配置文件中修改 `quality` 字段：
- `best` - 最高画质
- `worst` - 最低画质
- `720p`, `1080p` 等 - 指定画质

### Q: B站直播间提示未开播但实际在直播

部分B站直播间需要登录才能获取直播流。可以尝试：
1. 添加cookies
2. 使用浏览器登录后获取cookies

### Q: 抖音/快手无法录制

这两个平台反爬较严格，可能需要：
1. 更新streamlink到最新版本
2. 使用cookies认证
3. 尝试手动获取直播流地址

### Q: 录制文件无法播放

确保 ffmpeg 已正确安装。TS文件可以用VLC播放器播放。

## 文件结构

```
live-recorder/
├── live_recorder.py  # 主程序
├── rooms.json        # 直播间配置
├── recordings/       # 录制文件目录
└── README.md         # 本文档
```