"""
通知引擎模块

支持多渠道推送通知，包括：
- Telegram Bot
- 微信企业号（Server酱/PushPlus）
- 邮件通知
- 桌面通知

使用示例:
    >>> from src.notification.notification_engine import NotificationEngine
    >>> 
    >>> engine = NotificationEngine()
    >>> engine.configure_telegram(token="YOUR_BOT_TOKEN", chat_id="YOUR_CHAT_ID")
    >>> engine.send("MACD金叉信号", "贵州茅台(600519)出现MACD金叉，建议关注")
"""

import asyncio
import json
import os
import logging
import smtplib
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from enum import Enum
from typing import Dict, Any, Optional, List, Callable
from concurrent.futures import ThreadPoolExecutor
import threading
import queue

try:
    import requests
    HAS_REQUESTS = True
except ImportError:
    HAS_REQUESTS = False

# 配置日志
logger = logging.getLogger(__name__)


class NotificationChannel(Enum):
    """通知渠道枚举"""
    TELEGRAM = "telegram"
    WECHAT = "wechat"         # 企业微信机器人
    PUSHPLUS = "pushplus"     # PushPlus (微信公众号)
    SERVERCHAN = "serverchan" # Server酱
    EMAIL = "email"
    DESKTOP = "desktop"


class NotificationLevel(Enum):
    """通知级别"""
    INFO = "info"
    WARNING = "warning"
    CRITICAL = "critical"
    SUCCESS = "success"


@dataclass
class NotificationMessage:
    """通知消息数据类"""
    title: str
    content: str
    level: NotificationLevel = NotificationLevel.INFO
    timestamp: datetime = field(default_factory=datetime.now)
    channel: Optional[NotificationChannel] = None
    extra: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            'title': self.title,
            'content': self.content,
            'level': self.level.value,
            'timestamp': self.timestamp.isoformat(),
            'channel': self.channel.value if self.channel else None,
            'extra': self.extra
        }


@dataclass 
class NotificationConfig:
    """通知配置"""
    # Telegram配置
    telegram_enabled: bool = False
    telegram_token: str = ""
    telegram_chat_id: str = ""
    
    # 微信企业机器人配置
    wechat_enabled: bool = False
    wechat_webhook_url: str = ""
    
    # PushPlus配置
    pushplus_enabled: bool = False
    pushplus_token: str = ""
    
    # Server酱配置
    serverchan_enabled: bool = False
    serverchan_key: str = ""
    
    # 邮件配置
    email_enabled: bool = False
    email_smtp_server: str = "smtp.qq.com"
    email_smtp_port: int = 465
    email_username: str = ""
    email_password: str = ""
    email_to: str = ""
    
    # 桌面通知
    desktop_enabled: bool = True
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            'telegram': {
                'enabled': self.telegram_enabled,
                'token': self.telegram_token,
                'chat_id': self.telegram_chat_id,
            },
            'wechat': {
                'enabled': self.wechat_enabled,
                'webhook_url': self.wechat_webhook_url,
            },
            'pushplus': {
                'enabled': self.pushplus_enabled,
                'token': self.pushplus_token,
            },
            'serverchan': {
                'enabled': self.serverchan_enabled,
                'key': self.serverchan_key,
            },
            'email': {
                'enabled': self.email_enabled,
                'smtp_server': self.email_smtp_server,
                'smtp_port': self.email_smtp_port,
                'username': self.email_username,
                'password': self.email_password,
                'to': self.email_to,
            },
            'desktop': {
                'enabled': self.desktop_enabled,
            }
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'NotificationConfig':
        """从字典创建"""
        config = cls()
        
        # Telegram
        tg = data.get('telegram', {})
        config.telegram_enabled = tg.get('enabled', False)
        config.telegram_token = tg.get('token', '')
        config.telegram_chat_id = tg.get('chat_id', '')
        
        # WeChat
        wc = data.get('wechat', {})
        config.wechat_enabled = wc.get('enabled', False)
        config.wechat_webhook_url = wc.get('webhook_url', '')
        
        # PushPlus
        pp = data.get('pushplus', {})
        config.pushplus_enabled = pp.get('enabled', False)
        config.pushplus_token = pp.get('token', '')
        
        # ServerChan
        sc = data.get('serverchan', {})
        config.serverchan_enabled = sc.get('enabled', False)
        config.serverchan_key = sc.get('key', '')
        
        # Email
        em = data.get('email', {})
        config.email_enabled = em.get('enabled', False)
        config.email_smtp_server = em.get('smtp_server', 'smtp.qq.com')
        config.email_smtp_port = em.get('smtp_port', 465)
        config.email_username = em.get('username', '')
        config.email_password = em.get('password', '')
        config.email_to = em.get('to', '')
        
        # Desktop
        dt = data.get('desktop', {})
        config.desktop_enabled = dt.get('enabled', True)
        
        return config


class NotificationSender(ABC):
    """通知发送器抽象基类"""
    
    @property
    @abstractmethod
    def channel(self) -> NotificationChannel:
        """获取渠道类型"""
        pass
    
    @abstractmethod
    def send(self, message: NotificationMessage) -> bool:
        """发送通知"""
        pass
    
    @abstractmethod
    def is_configured(self) -> bool:
        """检查是否已配置"""
        pass


class TelegramSender(NotificationSender):
    """Telegram通知发送器"""
    
    def __init__(self, token: str = "", chat_id: str = ""):
        self._token = token
        self._chat_id = chat_id
        self._api_base = "https://api.telegram.org"
    
    @property
    def channel(self) -> NotificationChannel:
        return NotificationChannel.TELEGRAM
    
    def configure(self, token: str, chat_id: str):
        """配置Telegram参数"""
        self._token = token
        self._chat_id = chat_id
    
    def is_configured(self) -> bool:
        return bool(self._token and self._chat_id)
    
    def send(self, message: NotificationMessage) -> bool:
        """发送Telegram消息"""
        if not self.is_configured():
            logger.warning("Telegram未配置")
            return False
            
        if not HAS_REQUESTS:
            logger.error("需要安装requests库: pip install requests")
            return False
        
        try:
            # 格式化消息
            level_emoji = {
                NotificationLevel.INFO: "ℹ️",
                NotificationLevel.WARNING: "⚠️",
                NotificationLevel.CRITICAL: "🚨",
                NotificationLevel.SUCCESS: "✅",
            }
            
            text = f"{level_emoji.get(message.level, '')} *{message.title}*\n\n"
            text += message.content
            text += f"\n\n_发送时间: {message.timestamp.strftime('%Y-%m-%d %H:%M:%S')}_"
            
            url = f"{self._api_base}/bot{self._token}/sendMessage"
            payload = {
                'chat_id': self._chat_id,
                'text': text,
                'parse_mode': 'Markdown'
            }
            
            response = requests.post(url, json=payload, timeout=10)
            
            if response.status_code == 200:
                logger.info(f"Telegram消息发送成功: {message.title}")
                return True
            else:
                logger.error(f"Telegram发送失败: {response.text}")
                return False
                
        except Exception as e:
            logger.error(f"Telegram发送异常: {e}")
            return False


class WeChatWorkSender(NotificationSender):
    """企业微信机器人发送器"""
    
    def __init__(self, webhook_url: str = ""):
        self._webhook_url = webhook_url
    
    @property
    def channel(self) -> NotificationChannel:
        return NotificationChannel.WECHAT
    
    def configure(self, webhook_url: str):
        """配置Webhook URL"""
        self._webhook_url = webhook_url
    
    def is_configured(self) -> bool:
        return bool(self._webhook_url)
    
    def send(self, message: NotificationMessage) -> bool:
        """发送企业微信消息"""
        if not self.is_configured():
            logger.warning("企业微信未配置")
            return False
            
        if not HAS_REQUESTS:
            logger.error("需要安装requests库: pip install requests")
            return False
        
        try:
            # 格式化为Markdown
            content = f"## {message.title}\n\n"
            content += message.content
            content += f"\n\n> 时间: {message.timestamp.strftime('%Y-%m-%d %H:%M:%S')}"
            
            payload = {
                "msgtype": "markdown",
                "markdown": {
                    "content": content
                }
            }
            
            response = requests.post(self._webhook_url, json=payload, timeout=10)
            
            if response.status_code == 200:
                result = response.json()
                if result.get('errcode') == 0:
                    logger.info(f"企业微信消息发送成功: {message.title}")
                    return True
                else:
                    logger.error(f"企业微信发送失败: {result}")
                    return False
            else:
                logger.error(f"企业微信发送失败: {response.text}")
                return False
                
        except Exception as e:
            logger.error(f"企业微信发送异常: {e}")
            return False


class PushPlusSender(NotificationSender):
    """PushPlus发送器 (微信公众号推送)"""
    
    def __init__(self, token: str = ""):
        self._token = token
        self._api_url = "http://www.pushplus.plus/send"
    
    @property
    def channel(self) -> NotificationChannel:
        return NotificationChannel.PUSHPLUS
    
    def configure(self, token: str):
        """配置Token"""
        self._token = token
    
    def is_configured(self) -> bool:
        return bool(self._token)
    
    def send(self, message: NotificationMessage) -> bool:
        """发送PushPlus消息"""
        if not self.is_configured():
            logger.warning("PushPlus未配置")
            return False
            
        if not HAS_REQUESTS:
            logger.error("需要安装requests库: pip install requests")
            return False
        
        try:
            payload = {
                "token": self._token,
                "title": message.title,
                "content": message.content,
                "template": "html"  # 支持HTML格式
            }
            
            response = requests.post(self._api_url, json=payload, timeout=10)
            
            if response.status_code == 200:
                result = response.json()
                if result.get('code') == 200:
                    logger.info(f"PushPlus消息发送成功: {message.title}")
                    return True
                else:
                    logger.error(f"PushPlus发送失败: {result}")
                    return False
            else:
                logger.error(f"PushPlus发送失败: {response.text}")
                return False
                
        except Exception as e:
            logger.error(f"PushPlus发送异常: {e}")
            return False


class ServerChanSender(NotificationSender):
    """Server酱发送器"""
    
    def __init__(self, key: str = ""):
        self._key = key
    
    @property
    def channel(self) -> NotificationChannel:
        return NotificationChannel.SERVERCHAN
    
    def configure(self, key: str):
        """配置SendKey"""
        self._key = key
    
    def is_configured(self) -> bool:
        return bool(self._key)
    
    def send(self, message: NotificationMessage) -> bool:
        """发送Server酱消息"""
        if not self.is_configured():
            logger.warning("Server酱未配置")
            return False
            
        if not HAS_REQUESTS:
            logger.error("需要安装requests库: pip install requests")
            return False
        
        try:
            url = f"https://sctapi.ftqq.com/{self._key}.send"
            
            payload = {
                "title": message.title,
                "desp": message.content,
            }
            
            response = requests.post(url, data=payload, timeout=10)
            
            if response.status_code == 200:
                result = response.json()
                if result.get('code') == 0:
                    logger.info(f"Server酱消息发送成功: {message.title}")
                    return True
                else:
                    logger.error(f"Server酱发送失败: {result}")
                    return False
            else:
                logger.error(f"Server酱发送失败: {response.text}")
                return False
                
        except Exception as e:
            logger.error(f"Server酱发送异常: {e}")
            return False


class EmailSender(NotificationSender):
    """邮件发送器"""
    
    def __init__(
        self,
        smtp_server: str = "smtp.qq.com",
        smtp_port: int = 465,
        username: str = "",
        password: str = "",
        to_addr: str = ""
    ):
        self._smtp_server = smtp_server
        self._smtp_port = smtp_port
        self._username = username
        self._password = password
        self._to_addr = to_addr
    
    @property
    def channel(self) -> NotificationChannel:
        return NotificationChannel.EMAIL
    
    def configure(
        self,
        smtp_server: str,
        smtp_port: int,
        username: str,
        password: str,
        to_addr: str
    ):
        """配置邮件参数"""
        self._smtp_server = smtp_server
        self._smtp_port = smtp_port
        self._username = username
        self._password = password
        self._to_addr = to_addr
    
    def is_configured(self) -> bool:
        return bool(
            self._smtp_server and
            self._username and
            self._password and
            self._to_addr
        )
    
    def send(self, message: NotificationMessage) -> bool:
        """发送邮件"""
        if not self.is_configured():
            logger.warning("邮件未配置")
            return False
        
        try:
            msg = MIMEMultipart('alternative')
            msg['Subject'] = f"[QuantTrader] {message.title}"
            msg['From'] = self._username
            msg['To'] = self._to_addr
            
            # HTML格式
            html = f"""
            <html>
            <head>
                <style>
                    body {{ font-family: Arial, sans-serif; padding: 20px; }}
                    .header {{ color: #333; font-size: 18px; font-weight: bold; }}
                    .content {{ margin-top: 15px; line-height: 1.6; }}
                    .footer {{ margin-top: 20px; color: #888; font-size: 12px; }}
                </style>
            </head>
            <body>
                <div class="header">{message.title}</div>
                <div class="content">{message.content.replace(chr(10), '<br>')}</div>
                <div class="footer">
                    发送时间: {message.timestamp.strftime('%Y-%m-%d %H:%M:%S')}<br>
                    来自 QuantTrader 量化交易系统
                </div>
            </body>
            </html>
            """
            
            msg.attach(MIMEText(html, 'html', 'utf-8'))
            
            # 发送
            with smtplib.SMTP_SSL(self._smtp_server, self._smtp_port) as server:
                server.login(self._username, self._password)
                server.sendmail(self._username, [self._to_addr], msg.as_string())
            
            logger.info(f"邮件发送成功: {message.title}")
            return True
            
        except Exception as e:
            logger.error(f"邮件发送异常: {e}")
            return False


class DesktopSender(NotificationSender):
    """桌面通知发送器"""
    
    def __init__(self):
        self._enabled = True
    
    @property
    def channel(self) -> NotificationChannel:
        return NotificationChannel.DESKTOP
    
    def is_configured(self) -> bool:
        return self._enabled
    
    def send(self, message: NotificationMessage) -> bool:
        """发送桌面通知"""
        try:
            # Windows下使用win10toast
            try:
                from win10toast import ToastNotifier
                toaster = ToastNotifier()
                toaster.show_toast(
                    message.title,
                    message.content[:256],  # 限制长度
                    duration=5,
                    threaded=True
                )
                logger.info(f"桌面通知发送成功: {message.title}")
                return True
            except ImportError:
                pass
            
            # macOS使用pync
            try:
                import pync
                pync.notify(
                    message.content[:256],
                    title=message.title,
                    appIcon=""
                )
                logger.info(f"桌面通知发送成功: {message.title}")
                return True
            except ImportError:
                pass
            
            # Linux使用notify2
            try:
                import notify2
                notify2.init("QuantTrader")
                n = notify2.Notification(message.title, message.content[:256])
                n.show()
                logger.info(f"桌面通知发送成功: {message.title}")
                return True
            except ImportError:
                pass
            
            # 都不支持，打印到控制台
            print(f"\n[通知] {message.title}: {message.content}\n")
            return True
            
        except Exception as e:
            logger.error(f"桌面通知发送异常: {e}")
            return False


class NotificationEngine:
    """
    通知引擎
    
    统一管理多渠道通知发送
    """
    
    def __init__(self, config: NotificationConfig = None):
        """
        初始化通知引擎
        
        Args:
            config: 通知配置
        """
        self._config = config or NotificationConfig()
        self._senders: Dict[NotificationChannel, NotificationSender] = {}
        self._message_queue: queue.Queue = queue.Queue()
        self._executor = ThreadPoolExecutor(max_workers=3)
        self._running = False
        self._worker_thread: Optional[threading.Thread] = None
        self._callbacks: List[Callable[[NotificationMessage, bool], None]] = []
        
        # 初始化发送器
        self._init_senders()
    
    def _init_senders(self):
        """初始化发送器"""
        # Telegram
        tg_sender = TelegramSender(
            self._config.telegram_token,
            self._config.telegram_chat_id
        )
        self._senders[NotificationChannel.TELEGRAM] = tg_sender
        
        # 企业微信
        wc_sender = WeChatWorkSender(self._config.wechat_webhook_url)
        self._senders[NotificationChannel.WECHAT] = wc_sender
        
        # PushPlus
        pp_sender = PushPlusSender(self._config.pushplus_token)
        self._senders[NotificationChannel.PUSHPLUS] = pp_sender
        
        # Server酱
        sc_sender = ServerChanSender(self._config.serverchan_key)
        self._senders[NotificationChannel.SERVERCHAN] = sc_sender
        
        # 邮件
        email_sender = EmailSender(
            self._config.email_smtp_server,
            self._config.email_smtp_port,
            self._config.email_username,
            self._config.email_password,
            self._config.email_to
        )
        self._senders[NotificationChannel.EMAIL] = email_sender
        
        # 桌面通知
        self._senders[NotificationChannel.DESKTOP] = DesktopSender()
    
    def configure_telegram(self, token: str, chat_id: str):
        """配置Telegram"""
        self._config.telegram_enabled = True
        self._config.telegram_token = token
        self._config.telegram_chat_id = chat_id
        sender = self._senders.get(NotificationChannel.TELEGRAM)
        if isinstance(sender, TelegramSender):
            sender.configure(token, chat_id)
    
    def configure_wechat(self, webhook_url: str):
        """配置企业微信"""
        self._config.wechat_enabled = True
        self._config.wechat_webhook_url = webhook_url
        sender = self._senders.get(NotificationChannel.WECHAT)
        if isinstance(sender, WeChatWorkSender):
            sender.configure(webhook_url)
    
    def configure_pushplus(self, token: str):
        """配置PushPlus"""
        self._config.pushplus_enabled = True
        self._config.pushplus_token = token
        sender = self._senders.get(NotificationChannel.PUSHPLUS)
        if isinstance(sender, PushPlusSender):
            sender.configure(token)
    
    def configure_serverchan(self, key: str):
        """配置Server酱"""
        self._config.serverchan_enabled = True
        self._config.serverchan_key = key
        sender = self._senders.get(NotificationChannel.SERVERCHAN)
        if isinstance(sender, ServerChanSender):
            sender.configure(key)
    
    def configure_email(
        self,
        smtp_server: str,
        smtp_port: int,
        username: str,
        password: str,
        to_addr: str
    ):
        """配置邮件"""
        self._config.email_enabled = True
        self._config.email_smtp_server = smtp_server
        self._config.email_smtp_port = smtp_port
        self._config.email_username = username
        self._config.email_password = password
        self._config.email_to = to_addr
        sender = self._senders.get(NotificationChannel.EMAIL)
        if isinstance(sender, EmailSender):
            sender.configure(smtp_server, smtp_port, username, password, to_addr)
    
    def enable_channel(self, channel: NotificationChannel, enabled: bool = True):
        """启用/禁用渠道"""
        if channel == NotificationChannel.TELEGRAM:
            self._config.telegram_enabled = enabled
        elif channel == NotificationChannel.WECHAT:
            self._config.wechat_enabled = enabled
        elif channel == NotificationChannel.PUSHPLUS:
            self._config.pushplus_enabled = enabled
        elif channel == NotificationChannel.SERVERCHAN:
            self._config.serverchan_enabled = enabled
        elif channel == NotificationChannel.EMAIL:
            self._config.email_enabled = enabled
        elif channel == NotificationChannel.DESKTOP:
            self._config.desktop_enabled = enabled
    
    def add_callback(self, callback: Callable[[NotificationMessage, bool], None]):
        """添加发送完成回调"""
        self._callbacks.append(callback)
    
    def send(
        self,
        title: str,
        content: str,
        level: NotificationLevel = NotificationLevel.INFO,
        channels: List[NotificationChannel] = None
    ) -> Dict[NotificationChannel, bool]:
        """
        发送通知（同步）
        
        Args:
            title: 标题
            content: 内容
            level: 通知级别
            channels: 指定渠道，None则使用所有已启用渠道
            
        Returns:
            各渠道发送结果
        """
        message = NotificationMessage(
            title=title,
            content=content,
            level=level
        )
        
        # 确定要发送的渠道
        if channels is None:
            channels = self._get_enabled_channels()
        
        results = {}
        for channel in channels:
            sender = self._senders.get(channel)
            if sender and sender.is_configured():
                message.channel = channel
                try:
                    success = sender.send(message)
                    results[channel] = success
                    
                    # 触发回调
                    for cb in self._callbacks:
                        try:
                            cb(message, success)
                        except Exception as e:
                            logger.error(f"回调执行失败: {e}")
                            
                except Exception as e:
                    logger.error(f"发送失败 [{channel.value}]: {e}")
                    results[channel] = False
        
        return results
    
    def send_async(
        self,
        title: str,
        content: str,
        level: NotificationLevel = NotificationLevel.INFO,
        channels: List[NotificationChannel] = None
    ):
        """
        异步发送通知
        
        Args:
            title: 标题
            content: 内容
            level: 通知级别
            channels: 指定渠道
        """
        message = NotificationMessage(
            title=title,
            content=content,
            level=level
        )
        
        if channels is None:
            channels = self._get_enabled_channels()
        
        for channel in channels:
            message_copy = NotificationMessage(
                title=message.title,
                content=message.content,
                level=message.level,
                timestamp=message.timestamp,
                channel=channel
            )
            self._executor.submit(self._send_single, message_copy, channel)
    
    def _send_single(self, message: NotificationMessage, channel: NotificationChannel):
        """发送单个消息"""
        sender = self._senders.get(channel)
        if sender and sender.is_configured():
            try:
                success = sender.send(message)
                for cb in self._callbacks:
                    try:
                        cb(message, success)
                    except:
                        pass
            except Exception as e:
                logger.error(f"异步发送失败 [{channel.value}]: {e}")
    
    def _get_enabled_channels(self) -> List[NotificationChannel]:
        """获取已启用的渠道"""
        channels = []
        
        if self._config.telegram_enabled:
            channels.append(NotificationChannel.TELEGRAM)
        if self._config.wechat_enabled:
            channels.append(NotificationChannel.WECHAT)
        if self._config.pushplus_enabled:
            channels.append(NotificationChannel.PUSHPLUS)
        if self._config.serverchan_enabled:
            channels.append(NotificationChannel.SERVERCHAN)
        if self._config.email_enabled:
            channels.append(NotificationChannel.EMAIL)
        if self._config.desktop_enabled:
            channels.append(NotificationChannel.DESKTOP)
        
        return channels
    
    def get_config(self) -> NotificationConfig:
        """获取当前配置"""
        return self._config
    
    def set_config(self, config: NotificationConfig):
        """设置配置"""
        self._config = config
        self._init_senders()
    
    def test_channel(self, channel: NotificationChannel) -> bool:
        """
        测试渠道是否正常工作
        
        Args:
            channel: 要测试的渠道
            
        Returns:
            是否成功
        """
        return self.send(
            title="QuantTrader 测试通知",
            content="这是一条测试消息，如果您收到此消息说明通知配置成功！",
            level=NotificationLevel.INFO,
            channels=[channel]
        ).get(channel, False)
    
    def shutdown(self):
        """关闭引擎"""
        self._executor.shutdown(wait=False)


def load_notification_config(filepath: str = "config/notification.json") -> NotificationConfig:
    """
    从文件加载通知配置
    
    Args:
        filepath: 配置文件路径
        
    Returns:
        NotificationConfig对象
    """
    try:
        if os.path.exists(filepath):
            with open(filepath, 'r', encoding='utf-8') as f:
                data = json.load(f)
                return NotificationConfig.from_dict(data)
    except Exception as e:
        logger.error(f"加载通知配置失败: {e}")
    
    return NotificationConfig()


def save_notification_config(config: NotificationConfig, filepath: str = "config/notification.json"):
    """
    保存通知配置到文件
    
    Args:
        config: NotificationConfig对象
        filepath: 配置文件路径
    """
    try:
        os.makedirs(os.path.dirname(filepath), exist_ok=True)
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(config.to_dict(), f, indent=2, ensure_ascii=False)
    except Exception as e:
        logger.error(f"保存通知配置失败: {e}")


# 全局实例
_notification_engine: Optional[NotificationEngine] = None


def get_notification_engine() -> NotificationEngine:
    """获取全局通知引擎实例"""
    global _notification_engine
    if _notification_engine is None:
        config = load_notification_config()
        _notification_engine = NotificationEngine(config)
    return _notification_engine


def notify(
    title: str,
    content: str,
    level: NotificationLevel = NotificationLevel.INFO
):
    """
    快捷通知函数
    
    Args:
        title: 标题
        content: 内容
        level: 级别
    """
    engine = get_notification_engine()
    engine.send_async(title, content, level)
