"""
通知管理模块

支持多渠道通知:
- 系统托盘通知
- 邮件通知
- 企业微信/钉钉Webhook
- 声音提醒

Author: qiaoxinqiu
Date: 2025-01-22
"""

import json
import smtplib
import logging
import threading
import winsound
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from enum import Enum
from pathlib import Path
from typing import Dict, List, Optional, Any
from queue import Queue

import requests

logger = logging.getLogger(__name__)


class NotificationLevel(Enum):
    """通知级别"""
    INFO = "info"
    WARNING = "warning"
    SUCCESS = "success"
    ERROR = "error"
    CRITICAL = "critical"


class NotificationChannel(Enum):
    """通知渠道"""
    SYSTEM = "system"        # 系统托盘
    EMAIL = "email"          # 邮件
    WECHAT = "wechat"        # 企业微信
    DINGTALK = "dingtalk"    # 钉钉
    SOUND = "sound"          # 声音


@dataclass
class Notification:
    """通知消息"""
    title: str
    message: str
    level: NotificationLevel = NotificationLevel.INFO
    channel: Optional[NotificationChannel] = None  # None = 所有渠道
    timestamp: datetime = field(default_factory=datetime.now)
    data: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> dict:
        return {
            'title': self.title,
            'message': self.message,
            'level': self.level.value,
            'channel': self.channel.value if self.channel else None,
            'timestamp': self.timestamp.isoformat(),
            'data': self.data,
        }


@dataclass
class NotificationConfig:
    """通知配置"""
    # 启用的渠道
    enabled_channels: List[NotificationChannel] = field(default_factory=lambda: [
        NotificationChannel.SYSTEM,
        NotificationChannel.SOUND,
    ])
    
    # 最低通知级别
    min_level: NotificationLevel = NotificationLevel.INFO
    
    # 静默时段 (格式: "HH:MM-HH:MM")
    quiet_hours: Optional[str] = None
    
    # 邮件配置
    email_smtp_host: str = ""
    email_smtp_port: int = 587
    email_username: str = ""
    email_password: str = ""
    email_recipients: List[str] = field(default_factory=list)
    
    # 企业微信配置
    wechat_webhook_url: str = ""
    
    # 钉钉配置
    dingtalk_webhook_url: str = ""
    dingtalk_secret: str = ""
    
    # 声音配置
    sound_enabled: bool = True
    sound_file: Optional[str] = None  # 自定义声音文件


class NotificationSender(ABC):
    """通知发送器基类"""
    
    @abstractmethod
    def send(self, notification: Notification) -> bool:
        """发送通知"""
        pass
    
    @abstractmethod
    def is_available(self) -> bool:
        """检查是否可用"""
        pass


class SystemNotificationSender(NotificationSender):
    """系统托盘通知"""
    
    def __init__(self):
        self._tray_icon = None
    
    def set_tray_icon(self, tray_icon):
        """设置托盘图标引用"""
        self._tray_icon = tray_icon
    
    def send(self, notification: Notification) -> bool:
        try:
            if self._tray_icon:
                # 使用 Qt 托盘图标
                from PyQt6.QtWidgets import QSystemTrayIcon
                
                icon_map = {
                    NotificationLevel.INFO: QSystemTrayIcon.MessageIcon.Information,
                    NotificationLevel.WARNING: QSystemTrayIcon.MessageIcon.Warning,
                    NotificationLevel.SUCCESS: QSystemTrayIcon.MessageIcon.Information,
                    NotificationLevel.ERROR: QSystemTrayIcon.MessageIcon.Critical,
                    NotificationLevel.CRITICAL: QSystemTrayIcon.MessageIcon.Critical,
                }
                
                self._tray_icon.showMessage(
                    notification.title,
                    notification.message,
                    icon_map.get(notification.level, QSystemTrayIcon.MessageIcon.Information),
                    5000  # 5秒
                )
                return True
            else:
                # 使用 Windows 原生通知 (需要 win10toast)
                try:
                    from win10toast import ToastNotifier
                    toaster = ToastNotifier()
                    toaster.show_toast(
                        notification.title,
                        notification.message,
                        duration=5,
                        threaded=True
                    )
                    return True
                except ImportError:
                    logger.warning("win10toast 未安装，无法发送系统通知")
                    return False
                    
        except Exception as e:
            logger.error(f"发送系统通知失败: {e}")
            return False
    
    def is_available(self) -> bool:
        return True


class EmailNotificationSender(NotificationSender):
    """邮件通知"""
    
    def __init__(self, config: NotificationConfig):
        self.config = config
    
    def send(self, notification: Notification) -> bool:
        if not self.is_available():
            return False
        
        try:
            msg = MIMEMultipart('alternative')
            msg['Subject'] = f"[{notification.level.value.upper()}] {notification.title}"
            msg['From'] = self.config.email_username
            msg['To'] = ", ".join(self.config.email_recipients)
            
            # 纯文本内容
            text_content = f"""
{notification.title}
{'=' * 50}

{notification.message}

时间: {notification.timestamp.strftime('%Y-%m-%d %H:%M:%S')}
级别: {notification.level.value}
"""
            
            # HTML内容
            level_colors = {
                NotificationLevel.INFO: "#2196F3",
                NotificationLevel.WARNING: "#FF9800",
                NotificationLevel.SUCCESS: "#4CAF50",
                NotificationLevel.ERROR: "#F44336",
                NotificationLevel.CRITICAL: "#9C27B0",
            }
            
            html_content = f"""
<html>
<body style="font-family: Arial, sans-serif; padding: 20px;">
    <div style="background-color: {level_colors.get(notification.level, '#2196F3')}; 
                color: white; padding: 15px; border-radius: 5px;">
        <h2 style="margin: 0;">{notification.title}</h2>
    </div>
    <div style="padding: 20px; background-color: #f5f5f5; border-radius: 0 0 5px 5px;">
        <p style="font-size: 14px; line-height: 1.6;">{notification.message}</p>
        <hr style="border: none; border-top: 1px solid #ddd;">
        <p style="color: #666; font-size: 12px;">
            时间: {notification.timestamp.strftime('%Y-%m-%d %H:%M:%S')}<br>
            级别: {notification.level.value}
        </p>
    </div>
</body>
</html>
"""
            
            msg.attach(MIMEText(text_content, 'plain'))
            msg.attach(MIMEText(html_content, 'html'))
            
            # 发送邮件
            with smtplib.SMTP(self.config.email_smtp_host, self.config.email_smtp_port) as server:
                server.starttls()
                server.login(self.config.email_username, self.config.email_password)
                server.send_message(msg)
            
            logger.info(f"邮件通知已发送: {notification.title}")
            return True
            
        except Exception as e:
            logger.error(f"发送邮件通知失败: {e}")
            return False
    
    def is_available(self) -> bool:
        return bool(
            self.config.email_smtp_host and 
            self.config.email_username and 
            self.config.email_password and
            self.config.email_recipients
        )


class WeChatNotificationSender(NotificationSender):
    """企业微信通知"""
    
    def __init__(self, config: NotificationConfig):
        self.config = config
    
    def send(self, notification: Notification) -> bool:
        if not self.is_available():
            return False
        
        try:
            # 构建消息体
            payload = {
                "msgtype": "markdown",
                "markdown": {
                    "content": f"""### {notification.title}
                    
{notification.message}

> 时间: {notification.timestamp.strftime('%Y-%m-%d %H:%M:%S')}
> 级别: <font color="{'warning' if notification.level in [NotificationLevel.WARNING, NotificationLevel.ERROR] else 'info'}">{notification.level.value}</font>
"""
                }
            }
            
            response = requests.post(
                self.config.wechat_webhook_url,
                json=payload,
                timeout=10
            )
            
            result = response.json()
            if result.get('errcode') == 0:
                logger.info(f"企业微信通知已发送: {notification.title}")
                return True
            else:
                logger.error(f"企业微信通知发送失败: {result}")
                return False
                
        except Exception as e:
            logger.error(f"发送企业微信通知失败: {e}")
            return False
    
    def is_available(self) -> bool:
        return bool(self.config.wechat_webhook_url)


class DingTalkNotificationSender(NotificationSender):
    """钉钉通知"""
    
    def __init__(self, config: NotificationConfig):
        self.config = config
    
    def send(self, notification: Notification) -> bool:
        if not self.is_available():
            return False
        
        try:
            import time
            import hmac
            import hashlib
            import base64
            import urllib.parse
            
            # 签名
            timestamp = str(round(time.time() * 1000))
            secret = self.config.dingtalk_secret
            
            if secret:
                string_to_sign = f'{timestamp}\n{secret}'
                hmac_code = hmac.new(
                    secret.encode('utf-8'),
                    string_to_sign.encode('utf-8'),
                    digestmod=hashlib.sha256
                ).digest()
                sign = urllib.parse.quote_plus(base64.b64encode(hmac_code))
                url = f"{self.config.dingtalk_webhook_url}&timestamp={timestamp}&sign={sign}"
            else:
                url = self.config.dingtalk_webhook_url
            
            # 构建消息体
            payload = {
                "msgtype": "markdown",
                "markdown": {
                    "title": notification.title,
                    "text": f"""### {notification.title}

{notification.message}

---
- 时间: {notification.timestamp.strftime('%Y-%m-%d %H:%M:%S')}
- 级别: {notification.level.value}
"""
                }
            }
            
            response = requests.post(url, json=payload, timeout=10)
            result = response.json()
            
            if result.get('errcode') == 0:
                logger.info(f"钉钉通知已发送: {notification.title}")
                return True
            else:
                logger.error(f"钉钉通知发送失败: {result}")
                return False
                
        except Exception as e:
            logger.error(f"发送钉钉通知失败: {e}")
            return False
    
    def is_available(self) -> bool:
        return bool(self.config.dingtalk_webhook_url)


class SoundNotificationSender(NotificationSender):
    """声音通知"""
    
    def __init__(self, config: NotificationConfig):
        self.config = config
    
    def send(self, notification: Notification) -> bool:
        if not self.config.sound_enabled:
            return False
        
        try:
            if self.config.sound_file and Path(self.config.sound_file).exists():
                # 播放自定义声音
                winsound.PlaySound(self.config.sound_file, winsound.SND_FILENAME | winsound.SND_ASYNC)
            else:
                # 播放系统声音
                sound_map = {
                    NotificationLevel.INFO: winsound.MB_OK,
                    NotificationLevel.WARNING: winsound.MB_ICONEXCLAMATION,
                    NotificationLevel.SUCCESS: winsound.MB_OK,
                    NotificationLevel.ERROR: winsound.MB_ICONHAND,
                    NotificationLevel.CRITICAL: winsound.MB_ICONHAND,
                }
                winsound.MessageBeep(sound_map.get(notification.level, winsound.MB_OK))
            
            return True
        except Exception as e:
            logger.error(f"播放声音失败: {e}")
            return False
    
    def is_available(self) -> bool:
        return self.config.sound_enabled


class NotificationManager:
    """
    通知管理器
    
    统一管理所有通知渠道，支持异步发送
    """
    
    CONFIG_FILE = Path("config/notification.json")
    
    def __init__(self, config: Optional[NotificationConfig] = None):
        self.config = config or NotificationConfig()
        self._senders: Dict[NotificationChannel, NotificationSender] = {}
        self._queue: Queue = Queue()
        self._worker_thread: Optional[threading.Thread] = None
        self._running = False
        self._history: List[Notification] = []
        self._max_history = 100
        
        self._init_senders()
        self._load_config()
    
    def _init_senders(self):
        """初始化发送器"""
        self._senders = {
            NotificationChannel.SYSTEM: SystemNotificationSender(),
            NotificationChannel.EMAIL: EmailNotificationSender(self.config),
            NotificationChannel.WECHAT: WeChatNotificationSender(self.config),
            NotificationChannel.DINGTALK: DingTalkNotificationSender(self.config),
            NotificationChannel.SOUND: SoundNotificationSender(self.config),
        }
    
    def _load_config(self):
        """加载配置"""
        try:
            if self.CONFIG_FILE.exists():
                with open(self.CONFIG_FILE, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                
                # 更新配置
                if 'enabled_channels' in data:
                    self.config.enabled_channels = [
                        NotificationChannel(ch) for ch in data['enabled_channels']
                    ]
                if 'min_level' in data:
                    self.config.min_level = NotificationLevel(data['min_level'])
                if 'quiet_hours' in data:
                    self.config.quiet_hours = data['quiet_hours']
                
                # 邮件配置
                if 'email' in data:
                    email_cfg = data['email']
                    self.config.email_smtp_host = email_cfg.get('smtp_host', '')
                    self.config.email_smtp_port = email_cfg.get('smtp_port', 587)
                    self.config.email_username = email_cfg.get('username', '')
                    self.config.email_password = email_cfg.get('password', '')
                    self.config.email_recipients = email_cfg.get('recipients', [])
                
                # 企业微信配置
                if 'wechat' in data:
                    self.config.wechat_webhook_url = data['wechat'].get('webhook_url', '')
                
                # 钉钉配置
                if 'dingtalk' in data:
                    self.config.dingtalk_webhook_url = data['dingtalk'].get('webhook_url', '')
                    self.config.dingtalk_secret = data['dingtalk'].get('secret', '')
                
                # 声音配置
                if 'sound' in data:
                    self.config.sound_enabled = data['sound'].get('enabled', True)
                    self.config.sound_file = data['sound'].get('file')
                
                # 重新初始化发送器
                self._init_senders()
                
                logger.info("通知配置已加载")
                
        except Exception as e:
            logger.warning(f"加载通知配置失败: {e}")
    
    def save_config(self):
        """保存配置"""
        try:
            self.CONFIG_FILE.parent.mkdir(parents=True, exist_ok=True)
            
            data = {
                'enabled_channels': [ch.value for ch in self.config.enabled_channels],
                'min_level': self.config.min_level.value,
                'quiet_hours': self.config.quiet_hours,
                'email': {
                    'smtp_host': self.config.email_smtp_host,
                    'smtp_port': self.config.email_smtp_port,
                    'username': self.config.email_username,
                    'password': self.config.email_password,
                    'recipients': self.config.email_recipients,
                },
                'wechat': {
                    'webhook_url': self.config.wechat_webhook_url,
                },
                'dingtalk': {
                    'webhook_url': self.config.dingtalk_webhook_url,
                    'secret': self.config.dingtalk_secret,
                },
                'sound': {
                    'enabled': self.config.sound_enabled,
                    'file': self.config.sound_file,
                },
            }
            
            with open(self.CONFIG_FILE, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
                
            logger.info("通知配置已保存")
            
        except Exception as e:
            logger.error(f"保存通知配置失败: {e}")
    
    def set_tray_icon(self, tray_icon):
        """设置托盘图标引用"""
        if NotificationChannel.SYSTEM in self._senders:
            self._senders[NotificationChannel.SYSTEM].set_tray_icon(tray_icon)
    
    def start(self):
        """启动通知服务"""
        if self._running:
            return
        
        self._running = True
        self._worker_thread = threading.Thread(target=self._worker, daemon=True)
        self._worker_thread.start()
        logger.info("通知服务已启动")
    
    def stop(self):
        """停止通知服务"""
        self._running = False
        if self._worker_thread:
            self._queue.put(None)  # 发送停止信号
            self._worker_thread.join(timeout=5)
        logger.info("通知服务已停止")
    
    def _worker(self):
        """工作线程"""
        while self._running:
            try:
                notification = self._queue.get(timeout=1)
                if notification is None:
                    break
                self._send_notification(notification)
            except:
                pass  # 超时，继续循环
    
    def _is_quiet_time(self) -> bool:
        """检查是否在静默时段"""
        if not self.config.quiet_hours:
            return False
        
        try:
            start_str, end_str = self.config.quiet_hours.split('-')
            start_hour, start_min = map(int, start_str.split(':'))
            end_hour, end_min = map(int, end_str.split(':'))
            
            now = datetime.now()
            current_minutes = now.hour * 60 + now.minute
            start_minutes = start_hour * 60 + start_min
            end_minutes = end_hour * 60 + end_min
            
            if start_minutes <= end_minutes:
                return start_minutes <= current_minutes <= end_minutes
            else:
                # 跨午夜
                return current_minutes >= start_minutes or current_minutes <= end_minutes
                
        except Exception as e:
            logger.warning(f"解析静默时段失败: {e}")
            return False
    
    def _should_send(self, notification: Notification) -> bool:
        """检查是否应该发送通知"""
        # 检查级别
        level_order = [
            NotificationLevel.INFO,
            NotificationLevel.SUCCESS,
            NotificationLevel.WARNING,
            NotificationLevel.ERROR,
            NotificationLevel.CRITICAL,
        ]
        
        if level_order.index(notification.level) < level_order.index(self.config.min_level):
            return False
        
        # 检查静默时段
        if self._is_quiet_time():
            # 静默时段仍允许严重级别通知
            if notification.level not in [NotificationLevel.ERROR, NotificationLevel.CRITICAL]:
                return False
        
        return True
    
    def _send_notification(self, notification: Notification):
        """发送通知到所有启用的渠道"""
        if not self._should_send(notification):
            return
        
        # 记录历史
        self._history.append(notification)
        if len(self._history) > self._max_history:
            self._history = self._history[-self._max_history:]
        
        # 确定要发送的渠道
        if notification.channel:
            channels = [notification.channel]
        else:
            channels = self.config.enabled_channels
        
        # 发送到各渠道
        for channel in channels:
            if channel in self._senders:
                sender = self._senders[channel]
                if sender.is_available():
                    try:
                        sender.send(notification)
                    except Exception as e:
                        logger.error(f"发送通知到 {channel.value} 失败: {e}")
    
    def notify(
        self,
        title: str,
        message: str,
        level: NotificationLevel = NotificationLevel.INFO,
        channel: Optional[NotificationChannel] = None,
        data: Optional[Dict] = None,
        async_send: bool = True
    ):
        """
        发送通知
        
        Args:
            title: 通知标题
            message: 通知内容
            level: 通知级别
            channel: 指定渠道 (None = 所有启用的渠道)
            data: 附加数据
            async_send: 是否异步发送
        """
        notification = Notification(
            title=title,
            message=message,
            level=level,
            channel=channel,
            data=data or {}
        )
        
        if async_send and self._running:
            self._queue.put(notification)
        else:
            self._send_notification(notification)
    
    def notify_signal(
        self,
        stock_code: str,
        stock_name: str,
        signal_type: str,
        confidence: float,
        price: float,
        reasons: List[str]
    ):
        """
        发送交易信号通知
        
        Args:
            stock_code: 股票代码
            stock_name: 股票名称
            signal_type: 信号类型 (强烈买入/买入/卖出/强烈卖出)
            confidence: 置信度
            price: 当前价格
            reasons: 信号原因
        """
        # 确定级别
        if '强烈' in signal_type:
            level = NotificationLevel.WARNING
        else:
            level = NotificationLevel.INFO
        
        # 构建消息
        title = f"📊 {signal_type} - {stock_name}({stock_code})"
        message = f"""
信号: {signal_type}
价格: ¥{price:.2f}
置信度: {confidence:.1f}%

推荐理由:
{''.join(f'• {r}' + chr(10) for r in reasons[:5])}
"""
        
        self.notify(
            title=title,
            message=message,
            level=level,
            data={
                'stock_code': stock_code,
                'stock_name': stock_name,
                'signal_type': signal_type,
                'confidence': confidence,
                'price': price,
            }
        )
    
    def get_history(self) -> List[Notification]:
        """获取通知历史"""
        return self._history.copy()
    
    def clear_history(self):
        """清除通知历史"""
        self._history.clear()


# ============ 全局实例 ============

_notification_manager: Optional[NotificationManager] = None


def get_notification_manager() -> NotificationManager:
    """获取全局通知管理器"""
    global _notification_manager
    if _notification_manager is None:
        _notification_manager = NotificationManager()
    return _notification_manager


def notify(
    title: str,
    message: str,
    level: NotificationLevel = NotificationLevel.INFO,
    **kwargs
):
    """快捷通知函数"""
    get_notification_manager().notify(title, message, level, **kwargs)


def notify_info(title: str, message: str):
    """发送信息通知"""
    notify(title, message, NotificationLevel.INFO)


def notify_warning(title: str, message: str):
    """发送警告通知"""
    notify(title, message, NotificationLevel.WARNING)


def notify_error(title: str, message: str):
    """发送错误通知"""
    notify(title, message, NotificationLevel.ERROR)


def notify_success(title: str, message: str):
    """发送成功通知"""
    notify(title, message, NotificationLevel.SUCCESS)
