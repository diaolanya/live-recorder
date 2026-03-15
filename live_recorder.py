#!/usr/bin/env python3
"""
直播间监控录制程序
- 监控指定直播间状态
- 主播开播时自动录制
- 支持B站、斗鱼、虎牙等平台
"""

import os
import sys
import json
import time
import signal
import subprocess
import threading
import requests
import re
from datetime import datetime
from pathlib import Path

# ============ 配置区域 ============
# 工具路径
STREAMLINK = os.path.expanduser("~/.local/bin/streamlink")
FFMPEG = os.path.expanduser("~/.local/bin/ffmpeg")

# 录制保存目录
OUTPUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "recordings")

# 检查间隔（秒）
CHECK_INTERVAL = 30

# 分片时长（秒）- 每个视频文件的时长
SEGMENT_DURATION = 600  # 10分钟

# 直播间配置文件
CONFIG_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "rooms.json")

# 日志文件
LOG_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "recorder.log")

# ============ Cookie 配置 ============
# 用于获取高画质直播流，留空则使用未登录画质
# 格式：直接复制浏览器中的 Cookie 字符串

BILIBILI_COOKIE = ""   # B站 Cookie，高画质需要登录
DOUYU_COOKIE = ""      # 斗鱼 Cookie
HUYA_COOKIE = ""       # 虎牙 Cookie
DOUYIN_COOKIE = ""     # 抖音 Cookie，几乎必须
KUAISHOU_COOKIE = ""   # 快手 Cookie，几乎必须

# Cookie 配置文件路径（可选，优先级高于上面的硬编码配置）
COOKIE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "cookies.json")
# =================================


def log(message):
    """写入日志"""
    timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    log_line = f"[{timestamp}] {message}"
    print(log_line)
    try:
        with open(LOG_FILE, 'a', encoding='utf-8') as f:
            f.write(log_line + '\n')
    except:
        pass


class LiveRecorder:
    """直播录制器"""

    def __init__(self):
        self.rooms = {}  # 房间配置
        self.status = {}  # 房间状态
        self.recording = {}  # 正在录制的进程
        self.running = True
        self.cookies = {}  # Cookie 配置
        self.load_config()
        self.load_cookies()

        # 确保输出目录存在
        os.makedirs(OUTPUT_DIR, exist_ok=True)

    def load_config(self):
        """加载配置文件"""
        if os.path.exists(CONFIG_FILE):
            with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
                self.rooms = json.load(f)
            log(f"[信息] 已加载 {len(self.rooms)} 个直播间配置")
        else:
            log(f"[警告] 配置文件不存在: {CONFIG_FILE}")
            print("[信息] 请创建配置文件或使用 add 命令添加直播间")
            self.rooms = {}

    def save_config(self):
        """保存配置文件"""
        with open(CONFIG_FILE, 'w', encoding='utf-8') as f:
            json.dump(self.rooms, f, ensure_ascii=False, indent=2)
        log(f"[信息] 配置已保存到: {CONFIG_FILE}")

    def load_cookies(self):
        """加载 Cookie 配置"""
        # 优先从 cookies.json 文件加载
        if os.path.exists(COOKIE_FILE):
            try:
                with open(COOKIE_FILE, 'r', encoding='utf-8') as f:
                    file_cookies = json.load(f)
                self.cookies = {
                    'bilibili': file_cookies.get('bilibili', BILIBILI_COOKIE),
                    'douyu': file_cookies.get('douyu', DOUYU_COOKIE),
                    'huya': file_cookies.get('huya', HUYA_COOKIE),
                    'douyin': file_cookies.get('douyin', DOUYIN_COOKIE),
                    'kuaishou': file_cookies.get('kuaishou', KUAISHOU_COOKIE),
                }
                log(f"[信息] 已从 {COOKIE_FILE} 加载 Cookie 配置")
            except Exception as e:
                log(f"[警告] 加载 Cookie 文件失败: {e}，使用默认配置")
                self.cookies = self._get_default_cookies()
        else:
            # 使用代码中的默认配置
            self.cookies = self._get_default_cookies()

        # 显示已配置的平台
        configured = [p for p, c in self.cookies.items() if c]
        if configured:
            log(f"[信息] 已配置 Cookie 的平台: {', '.join(configured)}")

    def _get_default_cookies(self):
        """获取默认 Cookie 配置"""
        return {
            'bilibili': BILIBILI_COOKIE,
            'douyu': DOUYU_COOKIE,
            'huya': HUYA_COOKIE,
            'douyin': DOUYIN_COOKIE,
            'kuaishou': KUAISHOU_COOKIE,
        }

    def get_cookie(self, platform):
        """获取指定平台的 Cookie"""
        return self.cookies.get(platform, '')

    def add_room(self, url, name=None, quality="best"):
        """添加直播间"""
        platform, room_id = self.parse_url(url)
        if not platform:
            log(f"[错误] 无法识别的直播链接: {url}")
            return False

        key = f"{platform}_{room_id}"
        self.rooms[key] = {
            "platform": platform,
            "room_id": room_id,
            "url": url,
            "name": name or f"{platform}_{room_id}",
            "quality": quality,
            "auto_record": True
        }
        self.status[key] = {"live": False}
        self.save_config()
        log(f"[信息] 已添加直播间: {name or key}")
        return True

    def remove_room(self, key):
        """移除直播间"""
        if key in self.rooms:
            del self.rooms[key]
            if key in self.status:
                del self.status[key]
            self.save_config()
            log(f"[信息] 已移除直播间: {key}")
            return True
        else:
            log(f"[错误] 未找到直播间: {key}")
            return False

    def parse_url(self, url):
        """解析直播链接，返回平台和房间ID"""
        # B站直播
        if 'live.bilibili.com' in url or 'bilibili.com' in url:
            match = re.search(r'live\.bilibili\.com/(\d+)', url)
            if match:
                return 'bilibili', match.group(1)
            match = re.search(r'bilibili\.com/(\d+)', url)
            if match:
                return 'bilibili', match.group(1)

        # 斗鱼
        if 'douyu.com' in url:
            match = re.search(r'douyu\.com/(\w+)', url)
            if match:
                return 'douyu', match.group(1)

        # 虎牙
        if 'huya.com' in url:
            match = re.search(r'huya\.com/(\w+)', url)
            if match:
                return 'huya', match.group(1)

        # 抖音 - 支持多种链接格式
        if 'live.douyin.com' in url or 'douyin.com' in url or 'v.douyin.com' in url:
            # live.douyin.com/房间号
            match = re.search(r'live\.douyin\.com/(\w+)', url)
            if match:
                return 'douyin', match.group(1)
            # v.douyin.com分享链接需要跳转获取
            match = re.search(r'douyin\.com/room/(\w+)', url)
            if match:
                return 'douyin', match.group(1)

        # 快手直播
        if 'live.kuaishou.com' in url or 'kuaishou.com' in url:
            # live.kuaishou.com/u/用户ID
            match = re.search(r'live\.kuaishou\.com/u/(\w+)', url)
            if match:
                return 'kuaishou', match.group(1)
            # live.kuaishou.com/short-profile/用户ID
            match = re.search(r'live\.kuaishou\.com/short-profile/(\w+)', url)
            if match:
                return 'kuaishou', match.group(1)
            # www.kuaishou.com/short-profile/用户ID
            match = re.search(r'kuaishou\.com/short-profile/(\w+)', url)
            if match:
                return 'kuaishou', match.group(1)

        return None, None

    def check_live_status(self, platform, room_id):
        """检查直播状态"""
        if platform == 'bilibili':
            return self.check_bilibili_live(room_id)
        elif platform == 'douyu':
            return self.check_douyu_live(room_id)
        elif platform == 'huya':
            return self.check_huya_live(room_id)
        elif platform == 'douyin':
            return self.check_douyin_live(room_id)
        elif platform == 'kuaishou':
            return self.check_kuaishou_live(room_id)
        return False, None

    def check_bilibili_live(self, room_id):
        """检查B站直播状态"""
        try:
            url = f"https://api.live.bilibili.com/room/v1/Room/get_info?room_id={room_id}"
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
            }
            response = requests.get(url, headers=headers, timeout=10)
            data = response.json()

            if data.get('code') == 0:
                info = data.get('data', {})
                live_status = info.get('live_status', 0) == 1
                title = info.get('title', '')
                return live_status, title
            return False, None
        except Exception as e:
            log(f"[错误] 检查B站直播状态失败: {e}")
            return False, None

    def check_douyu_live(self, room_id):
        """检查斗鱼直播状态"""
        try:
            url = f"https://www.douyu.com/betard/{room_id}"
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
            }
            response = requests.get(url, headers=headers, timeout=10)
            data = response.json()

            if data:
                live_status = data.get('room', {}).get('show_status', 0) == 1
                title = data.get('room', {}).get('room_name', '')
                return live_status, title
            return False, None
        except Exception as e:
            log(f"[错误] 检查斗鱼直播状态失败: {e}")
            return False, None

    def check_huya_live(self, room_id):
        """检查虎牙直播状态"""
        try:
            url = f"https://www.huya.com/{room_id}"
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
            }
            response = requests.get(url, headers=headers, timeout=10)
            html = response.text

            # 从页面解析直播状态
            if 'isLive":true' in html or '"isLive":true' in html:
                title_match = re.search(r'"introduction":"([^"]*)"', html)
                title = title_match.group(1) if title_match else ''
                return True, title
            return False, None
        except Exception as e:
            log(f"[错误] 检查虎牙直播状态失败: {e}")
            return False, None

    def check_douyin_live(self, room_id):
        """检查抖音直播状态"""
        try:
            # 抖音直播间API
            url = f"https://live.douyin.com/webcast/room/reflow/info/?type_id=0&room_id={room_id}&app_id=1128"
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
                'Referer': f'https://live.douyin.com/{room_id}'
            }
            response = requests.get(url, headers=headers, timeout=10)
            data = response.json()

            if data.get('status_code') == 0:
                room_info = data.get('data', {}).get('room', {})
                if room_info:
                    live_status = room_info.get('status', 0) == 2  # 2表示直播中
                    title = room_info.get('title', '')
                    return live_status, title
            return False, None
        except Exception as e:
            # 如果API失败，尝试streamlink检测
            try:
                test_url = f"https://live.douyin.com/{room_id}"
                cmd = [STREAMLINK, '--stream-url', test_url, 'best']
                result = subprocess.run(cmd, capture_output=True, text=True, timeout=15)
                if result.returncode == 0 and result.stdout.strip():
                    return True, '直播中'
            except:
                pass
            log(f"[错误] 检查抖音直播状态失败: {e}")
            return False, None

    def check_kuaishou_live(self, room_id):
        """检查快手直播状态"""
        try:
            # 快手直播间API
            url = f"https://live.kuaishou.com/live_graphql"
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
                'Referer': f'https://live.kuaishou.com/u/{room_id}',
                'Content-Type': 'application/json'
            }
            # GraphQL查询
            payload = {
                "operationName": "liveStatusQuery",
                "query": "query liveStatusQuery($principalId: String) { liveStatus(principalId: $principalId) { liveId status title } }",
                "variables": {"principalId": room_id}
            }
            response = requests.post(url, headers=headers, json=payload, timeout=10)
            data = response.json()

            live_status_data = data.get('data', {}).get('liveStatus', {})
            if live_status_data:
                # status: 1=直播中, 2=未开播
                live_status = live_status_data.get('status', 0) == 1
                title = live_status_data.get('title', '')
                return live_status, title
            return False, None
        except Exception as e:
            # 如果API失败，尝试通过页面检测
            try:
                page_url = f"https://live.kuaishou.com/u/{room_id}"
                headers = {
                    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
                }
                response = requests.get(page_url, headers=headers, timeout=10)
                html = response.text
                # 检查页面中的直播状态标记
                if '"living":true' in html or '"isLiving":true' in html:
                    title_match = re.search(r'"caption":"([^"]*)"', html)
                    title = title_match.group(1) if title_match else ''
                    return True, title
            except:
                pass
            log(f"[错误] 检查快手直播状态失败: {e}")
            return False, None

    def start_recording(self, key, room_config):
        """开始录制（带分片功能）"""
        url = room_config['url']
        name = room_config.get('name', key)
        quality = room_config.get('quality', 'best')
        platform = room_config.get('platform', '')

        # 为每个主播创建单独的文件夹
        safe_name = re.sub(r'[^\w\-]', '_', name)
        room_dir = os.path.join(OUTPUT_DIR, safe_name)
        os.makedirs(room_dir, exist_ok=True)

        # 生成分片文件名模板
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        # 分片文件名模板: 时间_序号.ts
        output_template = os.path.join(room_dir, f"{timestamp}_%03d.ts")

        log(f"[录制] 开始录制: {name}")
        log(f"[录制] 分片时长: {SEGMENT_DURATION // 60} 分钟")
        log(f"[录制] 保存目录: {room_dir}")

        # streamlink 命令 - 输出到 stdout
        streamlink_cmd = [
            STREAMLINK,
            '--output', '-',  # 输出到stdout
            url,
            quality
        ]

        # 获取平台 Cookie
        cookie = self.get_cookie(platform)
        if cookie:
            log(f"[录制] 使用 Cookie 获取高画质")
            streamlink_cmd.extend(['--http-cookie', cookie])

        # 针对不同平台添加特殊参数
        if platform == 'bilibili':
            streamlink_cmd.extend([
                '--http-header', 'User-Agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
                '--http-header', 'Referer=https://live.bilibili.com/',
            ])
        elif platform == 'douyu':
            streamlink_cmd.extend([
                '--http-header', 'User-Agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
                '--http-header', 'Referer=https://www.douyu.com/',
            ])
        elif platform == 'huya':
            streamlink_cmd.extend([
                '--http-header', 'User-Agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
                '--http-header', 'Referer=https://www.huya.com/',
            ])
        elif platform == 'douyin':
            streamlink_cmd.extend([
                '--http-header', 'User-Agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
                '--http-header', 'Referer=https://live.douyin.com/',
            ])
        elif platform == 'kuaishou':
            streamlink_cmd.extend([
                '--http-header', 'User-Agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
                '--http-header', 'Referer=https://live.kuaishou.com/',
            ])

        # ffmpeg 命令 - 从stdin读取，分片输出
        ffmpeg_cmd = [
            FFMPEG,
            '-i', '-',  # 从stdin读取
            '-c', 'copy',  # 直接复制，不重新编码
            '-f', 'segment',  # 分片输出
            '-segment_time', str(SEGMENT_DURATION),  # 分片时长
            '-segment_format', 'mpegts',  # 分片格式
            '-reset_timestamps', '1',  # 重置时间戳
            '-strftime', '1',  # 支持时间格式化
            output_template
        ]

        try:
            # 启动 streamlink 进程
            streamlink_proc = subprocess.Popen(
                streamlink_cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE
            )

            # 启动 ffmpeg 进程，从 streamlink 的 stdout 读取
            ffmpeg_proc = subprocess.Popen(
                ffmpeg_cmd,
                stdin=streamlink_proc.stdout,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE
            )

            # 关闭 streamlink stdout 的副本，避免死锁
            streamlink_proc.stdout.close()

            self.recording[key] = {
                'streamlink': streamlink_proc,
                'ffmpeg': ffmpeg_proc,
                'output_template': output_template,
                'room_dir': room_dir,
                'start_time': datetime.now()
            }
            return True
        except Exception as e:
            log(f"[错误] 启动录制失败: {e}")
            return False

    def stop_recording(self, key):
        """停止录制"""
        if key in self.recording:
            info = self.recording[key]
            streamlink_proc = info.get('streamlink')
            ffmpeg_proc = info.get('ffmpeg')
            room_dir = info.get('room_dir', '')

            log(f"[录制] 停止录制: {key}")

            # 先停止 ffmpeg
            if ffmpeg_proc:
                ffmpeg_proc.terminate()
                try:
                    ffmpeg_proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    ffmpeg_proc.kill()

            # 再停止 streamlink
            if streamlink_proc:
                streamlink_proc.terminate()
                try:
                    streamlink_proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    streamlink_proc.kill()

            # 统计录制的文件
            if room_dir and os.path.exists(room_dir):
                files = [f for f in os.listdir(room_dir) if f.endswith('.ts')]
                total_size = sum(os.path.getsize(os.path.join(room_dir, f)) for f in files)
                log(f"[录制] 录制完成: {len(files)} 个文件, 总大小: {total_size / 1024 / 1024:.1f} MB")

            del self.recording[key]
            return True
        return False

    def check_all_rooms(self):
        """检查所有直播间状态"""
        for key, room_config in self.rooms.items():
            if not room_config.get('auto_record', True):
                continue

            platform = room_config['platform']
            room_id = room_config['room_id']
            name = room_config.get('name', key)

            # 检查直播状态
            is_live, title = self.check_live_status(platform, room_id)

            # 获取之前状态
            was_live = self.status.get(key, {}).get('live', False)
            self.status[key] = {'live': is_live, 'title': title}

            if is_live and not was_live:
                # 刚开播
                log(f"{'='*50}")
                log(f"[开播] {name}")
                log(f"[标题] {title or '无标题'}")
                log(f"{'='*50}")

                # 开始录制
                self.start_recording(key, room_config)

            elif not is_live and was_live:
                # 刚下播
                log(f"[下播] {name}")

                # 停止录制
                self.stop_recording(key)

            elif is_live and key in self.recording:
                # 正在直播且录制中，检查录制进程
                info = self.recording[key]
                ffmpeg_proc = info.get('ffmpeg')
                if ffmpeg_proc and ffmpeg_proc.poll() is not None:
                    # 录制进程已结束
                    log(f"[警告] 录制进程异常结束: {name}")
                    del self.recording[key]
                    # 尝试重新录制
                    log(f"[信息] 尝试重新录制...")
                    self.start_recording(key, room_config)

    def show_status(self):
        """显示所有直播间状态"""
        print(f"\n{'='*60}")
        print(f"直播间监控状态 - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print(f"{'='*60}")

        if not self.rooms:
            print("暂无监控的直播间")
        else:
            for key, room_config in self.rooms.items():
                name = room_config.get('name', key)
                platform = room_config['platform']
                status_info = self.status.get(key, {})
                is_live = status_info.get('live', False)
                title = status_info.get('title', '')

                status_str = "🔴 直播中" if is_live else "⚫ 未开播"
                record_str = " [录制中]" if key in self.recording else ""

                print(f"\n{name} ({platform})")
                print(f"  状态: {status_str}{record_str}")
                if title:
                    print(f"  标题: {title}")

        print(f"\n{'='*60}\n")

    def list_rooms(self):
        """列出所有直播间"""
        if not self.rooms:
            print("暂无监控的直播间")
            return

        print(f"\n已配置的直播间 ({len(self.rooms)} 个):")
        print("-" * 40)
        for key, room_config in self.rooms.items():
            name = room_config.get('name', key)
            platform = room_config['platform']
            url = room_config['url']
            auto = room_config.get('auto_record', True)
            print(f"  {name}")
            print(f"    平台: {platform}")
            print(f"    链接: {url}")
            print(f"    自动录制: {'是' if auto else '否'}")
            print()

    def monitor_loop(self):
        """监控主循环"""
        log(f"[信息] 开始监控 {len(self.rooms)} 个直播间...")
        log(f"[信息] 检查间隔: {CHECK_INTERVAL} 秒")
        log(f"[信息] 录制保存目录: {OUTPUT_DIR}")
        print("[信息] 按 Ctrl+C 停止监控\n")

        while self.running:
            try:
                self.check_all_rooms()
            except Exception as e:
                log(f"[错误] 检查异常: {e}")

            # 分段休眠以便快速响应停止信号
            for _ in range(CHECK_INTERVAL):
                if not self.running:
                    break
                time.sleep(1)

    def start(self):
        """启动监控"""
        if not self.rooms:
            print("[错误] 没有配置任何直播间")
            print("[信息] 使用 'add <直播链接> [名称]' 命令添加直播间")
            return

        self.show_status()
        self.monitor_loop()

    def stop(self):
        """停止监控"""
        print("\n[信息] 正在停止监控...")
        self.running = False

        # 停止所有录制
        for key in list(self.recording.keys()):
            self.stop_recording(key)

        print("[信息] 监控已停止")


def main():
    recorder = LiveRecorder()

    if len(sys.argv) < 2:
        print("直播间监控录制程序")
        print()
        print("支持平台: B站、斗鱼、虎牙、抖音、快手")
        print()
        print("用法:")
        print("  python3 live_recorder.py start           # 启动监控")
        print("  python3 live_recorder.py status          # 查看状态")
        print("  python3 live_recorder.py list            # 列出所有直播间")
        print("  python3 live_recorder.py add <链接> [名称]  # 添加直播间")
        print("  python3 live_recorder.py remove <名称>   # 移除直播间")
        print("  python3 live_recorder.py record <链接>   # 立即录制（不监控）")
        print()
        print("示例:")
        print("  # B站直播")
        print("  python3 live_recorder.py add https://live.bilibili.com/12345 主播A")
        print("  # 斗鱼")
        print("  python3 live_recorder.py add https://www.douyu.com/67890 主播B")
        print("  # 虎牙")
        print("  python3 live_recorder.py add https://www.huya.com/12345 主播C")
        print("  # 抖音")
        print("  python3 live_recorder.py add https://live.douyin.com/12345678 主播D")
        print("  # 快手")
        print("  python3 live_recorder.py add https://live.kuaishou.com/u/username 主播E")
        print()
        print("  python3 live_recorder.py start")
        sys.exit(0)

    command = sys.argv[1]

    if command == 'start':
        # 启动监控
        def signal_handler(sig, frame):
            recorder.stop()
            sys.exit(0)

        signal.signal(signal.SIGINT, signal_handler)
        signal.signal(signal.SIGTERM, signal_handler)
        recorder.start()

    elif command == 'status':
        # 查看状态
        recorder.check_all_rooms()
        recorder.show_status()

    elif command == 'list':
        # 列出直播间
        recorder.list_rooms()

    elif command == 'add':
        # 添加直播间
        if len(sys.argv) < 3:
            print("用法: python3 live_recorder.py add <直播链接> [名称]")
            sys.exit(1)
        url = sys.argv[2]
        name = sys.argv[3] if len(sys.argv) > 3 else None
        recorder.add_room(url, name)

    elif command == 'remove':
        # 移除直播间
        if len(sys.argv) < 3:
            print("用法: python3 live_recorder.py remove <名称>")
            sys.exit(1)
        key = sys.argv[2]
        # 尝试匹配名称
        matched = None
        for k, room in recorder.rooms.items():
            if room.get('name') == key or k == key:
                matched = k
                break
        if matched:
            recorder.remove_room(matched)
        else:
            log(f"[错误] 未找到直播间: {key}")

    elif command == 'record':
        # 立即录制
        if len(sys.argv) < 3:
            print("用法: python3 live_recorder.py record <直播链接>")
            sys.exit(1)
        url = sys.argv[2]
        platform, room_id = recorder.parse_url(url)
        if not platform:
            log(f"[错误] 无法识别的直播链接: {url}")
            sys.exit(1)

        # 检查是否开播
        is_live, title = recorder.check_live_status(platform, room_id)
        if not is_live:
            log(f"[信息] 直播间未开播")
            sys.exit(0)

        log(f"[信息] 直播中: {title or '无标题'}")

        # 创建临时配置并录制
        temp_key = f"{platform}_{room_id}"
        temp_config = {
            'url': url,
            'name': f"{platform}_{room_id}",
            'quality': 'best'
        }
        recorder.start_recording(temp_key, temp_config)

        # 等待录制结束
        try:
            while temp_key in recorder.recording:
                time.sleep(1)
        except KeyboardInterrupt:
            recorder.stop_recording(temp_key)

    else:
        print(f"未知命令: {command}")
        print("可用命令: start, status, list, add, remove, record")
        sys.exit(1)


if __name__ == "__main__":
    main()