# alerts.py — Webhook ve bildirim sistemi
"""
Anomali tespit edildiğinde webhook ile dış sistemlere bildirim gönderir.
Slack, Discord, Teams veya özel endpoint'lere entegre edilebilir.
"""

import asyncio
import json
import os
import time
from dataclasses import dataclass, asdict
from typing import Dict, Any, Optional, List, Callable
from datetime import datetime

# ====== Yapılandırma ======
WEBHOOK_URL = os.environ.get("ALERT_WEBHOOK_URL", "")
ALERT_COOLDOWN = int(os.environ.get("ALERT_COOLDOWN", "60"))  # Aynı tip alert için bekleme (sn)
ALERT_SEVERITY_THRESHOLD = os.environ.get("ALERT_SEVERITY", "MEDIUM")  # Minimum seviye: LOW, MEDIUM, HIGH

# Severity sıralaması
SEVERITY_LEVELS = {"LOW": 1, "MEDIUM": 2, "HIGH": 3}

@dataclass
class AlertEvent:
    """Bildirim için olay verisi"""
    timestamp: str
    conn_id: int
    anomaly_code: str
    severity: str
    message: str
    payload: Dict[str, Any]
    action_taken: str

class AlertManager:
    """Anomali bildirimlerini yöneten sınıf"""
    
    def __init__(self, webhook_url: str = None, cooldown: int = None, min_severity: str = None):
        self.webhook_url = webhook_url or WEBHOOK_URL
        self.cooldown = cooldown or ALERT_COOLDOWN
        self.min_severity = min_severity or ALERT_SEVERITY_THRESHOLD
        
        # Son gönderilen alert zamanları (cooldown için)
        self._last_alerts: Dict[str, float] = {}
        
        # Callback fonksiyonları (opsiyonel özel işlemler)
        self._callbacks: List[Callable[[AlertEvent], None]] = []
        
        # İstatistikler
        self.stats = {
            "total_alerts": 0,
            "alerts_by_code": {},
            "alerts_by_severity": {"LOW": 0, "MEDIUM": 0, "HIGH": 0},
            "suppressed_by_cooldown": 0
        }
    
    def add_callback(self, callback: Callable[[AlertEvent], None]):
        """Özel callback fonksiyonu ekle"""
        self._callbacks.append(callback)
    
    def should_alert(self, code: str, severity: str) -> bool:
        """Alert gönderilmeli mi? (Cooldown ve severity kontrolü)"""
        # Severity kontrolü
        if SEVERITY_LEVELS.get(severity, 0) < SEVERITY_LEVELS.get(self.min_severity, 0):
            return False
        
        # Cooldown kontrolü
        now = time.time()
        last = self._last_alerts.get(code, 0)
        if now - last < self.cooldown:
            self.stats["suppressed_by_cooldown"] += 1
            return False
        
        return True
    
    async def send_alert(self, conn_id: int, anomaly_code: str, severity: str, 
                         message: str, payload: Dict[str, Any], action: str) -> bool:
        """
        Anomali bildirimi gönder.
        Returns: Başarılı ise True
        """
        if not self.should_alert(anomaly_code, severity):
            return False
        
        # Alert kaydı oluştur
        event = AlertEvent(
            timestamp=datetime.now().isoformat(),
            conn_id=conn_id,
            anomaly_code=anomaly_code,
            severity=severity,
            message=message,
            payload=payload,
            action_taken=action
        )
        
        # İstatistikleri güncelle
        self._last_alerts[anomaly_code] = time.time()
        self.stats["total_alerts"] += 1
        self.stats["alerts_by_code"][anomaly_code] = self.stats["alerts_by_code"].get(anomaly_code, 0) + 1
        self.stats["alerts_by_severity"][severity] = self.stats["alerts_by_severity"].get(severity, 0) + 1
        
        # Callback'leri çalıştır
        for callback in self._callbacks:
            try:
                callback(event)
            except Exception as e:
                print(f"[Alert] callback error: {e}")
        
        # Webhook gönderimi
        if self.webhook_url:
            success = await self._send_webhook(event)
            return success
        else:
            # Webhook yoksa sadece konsola yaz
            self._log_alert(event)
            return True
    
    async def _send_webhook(self, event: AlertEvent) -> bool:
        """Webhook'a HTTP POST gönder"""
        try:
            import aiohttp
            
            # Slack formatı (uyumlu diğer sistemlerle de çalışır)
            webhook_payload = {
                "text": f"🚨 *{event.severity}* Anomali Tespit Edildi",
                "attachments": [{
                    "color": "#FF0000" if event.severity == "HIGH" else "#FFA500" if event.severity == "MEDIUM" else "#FFFF00",
                    "fields": [
                        {"title": "Bağlantı ID", "value": str(event.conn_id), "short": True},
                        {"title": "Anomali Kodu", "value": event.anomaly_code, "short": True},
                        {"title": "Mesaj", "value": event.message, "short": False},
                        {"title": "Aksiyon", "value": event.action_taken, "short": True},
                        {"title": "Zaman", "value": event.timestamp, "short": True},
                    ]
                }]
            }
            
            async with aiohttp.ClientSession() as session:
                async with session.post(
                    self.webhook_url,
                    json=webhook_payload,
                    timeout=aiohttp.ClientTimeout(total=5)
                ) as resp:
                    if resp.status in (200, 201, 204):
                        print(f"[Alert] ✓ Webhook sent: {event.anomaly_code}")
                        return True
                    else:
                        print(f"[Alert] ✗ Webhook failed: {resp.status}")
                        return False
                        
        except ImportError:
            # aiohttp yoksa sadece logla
            print("[Alert] aiohttp not installed, skipping webhook")
            self._log_alert(event)
            return False
        except Exception as e:
            print(f"[Alert] webhook error: {e}")
            return False
    
    def _log_alert(self, event: AlertEvent):
        """Konsola güzel formatlı alert yaz"""
        severity_emoji = {"HIGH": "🔴", "MEDIUM": "🟠", "LOW": "🟡"}
        emoji = severity_emoji.get(event.severity, "⚪")
        print(f"\n{emoji} ALERT [{event.severity}] conn#{event.conn_id}")
        print(f"   Code: {event.anomaly_code}")
        print(f"   Msg:  {event.message}")
        print(f"   Action: {event.action_taken}\n")
    
    def get_stats(self) -> Dict[str, Any]:
        """Alert istatistiklerini döndür"""
        return {
            **self.stats,
            "webhook_configured": bool(self.webhook_url),
            "cooldown_seconds": self.cooldown,
            "min_severity": self.min_severity
        }


# ====== Yardımcı: Discord/Teams formatı ======
def format_for_discord(event: AlertEvent) -> Dict[str, Any]:
    """Discord webhook formatı"""
    return {
        "content": f"🚨 **{event.severity}** Anomali: {event.anomaly_code}",
        "embeds": [{
            "title": event.message,
            "color": 0xFF0000 if event.severity == "HIGH" else 0xFFA500,
            "fields": [
                {"name": "Bağlantı", "value": str(event.conn_id), "inline": True},
                {"name": "Aksiyon", "value": event.action_taken, "inline": True},
            ],
            "timestamp": event.timestamp
        }]
    }

def format_for_teams(event: AlertEvent) -> Dict[str, Any]:
    """Microsoft Teams webhook formatı"""
    return {
        "@type": "MessageCard",
        "themeColor": "FF0000" if event.severity == "HIGH" else "FFA500",
        "title": f"🚨 {event.severity} Anomali: {event.anomaly_code}",
        "text": event.message,
        "sections": [{
            "facts": [
                {"name": "Bağlantı ID", "value": str(event.conn_id)},
                {"name": "Aksiyon", "value": event.action_taken},
                {"name": "Zaman", "value": event.timestamp}
            ]
        }]
    }


# ====== Singleton instance ======
_alert_manager: Optional[AlertManager] = None

def get_alert_manager() -> AlertManager:
    """Global AlertManager instance'ı al"""
    global _alert_manager
    if _alert_manager is None:
        _alert_manager = AlertManager()
    return _alert_manager


# ====== Test ======
if __name__ == "__main__":
    async def test():
        manager = AlertManager()
        
        # Test alert gönder
        await manager.send_alert(
            conn_id=1,
            anomaly_code="TEST_ALERT",
            severity="HIGH",
            message="Bu bir test bildirimidir",
            payload={"test": True},
            action="STOP_CHARGE"
        )
        
        print("Stats:", manager.get_stats())
    
    asyncio.run(test())
