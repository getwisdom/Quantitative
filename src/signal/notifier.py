# -*- coding: utf-8 -*-
"""
信号通知模块

支持多种通知方式推送交易信号。

通知渠道:
1. 控制台输出 - 彩色日志
2. 声音提醒 - 系统蜂鸣
3. 桌面通知 - Windows Toast
4. 邮件通知 - SMTP
5. 微信推送 - Server酱/PushPlus
6. 钉钉推送 - Webhook

Author: QuantTrader Team
Date: 2026-01-21
"""

import threading
import time
import json
import smtplib
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from enum import Enum
from typing import Dict, List, Optional, Callable, Any
import logging

logger = logging.getLogger(__name__)


class NotifyChannel(Enum):
    """通知渠道"""
    CONSOLE = "console"           # 控制台
    SOUND = "sound"               # 声音
    DESKTOP = "desktop"           # 桌面通知
    EMAIL = "email"               # 邮件
    WECHAT = "wechat"             # 微信(Server酱)
    PUSHPLUS = "pushplus"         # PushPlus
    DINGTALK = "dingtalk"         # 钉钉
    TELEGRAM = "telegram"         # Telegram


@dataclass
class NotifyConfig:
    """通知配置"""
    # 邮件配置
    smtp_host: str = ""
    smtp_port: int = 465
    smtp_user: str = ""
    smtp_password: str = ""
    email_to: str = ""
    
    # 微信Server酱配置
    serverchan_key: str = ""
    
    # PushPlus配置  
    pushplus_token: str = ""
    
    # 钉钉配置
    dingtalk_webhook: str = ""
    dingtalk_secret: str = ""
    
    # Telegram配置
    telegram_bot_token: str = ""
    telegram_chat_id: str = ""


class BaseNotifier(ABC):
    """通知器基类"""
    
    channel: NotifyChannel = NotifyChannel.CONSOLE
    
    @abstractmethod
    def send(self, title: str, content: str, **kwargs) -> bool:
        """
        发送通知
        
        Args:
            title: 通知标题
            content: 通知内容
            
        Returns:
            是否发送成功
        """
        pass


class ConsoleNotifier(BaseNotifier):
    """控制台通知器"""
    
    channel = NotifyChannel.CONSOLE
    
    # ANSI颜色代码
    COLORS = {
        'red': '\033[91m',
        'green': '\033[92m',
        'yellow': '\033[93m',
        'blue': '\033[94m',
        'purple': '\033[95m',
        'cyan': '\033[96m',
        'reset': '\033[0m',
        'bold': '\033[1m',
    }
    
    def send(self, title: str, content: str, **kwargs) -> bool:
        try:
            signal_type = kwargs.get('signal_type', '')
            
            # 根据信号类型选择颜色
            if '买' in signal_type or '买' in title:
                color = self.COLORS['green']
            elif '卖' in signal_type or '卖' in title:
                color = self.COLORS['red']
            else:
                color = self.COLORS['cyan']
            
            # 分隔线
            sep = "=" * 50
            
            print(f"\n{color}{self.COLORS['bold']}{sep}")
            print(f"  {title}")
            print(sep)
            print(content)
            print(f"{sep}{self.COLORS['reset']}\n")
            
            return True
        except Exception as e:
            logger.error(f"控制台通知失败: {e}")
            return False


class SoundNotifier(BaseNotifier):
    """声音通知器"""
    
    channel = NotifyChannel.SOUND
    
    def __init__(self, buy_sound: str = None, sell_sound: str = None):
        """
        Args:
            buy_sound: 买入信号音效文件路径
            sell_sound: 卖出信号音效文件路径
        """
        self.buy_sound = buy_sound
        self.sell_sound = sell_sound
    
    def send(self, title: str, content: str, **kwargs) -> bool:
        try:
            signal_type = kwargs.get('signal_type', '')
            
            # 使用Windows系统蜂鸣
            import winsound
            
            if '买' in signal_type or '买' in title:
                # 买入信号：上升音调
                for freq in [500, 700, 900]:
                    winsound.Beep(freq, 150)
            elif '卖' in signal_type or '卖' in title:
                # 卖出信号：下降音调
                for freq in [900, 700, 500]:
                    winsound.Beep(freq, 150)
            else:
                # 普通通知
                winsound.Beep(600, 300)
            
            return True
        except ImportError:
            # 非Windows系统
            print('\a')  # 系统铃声
            return True
        except Exception as e:
            logger.error(f"声音通知失败: {e}")
            return False


class DesktopNotifier(BaseNotifier):
    """桌面通知器（Windows Toast）"""
    
    channel = NotifyChannel.DESKTOP
    
    def send(self, title: str, content: str, **kwargs) -> bool:
        try:
            # 尝试使用 win10toast
            try:
                from win10toast import ToastNotifier
                toaster = ToastNotifier()
                toaster.show_toast(
                    title,
                    content[:250],  # 限制长度
                    duration=5,
                    threaded=True
                )
                return True
            except ImportError:
                pass
            
            # 尝试使用 plyer
            try:
                from plyer import notification
                notification.notify(
                    title=title,
                    message=content[:250],
                    timeout=5
                )
                return True
            except ImportError:
                pass
            
            # 使用 Windows PowerShell
            import subprocess
            ps_script = f'''
            [Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] | Out-Null
            $template = [Windows.UI.Notifications.ToastNotificationManager]::GetTemplateContent([Windows.UI.Notifications.ToastTemplateType]::ToastText02)
            $textNodes = $template.GetElementsByTagName("text")
            $textNodes.Item(0).AppendChild($template.CreateTextNode("{title}")) | Out-Null
            $textNodes.Item(1).AppendChild($template.CreateTextNode("{content[:200]}")) | Out-Null
            $toast = [Windows.UI.Notifications.ToastNotification]::new($template)
            [Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier("QuantTrader").Show($toast)
            '''
            subprocess.run(['powershell', '-Command', ps_script], 
                         capture_output=True, timeout=5)
            return True
            
        except Exception as e:
            logger.error(f"桌面通知失败: {e}")
            return False


class EmailNotifier(BaseNotifier):
    """邮件通知器"""
    
    channel = NotifyChannel.EMAIL
    
    def __init__(self, config: NotifyConfig):
        self.config = config
    
    def send(self, title: str, content: str, **kwargs) -> bool:
        if not all([self.config.smtp_host, self.config.smtp_user, 
                   self.config.smtp_password, self.config.email_to]):
            logger.warning("邮件配置不完整")
            return False
        
        try:
            # 创建邮件
            msg = MIMEMultipart('alternative')
            msg['Subject'] = f"[QuantTrader] {title}"
            msg['From'] = self.config.smtp_user
            msg['To'] = self.config.email_to
            
            # HTML格式内容
            html_content = f"""
            <html>
            <head>
                <style>
                    body {{ font-family: Arial, sans-serif; }}
                    .signal-box {{
                        border: 2px solid #333;
                        border-radius: 10px;
                        padding: 15px;
                        margin: 10px 0;
                        background: #f5f5f5;
                    }}
                    .buy {{ border-color: #28a745; background: #d4edda; }}
                    .sell {{ border-color: #dc3545; background: #f8d7da; }}
                    .title {{ font-size: 18px; font-weight: bold; margin-bottom: 10px; }}
                    .content {{ white-space: pre-wrap; }}
                    .time {{ color: #666; font-size: 12px; margin-top: 10px; }}
                </style>
            </head>
            <body>
                <div class="signal-box {'buy' if '买' in title else 'sell' if '卖' in title else ''}">
                    <div class="title">{title}</div>
                    <div class="content">{content}</div>
                    <div class="time">发送时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</div>
                </div>
            </body>
            </html>
            """
            
            msg.attach(MIMEText(content, 'plain', 'utf-8'))
            msg.attach(MIMEText(html_content, 'html', 'utf-8'))
            
            # 发送邮件
            with smtplib.SMTP_SSL(self.config.smtp_host, self.config.smtp_port) as server:
                server.login(self.config.smtp_user, self.config.smtp_password)
                server.send_message(msg)
            
            logger.info(f"邮件发送成功: {title}")
            return True
            
        except Exception as e:
            logger.error(f"邮件发送失败: {e}")
            return False


class WeChatNotifier(BaseNotifier):
    """
    微信通知器（Server酱）
    
    使用 https://sct.ftqq.com/ 的Server酱服务
    需要先在网站上绑定微信，获取SendKey
    """
    
    channel = NotifyChannel.WECHAT
    
    def __init__(self, sendkey: str):
        """
        Args:
            sendkey: Server酱的SendKey
        """
        self.sendkey = sendkey
    
    def send(self, title: str, content: str, **kwargs) -> bool:
        if not self.sendkey:
            logger.warning("Server酱SendKey未配置")
            return False
        
        try:
            import requests
            
            url = f"https://sctapi.ftqq.com/{self.sendkey}.send"
            data = {
                'title': title[:256],
                'desp': content
            }
            
            response = requests.post(url, data=data, timeout=10)
            result = response.json()
            
            if result.get('code') == 0:
                logger.info(f"微信推送成功: {title}")
                return True
            else:
                logger.error(f"微信推送失败: {result.get('message')}")
                return False
                
        except Exception as e:
            logger.error(f"微信推送失败: {e}")
            return False


class PushPlusNotifier(BaseNotifier):
    """
    PushPlus通知器
    
    使用 https://www.pushplus.plus/ 的推送服务
    支持微信公众号推送
    """
    
    channel = NotifyChannel.PUSHPLUS
    
    def __init__(self, token: str):
        """
        Args:
            token: PushPlus的token
        """
        self.token = token
    
    def send(self, title: str, content: str, **kwargs) -> bool:
        if not self.token:
            logger.warning("PushPlus Token未配置")
            return False
        
        try:
            import requests
            
            url = "http://www.pushplus.plus/send"
            data = {
                'token': self.token,
                'title': title[:200],
                'content': content,
                'template': 'html'
            }
            
            response = requests.post(url, json=data, timeout=10)
            result = response.json()
            
            if result.get('code') == 200:
                logger.info(f"PushPlus推送成功: {title}")
                return True
            else:
                logger.error(f"PushPlus推送失败: {result.get('msg')}")
                return False
                
        except Exception as e:
            logger.error(f"PushPlus推送失败: {e}")
            return False


class DingTalkNotifier(BaseNotifier):
    """
    钉钉通知器
    
    通过钉钉群机器人Webhook推送消息
    """
    
    channel = NotifyChannel.DINGTALK
    
    def __init__(self, webhook: str, secret: str = None):
        """
        Args:
            webhook: 钉钉Webhook地址
            secret: 加签密钥（可选）
        """
        self.webhook = webhook
        self.secret = secret
    
    def _get_sign(self) -> tuple:
        """生成签名"""
        if not self.secret:
            return None, None
        
        import hmac
        import hashlib
        import base64
        import urllib.parse
        
        timestamp = str(round(time.time() * 1000))
        secret_enc = self.secret.encode('utf-8')
        string_to_sign = f'{timestamp}\n{self.secret}'
        string_to_sign_enc = string_to_sign.encode('utf-8')
        hmac_code = hmac.new(secret_enc, string_to_sign_enc, digestmod=hashlib.sha256).digest()
        sign = urllib.parse.quote_plus(base64.b64encode(hmac_code))
        
        return timestamp, sign
    
    def send(self, title: str, content: str, **kwargs) -> bool:
        if not self.webhook:
            logger.warning("钉钉Webhook未配置")
            return False
        
        try:
            import requests
            
            url = self.webhook
            
            # 添加签名
            if self.secret:
                timestamp, sign = self._get_sign()
                url = f"{self.webhook}&timestamp={timestamp}&sign={sign}"
            
            # Markdown格式消息
            data = {
                "msgtype": "markdown",
                "markdown": {
                    "title": title,
                    "text": f"## {title}\n\n{content}\n\n---\n*QuantTrader 量化交易系统*"
                }
            }
            
            response = requests.post(url, json=data, timeout=10)
            result = response.json()
            
            if result.get('errcode') == 0:
                logger.info(f"钉钉推送成功: {title}")
                return True
            else:
                logger.error(f"钉钉推送失败: {result.get('errmsg')}")
                return False
                
        except Exception as e:
            logger.error(f"钉钉推送失败: {e}")
            return False


class TelegramNotifier(BaseNotifier):
    """
    Telegram通知器
    
    通过Telegram Bot推送消息
    """
    
    channel = NotifyChannel.TELEGRAM
    
    def __init__(self, bot_token: str, chat_id: str):
        """
        Args:
            bot_token: Telegram Bot Token
            chat_id: 目标Chat ID
        """
        self.bot_token = bot_token
        self.chat_id = chat_id
    
    def send(self, title: str, content: str, **kwargs) -> bool:
        if not self.bot_token or not self.chat_id:
            logger.warning("Telegram配置不完整")
            return False
        
        try:
            import requests
            
            url = f"https://api.telegram.org/bot{self.bot_token}/sendMessage"
            
            message = f"*{title}*\n\n{content}"
            
            data = {
                'chat_id': self.chat_id,
                'text': message,
                'parse_mode': 'Markdown'
            }
            
            response = requests.post(url, json=data, timeout=10)
            result = response.json()
            
            if result.get('ok'):
                logger.info(f"Telegram推送成功: {title}")
                return True
            else:
                logger.error(f"Telegram推送失败: {result.get('description')}")
                return False
                
        except Exception as e:
            logger.error(f"Telegram推送失败: {e}")
            return False


class SignalNotifier:
    """
    信号通知管理器
    
    统一管理多个通知渠道，支持并行发送。
    
    使用示例:
    ```python
    notifier = SignalNotifier()
    
    # 添加通知渠道
    notifier.add_channel(ConsoleNotifier())
    notifier.add_channel(SoundNotifier())
    notifier.add_channel(WeChatNotifier(sendkey="your_sendkey"))
    
    # 发送通知
    from src.signal import TradingSignal, SignalType, SignalStrength
    signal = TradingSignal(
        symbol="600000.SH",
        name="浦发银行",
        signal_type=SignalType.BUY,
        strength=SignalStrength.STRONG,
        price=12.50,
        reason="金叉买入"
    )
    notifier.notify(signal)
    ```
    """
    
    def __init__(self):
        self._notifiers: Dict[NotifyChannel, BaseNotifier] = {}
        self._enabled_channels: List[NotifyChannel] = []
        
        # 默认添加控制台通知
        self.add_channel(ConsoleNotifier())
    
    def add_channel(self, notifier: BaseNotifier) -> None:
        """添加通知渠道"""
        self._notifiers[notifier.channel] = notifier
        if notifier.channel not in self._enabled_channels:
            self._enabled_channels.append(notifier.channel)
        logger.info(f"添加通知渠道: {notifier.channel.value}")
    
    def remove_channel(self, channel: NotifyChannel) -> None:
        """移除通知渠道"""
        if channel in self._notifiers:
            del self._notifiers[channel]
        if channel in self._enabled_channels:
            self._enabled_channels.remove(channel)
    
    def enable_channel(self, channel: NotifyChannel) -> None:
        """启用通知渠道"""
        if channel not in self._enabled_channels and channel in self._notifiers:
            self._enabled_channels.append(channel)
    
    def disable_channel(self, channel: NotifyChannel) -> None:
        """禁用通知渠道"""
        if channel in self._enabled_channels:
            self._enabled_channels.remove(channel)
    
    def notify(self, signal: 'TradingSignal') -> Dict[NotifyChannel, bool]:
        """
        发送信号通知
        
        Args:
            signal: 交易信号
            
        Returns:
            每个渠道的发送结果
        """
        title = f"{signal.signal_icon} {signal.symbol} {signal.signal_type.value}信号"
        content = signal.to_message()
        
        return self.send(title, content, signal_type=signal.signal_type.value)
    
    def send(self, title: str, content: str, **kwargs) -> Dict[NotifyChannel, bool]:
        """
        发送通知到所有启用的渠道
        
        Args:
            title: 通知标题
            content: 通知内容
            
        Returns:
            每个渠道的发送结果
        """
        results = {}
        threads = []
        
        for channel in self._enabled_channels:
            notifier = self._notifiers.get(channel)
            if notifier:
                # 使用线程并行发送
                thread = threading.Thread(
                    target=self._send_thread,
                    args=(notifier, title, content, results),
                    kwargs=kwargs
                )
                thread.start()
                threads.append(thread)
        
        # 等待所有线程完成
        for thread in threads:
            thread.join(timeout=30)
        
        return results
    
    def _send_thread(
        self,
        notifier: BaseNotifier,
        title: str,
        content: str,
        results: Dict,
        **kwargs
    ) -> None:
        """发送线程"""
        try:
            success = notifier.send(title, content, **kwargs)
            results[notifier.channel] = success
        except Exception as e:
            logger.error(f"通知发送失败 [{notifier.channel.value}]: {e}")
            results[notifier.channel] = False
    
    @property
    def enabled_channels(self) -> List[NotifyChannel]:
        """获取已启用的通知渠道"""
        return self._enabled_channels.copy()


# ==================== 便捷函数 ====================

def create_notifier_from_config(config: NotifyConfig) -> SignalNotifier:
    """
    从配置创建通知管理器
    
    Args:
        config: 通知配置
        
    Returns:
        配置好的通知管理器
    """
    notifier = SignalNotifier()
    
    # 添加声音通知
    notifier.add_channel(SoundNotifier())
    
    # 添加桌面通知
    notifier.add_channel(DesktopNotifier())
    
    # 添加邮件通知
    if config.smtp_host and config.email_to:
        notifier.add_channel(EmailNotifier(config))
    
    # 添加微信通知
    if config.serverchan_key:
        notifier.add_channel(WeChatNotifier(config.serverchan_key))
    
    # 添加PushPlus通知
    if config.pushplus_token:
        notifier.add_channel(PushPlusNotifier(config.pushplus_token))
    
    # 添加钉钉通知
    if config.dingtalk_webhook:
        notifier.add_channel(DingTalkNotifier(
            config.dingtalk_webhook,
            config.dingtalk_secret
        ))
    
    # 添加Telegram通知
    if config.telegram_bot_token and config.telegram_chat_id:
        notifier.add_channel(TelegramNotifier(
            config.telegram_bot_token,
            config.telegram_chat_id
        ))
    
    return notifier


def quick_notify(title: str, content: str) -> None:
    """
    快速发送通知（仅控制台和声音）
    """
    notifier = SignalNotifier()
    notifier.add_channel(SoundNotifier())
    notifier.send(title, content)
